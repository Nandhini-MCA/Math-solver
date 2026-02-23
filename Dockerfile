# ============================================================
#  EduSmart AI Tutor — Dockerfile (updated for new structure)
#  Builds from project root context, uses backend/ + frontend/
# ============================================================

FROM python:3.11-slim AS builder

WORKDIR /install
RUN apt-get update && apt-get install -y --no-install-recommends gcc libffi-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install/packages -r requirements.txt


FROM python:3.11-slim AS runtime

LABEL maintainer="Mohammed Majeed"
LABEL description="EduSmart AI Tutor — Flask + SQLite + Gemini AI"
LABEL version="1.0"

RUN addgroup --system edusmart && adduser --system --ingroup edusmart edusmart

WORKDIR /app

# Copy installed packages
COPY --from=builder /install/packages /usr/local

# Copy backend source (app.py)
COPY backend/app.py .

# Copy frontend templates → same relative path app.py expects
COPY frontend/templates/ ../frontend/templates/

# Copy dependencies list
COPY requirements.txt .

# Persistent data directory
RUN mkdir -p /app/data && chown -R edusmart:edusmart /app /app/../frontend

USER edusmart

EXPOSE 5000

ENV FLASK_APP=app.py \
    FLASK_ENV=production \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000')" || exit 1

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "4", "--timeout", "120", \
    "--access-logfile", "-", "--error-logfile", "-", "app:app"]
