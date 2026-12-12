import uvicorn
import threading
from contextlib import nullcontext
if __name__ == '__main__':
    import logging
    from codepulse.env import load_local_env
    load_local_env()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--local-integrations',action='store_true')
    parser.add_argument('--profile',choices=['standard','light-ai','full-ai'],default='standard')
    parser.add_argument('--port',type=int,default=8000)
    parser.add_argument('--with-worker',action='store_true',help='Run a separate durable worker with this local API')
    parser.add_argument('--postgres',action='store_true',help='Use the prepared local PostgreSQL production-candidate database')
    args=parser.parse_args()
    import os
    if args.local_integrations and args.profile == 'light-ai':
        parser.error('--local-integrations cannot be combined with --profile light-ai.')
    args.local_integrations = args.local_integrations or args.profile=='full-ai'
    profile='full-ai' if args.local_integrations else args.profile
    os.environ['CODEPULSE_RUNTIME_PROFILE']=profile
    if profile == 'light-ai':
        from codepulse.local_runtime import configure_light
        configure_light()
    elif profile == 'standard':
        for name in ('CODEPULSE_OLLAMA_MODEL','CODEPULSE_EMBEDDING_MODEL',
                     'CODEPULSE_EMBEDDING_BACKEND','CODEPULSE_OLLAMA_AUTOSTART',
                     'CODEPULSE_SANDBOX_VALIDATED'):
            os.environ.pop(name,None)
    for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
        os.environ.setdefault(name,'1')
    if not 1<=args.port<=65535:
        parser.error('Port must be 1-65535.')
    if args.postgres and profile != 'full-ai':
        parser.error('--postgres requires --profile full-ai.')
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
        worker_stop = None
        worker_thread = None
        if args.with_worker or args.local_integrations:
            os.environ['CODEPULSE_JOB_BACKEND'] = 'redis'
            if not args.postgres:
                from codepulse.storage import migrate
                migrate()
            from codepulse import worker as durable_worker
            if os.name == 'nt':
                logging.getLogger('codepulse.startup').info('worker_launcher_start mode=process')
                worker = subprocess.Popen([sys.executable, '-m', 'codepulse.worker'],
                                          creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                # Render supervises one web process. Keep the durable worker
                # under that process so it cannot be orphaned or reaped while
                # the API remains healthy.
                logging.getLogger('codepulse.startup').info('worker_launcher_start mode=thread')
                worker_stop = threading.Event()
                worker_thread = threading.Thread(target=durable_worker.serve,
                                                 args=(worker_stop,),
                                                 name='codepulse-worker', daemon=True)
                worker_thread.start()
        try:
            uvicorn.run('codepulse.api:app',host=os.getenv('CODEPULSE_WEB_HOST','127.0.0.1'),port=args.port,
                        workers=1, log_level=os.getenv('CODEPULSE_LOG_LEVEL','info'))
        finally:
            if worker_stop:
                worker_stop.set()
                if worker_thread:
                    worker_thread.join(timeout=10)
            if worker:
                worker.terminate()
                worker.wait(timeout=10)
