# ─── Stage 1: Build the React frontend ───
FROM node:20-slim AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --production=false
COPY frontend/ ./
RUN npm run build

# ─── Stage 2: Python backend + serve SPA ───
FROM python:3.11-slim

# Install system deps (no postgresql-client needed for SQLite mode)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Copy built frontend from Stage 1
COPY --from=frontend-builder /app/frontend/dist /app/frontend/dist

# Create writable directories for HF Spaces (runs as uid 1000)
RUN mkdir -p /app/logs /app/data /app/scratch && \
    chmod -R 777 /app/logs /app/data /app/scratch

# Verify frontend build
RUN ls -la /app/frontend/dist/ || { echo "ERROR: Frontend dist missing!"; exit 1; }

# HF Spaces default port
EXPOSE 7860

# Run the application on port 7860
CMD ["uvicorn", "backend.api.main:app", "--host", "0.0.0.0", "--port", "7860"]
