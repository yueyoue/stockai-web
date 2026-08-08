from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "StockAI-Web"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True

    DB_HOST: str = "mysql"
    DB_PORT: int = 3306
    DB_NAME: str = "stockai"
    DB_USER: str = "root"
    DB_PASSWORD: str = "StockAI@2026"

    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379

    SECRET_KEY: str = "stockai-secret-key"

    LLM_PROVIDER: str = "deepseek"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "deepseek-chat"
    LLM_BASE_URL: str = "https://api.deepseek.com"

    @property
    def DATABASE_URL(self) -> str:
        return f"mysql+pymysql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}?charset=utf8mb4"

    @property
    def REDIS_URL(self) -> str:
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/0"

    class Config:
        env_file = ".env"


settings = Settings()
