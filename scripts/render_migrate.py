"""Run production migrations with the owner URL supplied by the platform.

The application always runs with CODEPULSE_DATABASE_URL, which must identify
the restricted runtime role. This command is intended for Render's free build
step, where paid-only pre-deploy commands are unavailable. It never prints a
connection string or writes credentials to disk.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    migration_url = os.getenv("CODEPULSE_MIGRATION_DATABASE_URL", "").strip()
    runtime_url = os.getenv("CODEPULSE_DATABASE_URL", "").strip()
    if not migration_url:
        raise SystemExit("CODEPULSE_MIGRATION_DATABASE_URL is required for production migrations.")
    if not runtime_url:
        raise SystemExit("CODEPULSE_DATABASE_URL is required for the restricted runtime role.")
    for name, value in (("CODEPULSE_MIGRATION_DATABASE_URL", migration_url),
                        ("CODEPULSE_DATABASE_URL", runtime_url)):
        if not value.startswith("postgresql"):
            raise SystemExit(f"{name} must be a PostgreSQL SQLAlchemy URL.")
    os.environ["CODEPULSE_DATABASE_URL"] = migration_url
    os.environ["CODEPULSE_AUTO_MIGRATE"] = "0"
    from codepulse.storage import migrate, database
    database.cache_clear()
    migrate()
    print("Production database migrations completed; credentials were not displayed.")


if __name__ == "__main__":
    main()
