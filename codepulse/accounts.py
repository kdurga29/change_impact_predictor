"""Password-authenticated self-service only; no privileged account administration."""
import secrets
import time
from fastapi import APIRouter,Depends,HTTPException,Request,Response
from pydantic import BaseModel,Field
from sqlalchemy import delete,select
from codepulse.storage import User,LoginSession,RecoveryCode,session,lock_record
from codepulse.security import current_user,verify_password,password_hash,token_digest,rate_limit,COOKIE

router=APIRouter(prefix='/api/auth')


class PasswordCheck(BaseModel):
    current_password:str=Field(min_length=1,max_length=128)


class PasswordChange(PasswordCheck):
    new_password:str=Field(min_length=12,max_length=128)


class Recovery(BaseModel):
    email:str=Field(min_length=3,max_length=254)
    recovery_code:str=Field(min_length=20,max_length=128)
    new_password:str=Field(min_length=12,max_length=128)


def verified_owner(db,user,password):
    stored=lock_record(db,User,user.id)
    if not stored or not verify_password(password,stored.password):
        raise HTTPException(401,'Current password is invalid.')
    return stored


@router.post('/password')
def change_password(data:PasswordChange,response:Response,user=Depends(current_user)):
    rate_limit('password:'+user.id,5,900)
    with session() as db:
        stored=verified_owner(db,user,data.current_password)
        stored.password=password_hash(data.new_password)
        db.execute(delete(LoginSession).where(LoginSession.user_id==user.id))
        db.execute(delete(RecoveryCode).where(RecoveryCode.user_id==user.id))
        db.commit()
    response.delete_cookie(COOKIE,path='/')
    return {'changed':True,'all_sessions_revoked':True,'sign_in_required':True}


@router.post('/recovery-codes')
def recovery_codes(data:PasswordCheck,user=Depends(current_user)):
    rate_limit('recovery-issue:'+user.id,3,3600)
    codes=[secrets.token_urlsafe(24) for _ in range(5)]
    with session() as db:
        verified_owner(db,user,data.current_password)
        db.execute(delete(RecoveryCode).where(RecoveryCode.user_id==user.id))
        for code in codes:
            db.add(RecoveryCode(digest=token_digest(user.id+':'+code),user_id=user.id,expires=time.time()+365*86400))
        db.commit()
    return {'codes':codes,'expires_in_days':365,'notice':'Store offline. Shown only once. Recovery revokes every session and remaining code.'}


@router.post('/recover')
def recover(data:Recovery,request:Request,response:Response):
    email=data.email.strip().lower()
    rate_limit('recover-ip:'+(request.client.host if request.client else 'unknown'),5,900)
    rate_limit('recover-account:'+token_digest(email),5,3600)
    with session() as db:
        user=db.scalar(select(User).where(User.email==email))
        if user:
            user=lock_record(db,User,user.id)
        digest=token_digest((user.id if user else 'missing')+':'+data.recovery_code)
        code=db.get(RecoveryCode,digest)
        if not user or not code or code.user_id!=user.id or code.expires<=time.time():
            raise HTTPException(401,'Recovery credentials are invalid or expired.')
        # Owner lock makes replay/rotation/password changes mutually exclusive.
        user.password=password_hash(data.new_password)
        db.execute(delete(RecoveryCode).where(RecoveryCode.user_id==user.id))
        db.execute(delete(LoginSession).where(LoginSession.user_id==user.id))
        db.commit()
    response.delete_cookie(COOKIE,path='/')
    return {'recovered':True,'all_sessions_revoked':True,'sign_in_required':True}


@router.get('/sessions')
def sessions(request:Request,user=Depends(current_user)):
    current=token_digest(request.cookies[COOKIE])
    with session() as db:
        return [{'id':s.digest,'created':s.expires-86400,'expires':s.expires,'current':s.digest==current}
                for s in db.scalars(select(LoginSession).where(LoginSession.user_id==user.id,LoginSession.expires>time.time()).order_by(LoginSession.expires.desc()).limit(100))]


@router.delete('/sessions/{session_id}')
def revoke_session(session_id:str,request:Request,response:Response,user=Depends(current_user)):
    with session() as db:
        changed=db.execute(delete(LoginSession).where(LoginSession.user_id==user.id,LoginSession.digest==session_id)).rowcount
        if not changed:raise HTTPException(404,'Session not found.')
        db.commit()
    if session_id==token_digest(request.cookies[COOKIE]):response.delete_cookie(COOKIE,path='/')
    return {'revoked':True}
