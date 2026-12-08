"""Measure real Requests cold/warm semantic retrieval, separately from inference."""
import cProfile
import json
import os
from pathlib import Path
import pstats
import io
import time
import uuid


def main():
    root=Path(__file__).resolve().parents[1]
    snapshot=json.loads((root/'.codepulse/requests-manual.json').read_text(encoding='utf-8-sig'))
    files=snapshot.get('files',snapshot)
    vector=root/'.codepulse'/('profile-vectors-'+uuid.uuid4().hex+'.db')
    os.environ.update(CODEPULSE_EMBEDDING_MODEL=str(root/'models/codebert-base'),CODEPULSE_EMBEDDING_BACKEND='transformers',
                      CODEPULSE_VECTOR_PATH=str(vector),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    from codepulse.retrieval import search
    report={'scope':'Actual imported Requests source; retrieval only, no Ollama/agent or end-to-end latency claim.',
            'new_vector_store_existed':vector.exists(),'runs':[]}
    profiler=cProfile.Profile()
    for label in ('cold','warm'):
        started=time.monotonic()
        profiler.enable()
        evidence,metadata=search(files,'How are requests prepared and sent?')
        profiler.disable()
        report['runs'].append({'cache':label,'elapsed_seconds':round(time.monotonic()-started,3),
                               'metadata':metadata,'sources':[{'file':p['file'],'line':p['line']} for p in evidence]})
    stream=io.StringIO()
    pstats.Stats(profiler,stream=stream).sort_stats('cumulative').print_stats(25)
    report['profile']=stream.getvalue()
    (root/'docs/benchmarks/release-retrieval-profile.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
