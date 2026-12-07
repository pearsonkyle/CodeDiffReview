# Stage 1: Build the website frontend
FROM node:20-slim AS web-builder

WORKDIR /app/website

# Install dependencies first for better caching
COPY website/package.json website/package-lock.json* ./
RUN npm ci

# Copy website source and build
COPY website/ ./
RUN npm run build

# Stage 2: Python builder
FROM python:3.12-slim AS python-builder

WORKDIR /app

# Install system dependencies required for building Python packages
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    make \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy project files
COPY pyproject.toml README.md LICENSE MANIFEST.in ./
COPY src/ ./src/

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir .

# Stage 3: Production environment
FROM python:3.12-slim

# OCI Annotations
ARG CGC_VERSION=0.9.0
LABEL org.opencontainers.image.title="CodeDiffReview"
LABEL org.opencontainers.image.description="Code graph, diff review and repository maps for AI agents (a CodeGraphContext fork)"
LABEL org.opencontainers.image.url="https://github.com/pearsonkyle/CodeDiffReview"
LABEL org.opencontainers.image.source="https://github.com/pearsonkyle/CodeDiffReview"
LABEL org.opencontainers.image.licenses="MIT"
LABEL org.opencontainers.image.version="${CGC_VERSION}"

# Runtime tools: git for explain-diff, history and hooks; curl for healthchecks.
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Mounted repositories are owned by whoever runs the container (often a host
# UID with no account here); git must still read them.
RUN git config --system --add safe.directory '*'

# Create a non-root user for security
RUN groupadd -r cgc && useradd -r -g cgc -u 1000 cgc

# Set working directories and permissions. HOME stays writable for any UID so
# `docker run --user "$(id -u):$(id -g)"` (what scripts/cdr-docker does) works.
RUN mkdir -p /workspace /home/cgc/.codegraphcontext && \
    chown -R cgc:cgc /workspace /home/cgc && \
    chmod 1777 /home/cgc && chmod 0777 /home/cgc/.codegraphcontext

# Copy built python packages and executables
COPY --from=python-builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
# Every console script: cdr, and the cgc / codegraphcontext aliases.
COPY --from=python-builder /usr/local/bin /usr/local/bin

# Copy source code (this contains the mcp server files, etc)
COPY --from=python-builder /app/src /app/src

# Copy built website into the viz/dist directory
COPY --from=web-builder /app/website/dist /app/src/codegraphcontext/viz/dist

# Set permissions for source code
RUN chown -R cgc:cgc /app/src

# Copy entrypoint script
COPY scripts/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# Switch to non-root user
USER cgc

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV CGC_HOME=/home/cgc/.codegraphcontext
ENV PYTHONPATH=/app/src
ENV HOME=/home/cgc

# Expose port for the visualization server
EXPOSE 8080

# Default working directory for user code
WORKDIR /workspace

# Health check to verify CLI runs correctly
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD ["cdr", "--version"]

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["cdr", "help"]
