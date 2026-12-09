FROM python:3.12-slim

WORKDIR /app

COPY collector.py main.py ./

RUN pip install --no-cache-dir fastapi uvicorn psutil websockets

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]