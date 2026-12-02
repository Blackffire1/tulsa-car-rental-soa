# Use lightweight Python 3.12 base image
FROM python:3.12-slim

# Prevent Python from writing .pyc files and enable live stdout logging
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install Python dependencies first (for faster Docker layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the REST microservice source code
COPY rest_service.py .

# Expose FastAPI port
EXPOSE 8000

# Run FastAPI via Uvicorn
CMD ["uvicorn", "rest_service:app", "--host", "0.0.0.0", "--port", "8000"]
