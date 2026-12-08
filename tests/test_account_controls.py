"""Self-service controls never expose reset credentials to an unauthenticated caller."""
import time
from fastapi.testclient import TestClient
from sqlalchemy import select
from test_audit_regressions import client
from codepulse import api,security,storage


def test_password_change_revokes_every_session_and_requires_current_password(client):
    token = client.cookies.get(security.COOKIE)
    assert client.post('/api/auth/password',json={'current_password':'wrong old password','new_password':'new secure password 123'}).status_code == 401
    assert client.post('/api/auth/password',json={'current_password':'audit regression password','new_password':'new secure password 123'}).status_code == 200
    client.cookies.clear();client.cookies.set(security.COOKIE,token)
    assert client.get('/api/auth/me').status_code == 401
    assert client.post('/api/auth/login',json={'email':'audit@example.test','password':'audit regression password'}).status_code == 401
    assert client.post('/api/auth/login',json={'email':'audit@example.test','password':'new secure password 123'}).status_code == 200


def test_one_time_recovery_codes_are_hashed_rotated_and_revoke_sessions(client):
    assert client.post('/api/auth/recovery-codes',json={'current_password':'wrong password'}).status_code == 401
    issued = client.post('/api/auth/recovery-codes',json={'current_password':'audit regression password'})
    assert issued.status_code == 200
    codes = issued.json()['codes']; assert len(codes) == 5 and len(set(codes)) == 5
    with storage.session() as db:
        rows=list(db.scalars(select(storage.RecoveryCode)))
        assert len(rows)==5 and all(r.digest not in codes and r.expires>time.time() for r in rows)
    payload={'email':'audit@example.test','recovery_code':codes[0],'new_password':'recovered secure password'}
    token=client.cookies.get(security.COOKIE)
    client.cookies.clear()
    assert client.post('/api/auth/recover',json={**payload,'email':'missing@example.test'}).status_code==401
    assert client.post('/api/auth/recover',json=payload).status_code==200
    assert client.post('/api/auth/recover',json=payload).status_code==401
    client.cookies.set(security.COOKIE,token)
    assert client.get('/api/auth/me').status_code==401
    assert client.post('/api/auth/login',json={'email':'audit@example.test','password':'recovered secure password'}).status_code==200


def test_session_revocation_is_scoped_to_current_account(client):
    old=client.cookies.get(security.COOKIE)
    assert client.post('/api/auth/login',json={'email':'audit@example.test','password':'audit regression password'}).status_code==200
    sessions=client.get('/api/auth/sessions').json()
    assert len(sessions)==2 and sum(s['current'] for s in sessions)==1
    revoked=next(s for s in sessions if not s['current'])
    assert client.delete('/api/auth/sessions/'+revoked['id']).status_code==200
    current=client.cookies.get(security.COOKIE)
    client.cookies.clear();client.cookies.set(security.COOKIE,old)
    assert client.get('/api/auth/me').status_code==401
    client.cookies.clear();client.cookies.set(security.COOKIE,current)
    assert client.delete('/api/auth/sessions/'+'f'*64).status_code==404
    assert client.get('/api/auth/me').status_code==200
