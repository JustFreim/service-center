import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv(
        "DATABASE_URL", "postgresql+psycopg2://service:service@localhost:5432/service"
    )
    secret_key: str = os.getenv("SECRET_KEY", "dev-secret-key-change-me-0123456789abcdef")
    token_minutes: int = int(os.getenv("TOKEN_MINUTES", "480"))
    bcrypt_rounds: int = int(os.getenv("BCRYPT_ROUNDS", "12"))


settings = Settings()
