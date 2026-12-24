from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SIMRUNNER_", env_file=".env")

    container_url: str = "https://divepublic.blob.core.windows.net/divers-license"
    timeout_seconds: int = 60
    max_outputs: int = 20  # every requested output is loaded into memory, so cap it per request
    max_parts: int = 10
    database_url: str = "postgresql+asyncpg://postgres:dev@localhost:5432/simrunner"


settings = Settings()
