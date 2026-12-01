FROM python:3.13-slim

WORKDIR /renderer

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chmod=0644 app.py .

USER 65534:65534

CMD ["uvicorn","app:app","--uds","/run/renderer/renderer.sock"]
