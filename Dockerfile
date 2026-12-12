FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY frontend frontend
# chạy non-root; DB + logs nằm trong volume /app/data
RUN useradd -m app && mkdir -p /app/data /app/logs && chown -R app /app
USER app
ENV DATABASE_URL=sqlite+aiosqlite:////app/data/devsecops.db
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request as u;u.urlopen('http://127.0.0.1:8000/health')"
# 1 worker: hàng đợi PR nằm trong RAM, nhiều worker sẽ chia đôi hàng đợi
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
