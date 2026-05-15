# Use official Python image
FROM python:3.11-slim-bookworm

# Set working directory inside the container
WORKDIR /app

# Copy only the requirements first (for caching)
COPY inference_service/requirements.txt .

# Install dependencies
RUN pip install --default-timeout=300 --retries=10 -r requirements.txt

# Copy shared models and service code
COPY shared/ ./shared/
COPY inference_service/ .

# Expose port for this service
EXPOSE 8001

# Default command to run the service
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
