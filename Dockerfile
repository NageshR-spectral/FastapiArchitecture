# =============================================================================
# STAGE 1: Builder — install dependencies in isolation
# =============================================================================
FROM python:3.12-slim AS builder

WORKDIR /build

# Install build tools required for compiled packages (asyncpg, cryptography, etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# Install into a prefix directory so we can copy cleanly into the runtime stage
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt


# =============================================================================
# STAGE 2: Runtime — minimal, non-root, no build tools
# =============================================================================
FROM python:3.12-slim AS runtime

# Security: create a dedicated non-root user
# -m  = create home directory
# -u  = fixed UID for predictability across container restarts
RUN useradd -m -u 1001 -s /bin/bash appuser

# Copy only the installed packages from builder (no gcc, no libpq-dev)
COPY --from=builder /install /usr/local

WORKDIR /app

# Copy only what the application needs — no dev files, no .env, no test dirs
COPY src/         ./src/
COPY migrations/  ./migrations/
COPY alembic.ini  ./alembic.ini
COPY asgi.py      ./asgi.py

# Environment hardening
ENV PYTHONPATH=/app \
    # Disable .pyc bytecode files (reduces image size)
    PYTHONDONTWRITEBYTECODE=1 \
    # Force unbuffered stdout/stderr so logs appear immediately in cloud log streams
    PYTHONUNBUFFERED=1

# Drop to non-root user before the process starts
USER appuser

EXPOSE 8000

# Production command: Gunicorn process manager + UvicornWorker for async support
#
# -k uvicorn.workers.UvicornWorker   → async-capable worker class
# -w 4                               → tune to (2 × vCPU) for CPU-bound or 1 per vCPU for async
# --timeout 30                       → kill a hung worker after 30s (prevents worker starvation)
# --graceful-timeout 30              → give 30s to finish in-flight requests on SIGTERM
# --keep-alive 5                     → reuse TCP connections from the load balancer
# --access-logfile -                 → write access logs to stdout (captured by container runtime)
# --error-logfile -                  → write error logs to stdout
CMD ["gunicorn", \
     "-k", "uvicorn.workers.UvicornWorker", \
     "-w", "4", \
     "-b", "0.0.0.0:8000", \
     "--timeout", "30", \
     "--graceful-timeout", "30", \
     "--keep-alive", "5", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "asgi:app"]
