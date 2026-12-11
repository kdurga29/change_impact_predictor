import pytest
from fastapi import HTTPException

from codepulse import security


def test_empty_bearer_token_is_rejected_without_jwks_lookup(monkeypatch):
    monkeypatch.setenv('KINDE_ISSUER_URL', 'https://tenant.kinde.com')
    monkeypatch.setenv('KINDE_AUDIENCE', 'codepulse-api')
    monkeypatch.setattr(security.jwt, 'PyJWKClient', lambda *args, **kwargs: pytest.fail('JWKS must not be queried'))

    with pytest.raises(HTTPException) as error:
        security._kinde_claims(' ')

    assert error.value.status_code == 401


def test_kinde_email_matching_is_case_insensitive_and_normalized(tmp_path, monkeypatch):
    monkeypatch.setenv('CODEPULSE_DATABASE_URL', 'sqlite:///' + str(tmp_path / 'identity.db'))
    from codepulse import storage
    storage.database.cache_clear()
    storage.migrate()
    try:
        with storage.session() as db:
            existing = storage.User(email='owner@example.test', password='existing-hash')
            db.add(existing)
            db.commit()
            existing_id = existing.id

        linked = security._kinde_user({
            'sub': 'kinde|case-folded',
            'email': ' Owner@Example.Test ',
            'email_verified': True,
        })

        assert linked.id == existing_id
    finally:
        storage.database()[0].dispose()
        storage.database.cache_clear()
