"""Safe defaults for test collection; never use a developer's database credentials."""

import os


if os.environ.get("AIWG_RUN_DB_INTEGRATION") == "1":
    if not os.environ.get("AIWG_ENV_FILE"):
        raise RuntimeError("Live SQL integration requires AIWG_ENV_FILE to point to the protected runtime config.")
else:
    os.environ["DATABASE_URL"] = (
        "mssql+pyodbc://test:test@localhost/AIWaterGuardian"
        "?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes"
    )
    os.environ["JWT_SECRET_KEY"] = "unit-test-only-secret-that-is-never-for-deployment"
