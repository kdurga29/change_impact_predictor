"""Real Redis validation; an in-process dictionary is not accepted as a substitute."""
import os
import uuid
import pytest
from fastapi import HTTPException

pytestmark = pytest.mark.skipif(not os.getenv('CODEPULSE_TEST_REDIS_URL'),
                                reason='A dedicated Redis test service is not configured.')


def test_actual_redis_shared_rate_limit_and_ttl(monkeypatch):
    import redis
    from codepulse.security import rate_limit, token_digest
    url = os.environ['CODEPULSE_TEST_REDIS_URL']
    monkeypatch.setenv('CODEPULSE_REDIS_URL', url)
    client = redis.Redis.from_url(url, socket_timeout=2)
    assert client.ping()
    key = 'validation-' + uuid.uuid4().hex
    redis_key = 'codepulse:rate:' + token_digest(key)
    try:
        rate_limit(key, 2, 60)
        rate_limit(key, 2, 60)
        with pytest.raises(HTTPException) as error:
            rate_limit(key, 2, 60)
        assert error.value.status_code == 429
        assert 0 < client.ttl(redis_key) <= 60
    finally:
        # Only this exact newly created test key is removed. Never flush Redis.
        client.delete(redis_key)
