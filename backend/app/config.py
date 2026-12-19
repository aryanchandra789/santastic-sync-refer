"""Application configuration loaded from environment variables.

Isolates operational parameters (DB backend, auth provider, Asia AWS region,
event size cap, and recipient profile visibility) behind explicit settings
with strict production validation and zero hardcoded secrets or demo data.
"""

from dataclasses import dataclass
import os
from pathlib import Path
import secrets

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = BACKEND_DIR / "data"
DEFAULT_EXTENDDB_ENDPOINT = "http://127.0.0.1:18080"
_EPHEMERAL_DEV_JWT_SECRET = secrets.token_urlsafe(48)
_PROD_ENVIRONMENTS = frozenset({"production", "prod", "staging"})


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    environment: str
    db_backend: str  # "sqlite" | "dynamodb"
    sqlite_path: str
    dynamodb_endpoint: str | None
    aws_region: str
    auth_mode: str  # "local" | "cognito"
    jwt_secret: str
    jwt_issuer: str
    jwt_audience: str
    jwt_ttl_seconds: int
    cognito_user_pool_id: str | None
    cognito_app_client_id: str | None
    allowed_origins: list[str]
    max_event_participants: int
    max_wishlist_image_bytes: int
    expose_recipient_location: bool
    jwt_remember_me_ttl_seconds: int = 14 * 24 * 60 * 60


def _load_dotenv_if_present() -> None:
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return
    env_file = BACKEND_DIR / ".env"
    if not env_file.is_file():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        clean_key = key.strip()
        clean_val = val.strip().strip("'").strip('"')
        if clean_key:
            os.environ.setdefault(clean_key, clean_val)


def load_settings() -> Settings:
    _load_dotenv_if_present()
    env = os.environ.get("ENVIRONMENT", "development").strip().lower()
    is_prod = env in _PROD_ENVIRONMENTS

    raw_db_backend = os.environ.get("DB_BACKEND", "dynamodb" if is_prod else "sqlite").strip().lower()
    if raw_db_backend not in {"sqlite", "dynamodb", "extenddb"}:
        raise ValueError(
            f"Unsupported DB_BACKEND '{raw_db_backend}'. Expected 'sqlite', 'dynamodb', or 'extenddb'."
        )

    db_backend = "dynamodb" if raw_db_backend == "extenddb" else raw_db_backend

    sqlite_default = str(DEFAULT_DATA_DIR / "santastic_sync.db")
    sqlite_path = os.environ.get("SQLITE_PATH", sqlite_default).strip()
    dynamodb_endpoint = (
        os.environ.get("DYNAMODB_ENDPOINT", "").strip()
        or os.environ.get("EXTENDDB_ENDPOINT", "").strip()
        or (DEFAULT_EXTENDDB_ENDPOINT if raw_db_backend == "extenddb" else None)
    )

    aws_region = os.environ.get("AWS_REGION", "ap-south-1").strip()
    # Locked Decision D-033: AWS deployment region must be in Asia (ap-*).
    if (is_prod or auth_Requires_asia(os.environ.get("AUTH_MODE", ""), db_backend, dynamodb_endpoint)) and not aws_region.startswith("ap-"):
        raise ValueError(
            f"AWS_REGION '{aws_region}' violates Locked Decision D-033: "
            "AWS deployment region must be in Asia (ap-*)."
        )

    auth_mode = os.environ.get("AUTH_MODE", "cognito" if is_prod else "local").strip().lower()
    if auth_mode not in {"local", "cognito"}:
        raise ValueError(f"Unsupported AUTH_MODE '{auth_mode}'. Expected 'local' or 'cognito'.")

    cognito_user_pool_id = os.environ.get("COGNITO_USER_POOL_ID", "").strip() or None
    cognito_app_client_id = os.environ.get("COGNITO_APP_CLIENT_ID", "").strip() or None

    if auth_mode == "cognito":
        if not cognito_user_pool_id or not cognito_app_client_id:
            raise ValueError(
                "COGNITO_USER_POOL_ID and COGNITO_APP_CLIENT_ID are required when AUTH_MODE=cognito."
            )

    raw_jwt_secret = os.environ.get("JWT_SECRET", "").strip()
    if auth_mode == "local":
        if is_prod and len(raw_jwt_secret) < 32:
            raise ValueError(
                "JWT_SECRET (>= 32 characters) must be explicitly configured when running AUTH_MODE=local in production."
            )
        jwt_secret = raw_jwt_secret if len(raw_jwt_secret) >= 32 else _EPHEMERAL_DEV_JWT_SECRET
    else:
        jwt_secret = raw_jwt_secret or _EPHEMERAL_DEV_JWT_SECRET

    jwt_issuer = os.environ.get("JWT_ISSUER", "santastic-sync").strip()
    jwt_audience = os.environ.get("JWT_AUDIENCE", "santastic-sync-web").strip()
    jwt_ttl_seconds = int(os.environ.get("JWT_TTL_SECONDS", "28800"))
    jwt_remember_me_ttl_seconds = int(
        os.environ.get("JWT_REMEMBER_ME_TTL_SECONDS", str(14 * 24 * 60 * 60))
    )

    default_origins = (
        ""
        if is_prod
        else "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"
    )
    raw_origins = os.environ.get("ALLOWED_ORIGINS", default_origins)
    allowed_origins = [o.strip().rstrip("/") for o in raw_origins.split(",") if o.strip()]
    if is_prod and not allowed_origins:
        raise ValueError("ALLOWED_ORIGINS must be explicitly configured in production.")

    # OQ-008: Keep event participant cap configurable rather than hard-coded.
    max_event_participants = int(os.environ.get("MAX_EVENT_PARTICIPANTS", "200"))
    max_wishlist_image_bytes = int(
        os.environ.get("MAX_WISHLIST_IMAGE_BYTES", str(2 * 1024 * 1024))
    )

    # OQ-040: Do not expose recipient location/profile fields beyond display_name by default.
    expose_recipient_location = _env_bool("EXPOSE_RECIPIENT_LOCATION", default=False)

    return Settings(
        environment=env,
        db_backend=db_backend,
        sqlite_path=sqlite_path,
        dynamodb_endpoint=dynamodb_endpoint,
        aws_region=aws_region,
        auth_mode=auth_mode,
        jwt_secret=jwt_secret,
        jwt_issuer=jwt_issuer,
        jwt_audience=jwt_audience,
        jwt_ttl_seconds=jwt_ttl_seconds,
        cognito_user_pool_id=cognito_user_pool_id,
        cognito_app_client_id=cognito_app_client_id,
        allowed_origins=allowed_origins,
        max_event_participants=max_event_participants,
        max_wishlist_image_bytes=max_wishlist_image_bytes,
        expose_recipient_location=expose_recipient_location,
        jwt_remember_me_ttl_seconds=jwt_remember_me_ttl_seconds,
    )


def auth_Requires_asia(raw_auth_mode: str, db_backend: str, dynamodb_endpoint: str | None) -> bool:
    mode = raw_auth_mode.strip().lower()
    if mode == "cognito":
        return True
    if db_backend == "dynamodb" and not dynamodb_endpoint:
        return True
    return False
