from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    OPENAI_API_KEY: str
    OPENAI_MODEL: str = "gpt-4.1-mini"

    # safety / limits
    MAX_TEXT_CHARS: int = 20000
    MIN_TEXT_CHARS: int = 200

    class Config:
        env_file = ".env"


settings = Settings()
