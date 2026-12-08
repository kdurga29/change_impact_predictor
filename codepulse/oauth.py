"""Provider-backed OAuth/OIDC login with PKCE and a one-use signed state cookie."""
import base64
from dataclasses import dataclass
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import uuid
import logging
from pathlib import Path
from urllib.parse import urlencode, urlsplit, quote

import httpx
import jwt
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from codepulse.security import create_login, password_hash, production, rate_limit
from codepulse.storage import OAuthIdentity, User, lock_record, session


router = APIRouter(prefix='/api/auth')
logger = logging.getLogger('codepulse.oauth')
oauth_diagnostic_path = Path(__file__).resolve().parents[1] / '.codepulse' / 'oauth-diagnostics.log'
oauth_diagnostic_path.parent.mkdir(parents=True, exist_ok=True)
oauth_diagnostic_logger = logging.getLogger('codepulse.oauth.diagnostics')
oauth_diagnostic_logger.setLevel(logging.WARNING)
oauth_diagnostic_logger.propagate = False
if not oauth_diagnostic_logger.handlers:
    oauth_diagnostic_logger.addHandler(logging.FileHandler(oauth_diagnostic_path, encoding='utf-8'))
PROVIDERS = ('google', 'microsoft', 'github')
STATE_LIFETIME = 600
CALLBACK_PATH = '/api/auth/oauth/{provider}/callback'
GOOGLE_TOKEN_CLOCK_SKEW_SECONDS = 60


@dataclass(frozen=True)
class Profile:
    provider: str
    subject: str
    email: str | None
    email_verified: bool


class OAuthFailure(Exception):
    pass


def _oauth_diagnostic(stage: str, outcome: str, **fields) -> None:
    safe = {'stage': stage, 'outcome': outcome}
    for key in ('provider', 'status', 'error', 'code', 'client_id_present', 'client_secret_present'):
        if key in fields:
            value = fields[key]
            if key == 'error' and value not in {
                    'access_denied', 'invalid_client', 'invalid_grant', 'invalid_request',
                    'redirect_uri_mismatch', 'unauthorized_client', 'none', 'non_json',
                    'provider_error'}:
                value = 'provider_error'
            safe[key] = str(value)
    oauth_diagnostic_logger.warning(' '.join(f'{key}={value}' for key, value in safe.items()))


def _client_id(provider: str) -> str:
    return os.getenv(f'CODEPULSE_OAUTH_{provider.upper()}_CLIENT_ID', '').strip()


def _client_secret(provider: str) -> str:
    return os.getenv(f'CODEPULSE_OAUTH_{provider.upper()}_CLIENT_SECRET', '')


def _public_base() -> str | None:
    value = os.getenv('CODEPULSE_PUBLIC_BASE_URL', '').strip()
    if not value:
        return None
    try:
        parsed = urlsplit(value)
        local_http = parsed.scheme == 'http' and parsed.hostname in {'127.0.0.1', 'localhost', '::1'}
        valid = (value == value.rstrip('/') and parsed.scheme in {'http', 'https'}
                 and bool(parsed.hostname) and parsed.username is None and parsed.password is None
                 and not parsed.path and not parsed.query and not parsed.fragment
                 and (parsed.scheme == 'https' or local_http)
                 and (parsed.port is None or 1 <= parsed.port <= 65535))
    except ValueError:
        valid = False
    return value if valid else None


def _tenant() -> str:
    value = os.getenv('CODEPULSE_OAUTH_MICROSOFT_TENANT', 'common').strip()
    if not re.fullmatch(r'(common|organizations|consumers|[0-9a-fA-F-]{36})', value):
        raise HTTPException(503, 'Microsoft sign-in is not configured.')
    return value


def _configured(provider: str) -> bool:
    if provider not in PROVIDERS or not _client_id(provider) or not _client_secret(provider) or not _public_base():
        return False
    if provider == 'microsoft':
        try:
            _tenant()
        except HTTPException:
            return False
    return True


def _redirect_uri(provider: str) -> str:
    base = _public_base()
    if not base:
        raise HTTPException(503, 'OAuth sign-in is not configured.')
    return base + CALLBACK_PATH.format(provider=provider)


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b'=').decode('ascii')


def _state_cookie(provider: str) -> str:
    return 'codepulse_oauth_' + provider


def _signed_state(provider: str, payload: dict) -> str:
    body = _b64(json.dumps(payload, separators=(',', ':'), sort_keys=True).encode())
    key = hmac.new(_client_secret(provider).encode(), b'CodePulse OAuth state v1', hashlib.sha256).digest()
    signature = _b64(hmac.new(key, body.encode(), hashlib.sha256).digest())
    return body + '.' + signature


def _read_state(provider: str, value: str, returned_state: str) -> dict:
    if len(value) > 4096 or '.' not in value:
        raise OAuthFailure()
    body, signature = value.rsplit('.', 1)
    key = hmac.new(_client_secret(provider).encode(), b'CodePulse OAuth state v1', hashlib.sha256).digest()
    expected = _b64(hmac.new(key, body.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(signature, expected):
        raise OAuthFailure()
    try:
        payload = json.loads(base64.urlsafe_b64decode(body + '=' * (-len(body) % 4)))
    except (ValueError, json.JSONDecodeError):
        raise OAuthFailure() from None
    if (not isinstance(payload, dict) or not isinstance(payload.get('state'), str)
            or not hmac.compare_digest(payload['state'], returned_state)
            or not isinstance(payload.get('issued'), int)
            or time.time() - payload['issued'] > STATE_LIFETIME
            or payload['issued'] > time.time() + 30
            or not all(isinstance(payload.get(key), str) for key in ('nonce', 'verifier'))):
        raise OAuthFailure()
    return payload


def _authorization(provider: str, state: str, nonce: str, verifier: str) -> str:
    challenge = _b64(hashlib.sha256(verifier.encode()).digest())
    redirect_uri = _redirect_uri(provider)
    if provider == 'google':
        endpoint = 'https://accounts.google.com/o/oauth2/v2/auth'
        scopes = 'openid email profile'
    elif provider == 'microsoft':
        endpoint = f'https://login.microsoftonline.com/{_tenant()}/oauth2/v2.0/authorize'
        scopes = 'openid email profile'
    else:
        endpoint = 'https://github.com/login/oauth/authorize'
        scopes = 'read:user user:email'
    params = {
        'client_id': _client_id(provider),
        'redirect_uri': redirect_uri,
        'response_type': 'code',
        'scope': scopes,
        'state': state,
        'code_challenge': challenge,
        'code_challenge_method': 'S256',
    }
    if provider in {'google', 'microsoft'}:
        params['nonce'] = nonce
    if provider == 'google':
        params['prompt'] = 'select_account'
    return endpoint + '?' + urlencode(params)


@router.get('/oauth/providers')
def oauth_providers():
    return {'providers': {provider: _configured(provider) for provider in PROVIDERS},
            'public_base_url': _public_base()}


@router.get('/oauth/{provider}/start')
def oauth_start(provider: str, request: Request):
    if provider not in PROVIDERS:
        raise HTTPException(404, 'Sign-in provider not found.')
    if not _configured(provider):
        raise HTTPException(503, f'{provider.title()} sign-in is not configured.')
    rate_limit('oauth-start:' + provider + ':' + (request.client.host if request.client else 'unknown'), 10, 300)
    state, nonce, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(32), _b64(secrets.token_bytes(32))
    callback = CALLBACK_PATH.format(provider=provider)
    redirect = RedirectResponse(_authorization(provider, state, nonce, verifier), status_code=302)
    redirect.set_cookie(_state_cookie(provider), _signed_state(provider, {
        'state': state, 'nonce': nonce, 'verifier': verifier, 'issued': int(time.time()),
    }), max_age=STATE_LIFETIME, httponly=True, secure=os.getenv('CODEPULSE_ENV') == 'production',
       samesite='lax', path=callback)
    return redirect


def _json_object(response: httpx.Response) -> dict:
    response.raise_for_status()
    result = response.json()
    if not isinstance(result, dict):
        raise OAuthFailure()
    return result


def _required_string(data: dict, key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value:
        raise OAuthFailure()
    return value


def _email(value) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip().lower()
    if len(value) > 254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
        return None
    return value


def _token(provider: str, code: str, state: dict) -> dict:
    if provider == 'google':
        endpoint = 'https://oauth2.googleapis.com/token'
    elif provider == 'microsoft':
        endpoint = f'https://login.microsoftonline.com/{_tenant()}/oauth2/v2.0/token'
    else:
        endpoint = 'https://github.com/login/oauth/access_token'
    form = {
        'client_id': _client_id(provider),
        'client_secret': _client_secret(provider),
        'code': code,
        'redirect_uri': _redirect_uri(provider),
        'code_verifier': state['verifier'],
        'grant_type': 'authorization_code',
    }
    with httpx.Client(timeout=httpx.Timeout(8), follow_redirects=False) as client:
        response = client.post(endpoint, data=form, headers={'Accept': 'application/json'})
    try:
        provider_error = response.json().get('error')
    except (ValueError, AttributeError):
        provider_error = 'non_json'
    if not provider_error:
        provider_error = 'none'
    if provider_error not in {
            'access_denied', 'invalid_client', 'invalid_grant', 'invalid_request',
            'redirect_uri_mismatch', 'unauthorized_client', 'none'}:
        provider_error = 'provider_error'
    _oauth_diagnostic('code_exchange', 'response', provider=provider,
                      status=response.status_code, error=provider_error,
                      client_id_present=bool(_client_id(provider)),
                      client_secret_present=bool(_client_secret(provider)))
    return _json_object(response)


def _id_token_claims(provider: str, token: dict, nonce: str) -> dict:
    encoded = _required_string(token, 'id_token')
    client_id = _client_id(provider)
    if provider == 'google':
        keys_uri = 'https://www.googleapis.com/oauth2/v3/certs'
        issuer = ('https://accounts.google.com', 'accounts.google.com')
        signing_key = jwt.PyJWKClient(keys_uri, timeout=8).get_signing_key_from_jwt(encoded).key
        claims = jwt.decode(encoded, signing_key, algorithms=['RS256'], audience=client_id,
                            leeway=GOOGLE_TOKEN_CLOCK_SKEW_SECONDS,
                            options={'verify_iss': False})
        if claims.get('iss') not in issuer:
            raise OAuthFailure()
    else:
        tenant = _tenant()
        discovery_url = f'https://login.microsoftonline.com/{tenant}/v2.0/.well-known/openid-configuration'
        with httpx.Client(timeout=httpx.Timeout(8), follow_redirects=False) as client:
            metadata = _json_object(client.get(discovery_url))
        keys_uri = _required_string(metadata, 'jwks_uri')
        issuer_template = _required_string(metadata, 'issuer')
        unverified = jwt.decode(encoded, options={'verify_signature': False})
        tenant_id = _required_string(unverified, 'tid')
        try:
            uuid.UUID(tenant_id)
        except ValueError:
            raise OAuthFailure() from None
        expected_issuer = issuer_template.replace('{tenantid}', tenant_id)
        signing_key = jwt.PyJWKClient(keys_uri, timeout=8).get_signing_key_from_jwt(encoded).key
        claims = jwt.decode(encoded, signing_key, algorithms=['RS256'], audience=client_id,
                            issuer=expected_issuer)
    if not isinstance(claims.get('sub'), str) or not hmac.compare_digest(
            str(claims.get('nonce', '')), nonce):
        raise OAuthFailure()
    return claims


def _profile(provider: str, token: dict, nonce: str) -> Profile:
    access_token = _required_string(token, 'access_token')
    if provider in {'google', 'microsoft'}:
        try:
            claims = _id_token_claims(provider, token, nonce)
        except (OAuthFailure, httpx.HTTPError, jwt.PyJWTError, ValueError):
            raise
        if provider == 'google':
            email = _email(claims.get('email'))
            if not email or claims.get('email_verified') is not True:
                raise OAuthFailure()
            return Profile(provider, claims['sub'], email, True)
        with httpx.Client(timeout=httpx.Timeout(8), follow_redirects=False) as client:
            userinfo = _json_object(client.get(
                'https://graph.microsoft.com/oidc/userinfo',
                headers={'Authorization': 'Bearer ' + access_token, 'Accept': 'application/json'}))
        if userinfo.get('sub') != claims['sub']:
            raise OAuthFailure()
        email = _email(userinfo.get('email')) or _email(claims.get('email')) or _email(claims.get('preferred_username'))
        return Profile(provider, claims['sub'], email, claims.get('email_verified') is True)

    with httpx.Client(timeout=httpx.Timeout(8), follow_redirects=False) as client:
        user = _json_object(client.get(
            'https://api.github.com/user',
            headers={'Authorization': 'Bearer ' + access_token, 'Accept': 'application/vnd.github+json',
                     'X-GitHub-Api-Version': '2022-11-28'}))
        subject = user.get('id')
        if not isinstance(subject, int) or subject <= 0:
            raise OAuthFailure()
        emails_response = client.get(
            'https://api.github.com/user/emails',
            headers={'Authorization': 'Bearer ' + access_token, 'Accept': 'application/vnd.github+json',
                     'X-GitHub-Api-Version': '2022-11-28'})
        emails_response.raise_for_status()
        emails = emails_response.json()
    if not isinstance(emails, list):
        raise OAuthFailure()
    verified = [_email(entry.get('email')) for entry in emails
                if isinstance(entry, dict) and entry.get('verified') is True]
    verified = [email for email in verified if email]
    if not verified:
        raise OAuthFailure()
    primary = next((entry for entry in emails if isinstance(entry, dict)
                    and entry.get('primary') is True and entry.get('verified') is True), None)
    return Profile(provider, str(subject), _email(primary.get('email')) if primary else verified[0], True)


def _issue_login(profile: Profile, response: Response):
    for _ in range(2):
        try:
            with session() as db:
                identity = db.scalar(select(OAuthIdentity).where(
                    OAuthIdentity.provider == profile.provider,
                    OAuthIdentity.subject == profile.subject))
                if identity:
                    user = db.get(User, identity.user_id)
                    if not user:
                        raise OAuthFailure()
                else:
                    user = db.scalar(select(User).where(User.email == profile.email)) if (
                        profile.email and profile.email_verified) else None
                    if user:
                        user = lock_record(db, User, user.id)
                    else:
                        if production() and os.getenv('CODEPULSE_PUBLIC_REGISTRATION') != '1':
                            raise OAuthFailure()
                        internal_email = (profile.email if profile.email and profile.email_verified else
                                          'oauth+' + profile.provider + '+' +
                                          hashlib.sha256(profile.subject.encode()).hexdigest() +
                                          '@accounts.codepulse.invalid')
                        user = User(email=internal_email, password=password_hash(secrets.token_urlsafe(48)))
                        db.add(user)
                        db.flush()
                    identity = OAuthIdentity(user_id=user.id, provider=profile.provider,
                                             subject=profile.subject, email=profile.email,
                                             email_verified=profile.email_verified)
                    db.add(identity)
                    db.flush()
                create_login(db, user, response)
                return
        except SQLAlchemyError as exc:
            continue
    raise OAuthFailure()


def _failure(provider: str, code: str) -> RedirectResponse:
    base = _public_base() or 'http://127.0.0.1:3000'
    return RedirectResponse(base + '/login?oauth=failed&oauth_error=' + quote(code, safe=''), status_code=303)


@router.get('/oauth/{provider}/callback')
def oauth_callback(provider: str, request: Request, code: str | None = None,
                   state: str | None = None, error: str | None = None):
    if provider not in PROVIDERS:
        raise HTTPException(404, 'Sign-in provider not found.')
    if not _configured(provider):
        return _failure(provider, 'oauth_not_configured')
    cookie = request.cookies.get(_state_cookie(provider), '')
    failure_code = 'oauth_unexpected'
    try:
        if not state:
            failure_code = 'oauth_state_missing'
            raise OAuthFailure()
        try:
            state_data = _read_state(provider, cookie, state)
        except OAuthFailure:
            failure_code = 'oauth_state_invalid'
            raise
        if error:
            failure_code = 'oauth_provider_denied'
            raise OAuthFailure()
        if not code:
            failure_code = 'oauth_code_missing'
            raise OAuthFailure()
        try:
            token = _token(provider, code, state_data)
        except (OAuthFailure, httpx.HTTPError, ValueError):
            failure_code = 'oauth_token_exchange'
            _oauth_diagnostic('callback', 'failure', provider=provider, code=failure_code)
            raise OAuthFailure() from None
        try:
            profile = _profile(provider, token, state_data['nonce'])
        except (OAuthFailure, httpx.HTTPError, jwt.PyJWTError, ValueError):
            failure_code = 'oauth_identity_validation'
            raise OAuthFailure() from None
        response = RedirectResponse(_public_base() + '/workspace?oauth=connected', status_code=303)
        try:
            _issue_login(profile, response)
        except (OAuthFailure, SQLAlchemyError, ValueError):
            failure_code = 'oauth_account_persistence'
            raise OAuthFailure() from None
    except (OAuthFailure, httpx.HTTPError, jwt.PyJWTError, ValueError, SQLAlchemyError) as exc:
        logger.warning('oauth_callback_failed provider=%s code=%s', provider, failure_code)
        response = _failure(provider, failure_code)
    except Exception as exc:
        logger.warning('oauth_callback_failed provider=%s code=oauth_unexpected', provider)
        response = _failure(provider, 'oauth_unexpected')
    else:
        pass
    response.delete_cookie(_state_cookie(provider), path=CALLBACK_PATH.format(provider=provider),
                           secure=os.getenv('CODEPULSE_ENV') == 'production', httponly=True, samesite='lax')
    return response
