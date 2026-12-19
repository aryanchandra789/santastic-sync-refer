FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /srv/app

RUN groupadd --system santastic && useradd --system --gid santastic --create-home santastic

COPY requirements.txt /srv/app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /srv/app/requirements.txt

COPY assignment_and_repair_engine.py lambda_handler.py /srv/app/
COPY app /srv/app/app

RUN mkdir -p /srv/app/data && chown -R santastic:santastic /srv/app
USER santastic

EXPOSE 8000

# Disable uvicorn raw URL access logs so only FastAPI's token-redacting middleware logs requests
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
