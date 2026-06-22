# ── Stage 1: build ──────────────────────────────────────────────────────────
FROM python:3.11-slim AS base

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy and install Python dependencies first (layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Stage 2: app ─────────────────────────────────────────────────────────────
# Copy only the application source — NOT .env, venv, or __pycache__
COPY app.py .

# Copy environment variables into the image (as per request)
COPY .env .

EXPOSE 7860

CMD ["python", "app.py"]
