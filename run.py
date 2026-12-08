import uvicorn
from contextlib import nullcontext
if __name__ == '__main__':
    import logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--local-integrations',action='store_true')
    parser.add_argument('--profile',choices=['standard','full-ai'],default='standard')
    parser.add_argument('--port',type=int,default=8000)
    parser.add_argument('--with-worker',action='store_true',help='Run a separate durable worker with this local API')
    parser.add_argument('--postgres',action='store_true',help='Use the prepared local PostgreSQL production-candidate database')
    args=parser.parse_args()
    import os
    args.local_integrations = args.local_integrations or args.profile=='full-ai'
    os.environ['CODEPULSE_RUNTIME_PROFILE']='full-ai' if args.local_integrations else 'standard'
    if not args.local_integrations:
        for name in ('CODEPULSE_OLLAMA_MODEL','CODEPULSE_EMBEDDING_MODEL','CODEPULSE_SANDBOX_VALIDATED'):
            os.environ.pop(name,None)
    for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
        os.environ.setdefault(name,'1')
    if not 1<=args.port<=65535:
        parser.error('Port must be 1-65535.')
    if args.local_integrations:
        from codepulse.local_runtime import services
    with services() if args.local_integrations else nullcontext():
        import os, subprocess, sys
        if args.postgres:
            import json
            from pathlib import Path
            profile=Path(__file__).resolve().parent/'.codepulse/production-postgres/profile.json'
            os.environ['CODEPULSE_DATABASE_URL']=json.loads(profile.read_text(encoding='utf-8'))['database_url']
            os.environ['CODEPULSE_AUTO_MIGRATE']='0'
        worker = None
        if args.with_worker or args.local_integrations:
            os.environ['CODEPULSE_JOB_BACKEND'] = 'redis'
            if not args.postgres:
                from codepulse.storage import migrate
                migrate()
            worker = subprocess.Popen([sys.executable, '-m', 'codepulse.worker'],
                                      creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        try:
            uvicorn.run('codepulse.api:app',host='127.0.0.1',port=args.port)
        finally:
            if worker:
                worker.terminate()
                worker.wait(timeout=10)
