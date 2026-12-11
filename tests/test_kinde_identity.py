import pytest
from sqlalchemy import select

from codepulse import security, storage


@pytest.fixture
def identity_db(tmp_path, monkeypatch):
    monkeypatch.setenv('CODEPULSE_DATABASE_URL', 'sqlite:///' + str(tmp_path / 'kinde.db'))
    storage.database.cache_clear()
    storage.migrate()
    yield
    storage.database()[0].dispose()
    storage.database.cache_clear()


def test_kinde_links_existing_account_only_with_verified_email(identity_db):
    with storage.session() as db:
        existing = storage.User(email='owner@example.test', password='existing-hash')
        db.add(existing)
        db.commit()
        existing_id = existing.id

    linked = security._kinde_user({
        'sub': 'kinde|verified', 'email': 'owner@example.test', 'email_verified': True,
    })

    assert linked.id == existing_id
    with storage.session() as db:
        identity = db.scalar(select(storage.OAuthIdentity).where(
            storage.OAuthIdentity.subject == 'kinde|verified'))
        assert identity.user_id == existing_id
        assert identity.email_verified is True


@pytest.mark.parametrize('claims', [
    {'sub': 'kinde|unverified', 'email': 'owner@example.test', 'email_verified': False},
    {'sub': 'kinde|missing-flag', 'email': 'owner@example.test'},
])
def test_kinde_does_not_link_existing_account_without_verified_email(identity_db, claims):
    with storage.session() as db:
        existing = storage.User(email='owner@example.test', password='existing-hash')
        db.add(existing)
        db.commit()
        existing_id = existing.id

    created = security._kinde_user(claims)

    assert created.id != existing_id
    assert created.email.endswith('@accounts.codepulse.invalid')
    with storage.session() as db:
        identity = db.scalar(select(storage.OAuthIdentity).where(
            storage.OAuthIdentity.subject == claims['sub']))
        assert identity.user_id == created.id
        assert identity.email == 'owner@example.test'
        assert identity.email_verified is False

