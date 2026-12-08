"""Opaque, expiring sessions; scrypt passwords; bounded shared rate limiting."""
import hashlib
import hmac
import os
import secrets
import threading
import time
from collections import OrderedDict
from urllib.parse import urlsplit
from fastapi import HTTPException, Request
from codepulse.storage import LoginSession, User, session

COOKIE = 'codepulse_session'
_buckets = OrderedDict()
_lock = threading.Lock()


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


def current_user(request: Request):
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, 'Sign in to continue.')
    with session() as db:
        login = db.get(LoginSession, token_digest(token))
        if not login or login.expires <= time.time():
            raise HTTPException(401, 'Session expired. Sign in again.')
        user = db.get(User, login.user_id)
        if not user:
            raise HTTPException(401, 'Session invalid.')
        return user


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
