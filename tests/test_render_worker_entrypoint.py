from pathlib import Path


def test_render_backend_image_runs_managed_worker_launcher():
    dockerfile = (Path(__file__).parents[1] / 'Dockerfile').read_text(encoding='utf-8')
    assert 'COPY run.py .' in dockerfile
    assert 'ENV CODEPULSE_WEB_HOST=0.0.0.0' in dockerfile
    assert 'python run.py --profile standard --with-worker --port ${PORT:-8000}' in dockerfile
    assert 'CMD ["uvicorn"' not in dockerfile
