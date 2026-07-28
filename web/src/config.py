from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    data_dir: str = "/data"
    log_level: str = "INFO"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
