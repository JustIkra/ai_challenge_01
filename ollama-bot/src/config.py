"""Bot configuration settings."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Telegram
    telegram_bot_token: str

    # Ollama
    ollama_host: str = "http://ollama:11434"  # Docker network default
    model_name: str = "qwen2.5:72b-instruct-q3_K_M"  # Q3_K_M quantization - 57% faster
    context_size: int = 4096  # Reduced for speed (was 8192)
    temperature: float = 0.3
    max_tokens: int = 512  # Limit response length for speed

    # Limits
    max_input_length: int = 2000

    # System prompt - optimized for concise responses
    system_prompt: str = (
        "You are a concise assistant. Give short, direct answers (1-3 sentences). "
        "Skip unnecessary explanations. If unsure, say so briefly."
    )

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
