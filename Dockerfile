# Stage 1: Backend
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies that might be needed for some python packages
RUN apt-get update && apt-get install -y --no-install-recommends gcc curl && rm -rf /var/lib/apt/lists/*

# Copy dependency files
COPY requirements.txt pyproject.toml ./

# Install uv, a high-performance Python package installer
RUN pip install uv

# Install Python dependencies using uv
RUN uv pip install --no-cache-dir -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu --system

# Copy application source code
COPY src/ ./src/
COPY data/ ./data/

# Expose the port the app runs on
EXPOSE 8000

# Add the 'src' directory to Python's path to fix module imports
ENV PYTHONPATH "${PYTHONPATH}:/app/src"

# Run the application
# Use a long timeout to prevent workers from being killed during slow AI model responses.
# Change directory to src so that local module imports work correctly.
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "--timeout", "360", "src.api:app"]
