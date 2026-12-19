import os
from typing import List, Union
from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # App Information
    APP_NAME: str = "Sanketika-Backend"
    APP_ENV: str = "development"
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    API_V1_PREFIX: str = "/api/v1"

    # Security & JWT
    SECRET_KEY: str = "sanketika_super_secret_jwt_key_change_in_production_9837492"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # MySQL Configuration
    MYSQL_HOST: str = "localhost"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "sanketika_user"
    MYSQL_PASSWORD: str = "sanketika_secure_password"
    MYSQL_DATABASE: str = "sanketika_db"
    DATABASE_URL: str = "mysql+pymysql://sanketika_user:sanketika_secure_password@localhost:3306/sanketika_db"

    # CORS Allowed Origins
    ALLOWED_ORIGINS: Union[str, List[str]] = "http://localhost:3000,http://localhost:5173,http://localhost:8080"

    # AI / ML Models Configuration
    GEMINI_API_KEY: str = ""
    WHISPER_MODEL_SIZE: str = "base"
    SIGN_MODEL_PATH: str = "app/models/weights/isl_sign_model.h5"
    CONFIDENCE_THRESHOLD: float = 0.85

    # RAG Settings
    CHROMA_PERSIST_DIRECTORY: str = "./chroma_db"

    @property
    def cors_origins_list(self) -> List[str]:
        if isinstance(self.ALLOWED_ORIGINS, list):
            return self.ALLOWED_ORIGINS
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )


settings = Settings()
