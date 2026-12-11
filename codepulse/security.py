"""Opaque, expiring sessions; scrypt passwords; bounded shared rate limiting."""
import hashlib
import hmac
import logging
import os
import secrets
import threading
import time
import uuid
from collections import OrderedDict
from urllib.parse import urlsplit
from fastapi import HTTPException, Request
from sqlalchemy import select
from codepulse.storage import LoginSession, OAuthIdentity, User, lock_record, session
import jwt

COOKIE = 'codepulse_session'
_buckets = OrderedDict()
_lock = threading.Lock()
logger = logging.getLogger('codepulse.security')


def production():
    return os.getenv('CODEPULSE_ENV') == 'production'


def production_origins():
    """Reject unusable or unsafe origin configuration before opening storage."""
    values=os.getenv('CODEPULSE_ALLOWED_ORIGINS','').split(',')
    for value in values:
        try:
            parsed=urlsplit(value)
            valid=(value==value.strip() and not any(character.isspace() for character in value)
                   and parsed.scheme=='https' and bool(parsed.hostname)
                   and parsed.username is None and parsed.password is None
                   and not parsed.path and '?' not in value and '#' not in value and '*' not in value
                   and (parsed.port is None or 1<=parsed.port<=65535))
        except ValueError:
            valid=False
        if not valid:
            raise RuntimeError('Production requires explicit HTTPS origins without credentials, paths, queries or wildcards.')
    return tuple(values)


def validate_production(factory):
    from codepulse.storage import database_url
    from sqlalchemy import text
    if not str(database_url()).startswith('postgresql') or not os.getenv('CODEPULSE_REDIS_URL'):
        raise RuntimeError('Production requires PostgreSQL, Redis and explicit database migrations.')
    production_origins()
    if os.getenv('CODEPULSE_JOB_BACKEND')!='redis':
        raise RuntimeError('Production requires durable Redis background workers.')
    with factory() as db:
        flags=db.execute(text("SELECT rolsuper,rolcreatedb,rolcreaterole,has_schema_privilege(current_user,'public','CREATE') FROM pg_roles WHERE rolname=current_user")).first()
        if not flags or not all(value is False for value in flags):
            raise RuntimeError('Production requires a restricted PostgreSQL runtime role; use a separate migration owner.')


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
    return salt + ':' + digest


def verify_password(password, encoded):
    return hmac.compare_digest(password_hash(password, encoded.split(':')[0]), encoded)


def token_digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


DUMMY_PASSWORD = password_hash('invalid-account-dummy-password')


def _kinde_issuer():
    issuer = os.getenv('KINDE_ISSUER_URL', '').strip().rstrip('/')
    if not issuer.startswith('https://') or not urlsplit(issuer).hostname:
        raise HTTPException(503, 'Kinde authentication is not configured.')
    return issuer


def _kinde_audiences(issuer):
    configured = os.getenv('KINDE_AUDIENCE', '').strip()
    if not configured:
        raise HTTPException(503, 'Kinde API audience is not configured.')
    audiences = tuple(value.strip() for value in configured.split(',') if value.strip())
    if not audiences:
        raise HTTPException(503, 'Kinde API audience is not configured.')
    return audiences


_kinde_jwks = None
_kinde_jwks_issuer = None


def _reject_kinde_token(request_id, reason):
    # The reason is selected only from static labels; never log token, claims,
    # JWKS responses, or library exception strings.
    logger.warning('kinde_auth_rejected request_id=%s reason=%s', request_id, reason)
    raise HTTPException(401, 'Invalid Kinde access token.') from None


def _kinde_claims(token, request_id='unknown'):
    global _kinde_jwks, _kinde_jwks_issuer
    if not isinstance(token, str) or not token.strip():
        raise HTTPException(401, 'Invalid Kinde access token.')
    issuer = _kinde_issuer()
    if _kinde_jwks is None or _kinde_jwks_issuer != issuer:
        _kinde_jwks = jwt.PyJWKClient(issuer + '/.well-known/jwks.json', timeout=8)
        _kinde_jwks_issuer = issuer
    try:
        signing_key = _kinde_jwks.get_signing_key_from_jwt(token).key
    except jwt.PyJWKClientError:
        _reject_kinde_token(request_id, 'jwks_signing_key_unavailable')
    except (OSError, ValueError):
        _reject_kinde_token(request_id, 'jwks_unavailable')
    try:
        claims = jwt.decode(token, signing_key, algorithms=['RS256'], issuer=issuer,
                            audience=_kinde_audiences(issuer), leeway=30,
                            options={'require': ['exp', 'iat', 'sub']})
    except jwt.ExpiredSignatureError:
        _reject_kinde_token(request_id, 'expired')
    except jwt.InvalidAudienceError:
        _reject_kinde_token(request_id, 'audience_mismatch')
    except jwt.InvalidIssuerError:
        _reject_kinde_token(request_id, 'issuer_mismatch')
    except jwt.InvalidSignatureError:
        _reject_kinde_token(request_id, 'signature_invalid')
    except jwt.ImmatureSignatureError:
        _reject_kinde_token(request_id, 'not_yet_valid')
    except jwt.MissingRequiredClaimError:
        _reject_kinde_token(request_id, 'required_claim_missing')
    except jwt.PyJWTError:
        _reject_kinde_token(request_id, 'malformed_or_invalid_claims')
    if not isinstance(claims.get('sub'), str) or not claims['sub']:
        _reject_kinde_token(request_id, 'subject_missing')
    logger.info('kinde_auth_validated request_id=%s signature=valid issuer=valid audience=valid expiry=valid subject=present email_verified=%s',
                request_id, claims.get('email_verified') is True)
    return claims


def _kinde_user(claims, request_id='unknown'):
    subject = claims['sub']
    email = claims.get('email')
    if not isinstance(email, str):
        email = None
    else:
        email = email.strip().casefold()
        if '@' not in email or any(character.isspace() for character in email):
            email = None
    email_verified = claims.get('email_verified') is True
    verified_email = email if email_verified else None
    with session() as db:
        identity = db.scalar(select(OAuthIdentity).where(
            OAuthIdentity.provider == 'kinde', OAuthIdentity.subject == subject))
        if identity:
            user = db.get(User, identity.user_id)
            if user:
                logger.info('kinde_identity_mapped request_id=%s mapping=existing_subject', request_id)
                return user
        user = db.scalar(select(User).where(User.email == verified_email)) if verified_email else None
        if user:
            user = lock_record(db, User, user.id)
        else:
            address = verified_email or ('kinde+' + uuid.uuid5(uuid.NAMESPACE_URL, subject).hex + '@accounts.codepulse.invalid')
            user = User(email=address, password=password_hash(secrets.token_urlsafe(48)))
            db.add(user)
            db.flush()
        db.add(OAuthIdentity(user_id=user.id, provider='kinde', subject=subject,
                             email=email, email_verified=email_verified))
        try:
            db.commit()
            logger.info('kinde_identity_mapped request_id=%s mapping=%s', request_id,
                        'verified_email_linked' if verified_email else 'new_unverified_subject')
        except Exception:
            db.rollback()
            identity = db.scalar(select(OAuthIdentity).where(
                OAuthIdentity.provider == 'kinde', OAuthIdentity.subject == subject))
            if not identity:
                raise
            user = db.get(User, identity.user_id)
            logger.info('kinde_identity_mapped request_id=%s mapping=concurrent_subject', request_id)
        return user


def current_user(request: Request):
    authorization = request.headers.get('authorization', '')
    if authorization.lower().startswith('bearer '):
        request_id = getattr(request.state, 'request_id', 'unknown')
        return _kinde_user(_kinde_claims(authorization[7:].strip(), request_id), request_id)
    logger.warning('kinde_auth_rejected request_id=%s reason=missing_bearer',
                   getattr(request.state, 'request_id', 'unknown'))
    raise HTTPException(401, 'Sign in with Kinde to continue.')


def rate_limit(key, limit=60, seconds=60):
    redis_url = os.getenv('CODEPULSE_REDIS_URL')
    if redis_url:
        import redis
        try:
            client = redis.Redis.from_url(redis_url, socket_connect_timeout=2, socket_timeout=2)
            # Atomic increment and expiry; no permanent bucket after a crashed request.
            count = client.eval("local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],ARGV[1]) end; return n", 1,
                                'codepulse:rate:' + token_digest(key), seconds)
        except redis.RedisError:
            raise HTTPException(503, 'Rate limiting service unavailable.')
    else:
        if production():
            raise HTTPException(503, 'Shared rate limiter is required.')
        now = time.monotonic()
        with _lock:
            count, expiry = _buckets.pop(key, (0, now + seconds))
            if now >= expiry:
                count, expiry = 0, now + seconds
            count += 1
            _buckets[key] = (count, expiry)
            if len(_buckets) > 10000:
                _buckets.popitem(last=False)
    if count > limit:
        raise HTTPException(429, 'Too many requests. Try again later.', headers={'Retry-After': str(seconds)})


def create_login(db, user, response):
    token = secrets.token_urlsafe(32)
    db.add(LoginSession(digest=token_digest(token), user_id=user.id, expires=time.time() + 86400))
    db.commit()
    response.set_cookie(COOKIE, token, max_age=86400, httponly=True, secure=production(), samesite='strict', path='/')
