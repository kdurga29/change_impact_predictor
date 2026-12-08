FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -u 10001 -m codepulse
COPY codepulse codepulse
COPY codepulse_core codepulse_core
COPY demo demo
USER codepulse
EXPOSE 8000
CMD ["uvicorn","codepulse.api:app","--host","0.0.0.0","--port","8000"]
