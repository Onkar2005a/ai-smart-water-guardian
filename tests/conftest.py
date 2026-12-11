"""Safe defaults for test collection; never use a developer's database credentials."""

import os


os.environ["DATABASE_URL"] = (
    "mssql+pyodbc://test:test@localhost/AIWaterGuardian"
    "?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes"
)
os.environ["JWT_SECRET_KEY"] = "unit-test-only-secret-that-is-never-for-deployment"
