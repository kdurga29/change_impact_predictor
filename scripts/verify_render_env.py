"""Fail-closed, non-secret validation for the free Render deployment profile."""
import os
from urllib.parse import urlsplit


def required(name):
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is required")
    return value


def main():
    if required("CODEPULSE_ENV") != "production":
        raise RuntimeError("CODEPULSE_ENV must be production")
    for name in ("CODEPULSE_DATABASE_URL", "CODEPULSE_MIGRATION_DATABASE_URL", "CODEPULSE_REDIS_URL"):
        if not required(name).startswith(("postgresql" if "DATABASE" in name else "redis")):
            raise RuntimeError(f"{name} has an unsupported scheme")
    origins = [item.strip() for item in required("CODEPULSE_ALLOWED_ORIGINS").split(",")]
    if not origins or any(urlsplit(item).scheme != "https" or not urlsplit(item).hostname for item in origins):
        raise RuntimeError("CODEPULSE_ALLOWED_ORIGINS must contain HTTPS origins only")
    if required("CODEPULSE_JOB_BACKEND") != "redis":
        raise RuntimeError("CODEPULSE_JOB_BACKEND must be redis")
    if os.getenv("CODEPULSE_RUNTIME_PROFILE", "standard") != "standard":
        raise RuntimeError("Render free deployment must use the standard profile")
    if os.getenv("CODEPULSE_MAX_ACTIVE_WORKERS", "1") != "1":
        raise RuntimeError("CODEPULSE_MAX_ACTIVE_WORKERS must be 1 on 512 MB")
    if os.getenv("CODEPULSE_PUBLIC_REGISTRATION", "0") == "1":
        raise RuntimeError("Public registration must remain disabled")
    for name in ("CODEPULSE_EMBEDDING_MODEL", "CODEPULSE_OLLAMA_MODEL", "CODEPULSE_RUNNER_IMAGE"):
        if os.getenv(name, "").strip():
            raise RuntimeError(f"{name} must be empty until separate AI hosting is configured")
    for name in ("KINDE_CLIENT_ID", "KINDE_CLIENT_SECRET", "KINDE_ISSUER_URL",
                 "KINDE_SITE_URL", "KINDE_POST_LOGIN_REDIRECT_URL",
                 "KINDE_POST_LOGOUT_REDIRECT_URL", "KINDE_AUDIENCE"):
        required(name)
    print("Render production environment contract passed; secret values were not displayed.")


if __name__ == "__main__":
    main()
