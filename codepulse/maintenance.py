"""Bounded cleanup of expired credentials and old terminal records, never snapshots."""
import os
import time
from sqlalchemy import delete, select
from codepulse.storage import Job, Patch, WorkItem, LoginSession, RecoveryCode, session

TERMINAL={'completed','failed','cancelled','timed_out'}


def days(name,default):
    value=int(os.getenv(name,str(default)))
    if not 1<=value<=3650:raise ValueError('Retention must be between 1 and 3650 days.')
    return value


def cleanup(now=None):
    now=time.time() if now is None else now
    result={}
    with session() as db:
        policies=[(LoginSession,LoginSession.digest,LoginSession.expires<now),
                  (RecoveryCode,RecoveryCode.digest,RecoveryCode.expires<now),
                  (WorkItem,WorkItem.id,(WorkItem.updated<now-days('CODEPULSE_JOB_RETENTION_DAYS',7)*86400)&WorkItem.state.in_(TERMINAL)),
                  (Job,Job.id,(Job.created<now-days('CODEPULSE_JOB_RETENTION_DAYS',7)*86400)&Job.state.in_(TERMINAL)),
                  (Patch,Patch.id,Patch.created<now-days('CODEPULSE_PATCH_RETENTION_DAYS',30)*86400)]
        for model,key,predicate in policies:
            # Fixed-size batches keep cleanup transactions and allocations bounded.
            ids=list(db.scalars(select(key).where(predicate).limit(500)))
            result[model.__tablename__]=db.execute(delete(model).where(key.in_(ids))).rowcount if ids else 0
        db.commit()
    return result
