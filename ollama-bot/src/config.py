"""Bot configuration settings."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Telegram
    telegram_bot_token: str

    # Ollama
    ollama_host: str = "http://ollama:11434"  # Docker network default
    model_name: str = "qwen2.5:72b"  # 72B for GPU servers
    context_size: int = 8192
    temperature: float = 0.3

    # Limits
    max_input_length: int = 2000

    # System prompt
    system_prompt: str = (
        "You are a helpful assistant. Provide clear, accurate, and concise answers. "
        "Be direct and factual. If you don't know something, say so."
    )

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
