"""AWS Lambda ASGI entry point wrapping the FastAPI application via Mangum.

Per docs/ARCHITECTURE.md and docs/DEPLOYMENT.md:
  - Runs the same FastAPI application and domain services in AWS Lambda behind
    Amazon API Gateway HTTP API as in local development.
"""

from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from mangum import Mangum

from app.main import app

handler = Mangum(app, lifespan="off")
lambda_handler = handler
