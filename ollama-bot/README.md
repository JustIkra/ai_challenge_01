# Ollama Telegram Bot

Local LLM assistant powered by Qwen 2.5 7B through Ollama. Runs entirely offline on your Mac.

## Prerequisites

- Docker & Docker Compose
- macOS with Apple Silicon (for Metal GPU acceleration)
- ~5GB free RAM for the model

## Setup Ollama (Host Machine)

Ollama runs on the host (not in Docker) to use Metal GPU acceleration:

```bash
# 1. Install Ollama
brew install ollama

# 2. Start the Ollama service
ollama serve

# 3. Download the model (~4.5GB)
ollama pull qwen2.5:7b

# 4. Verify installation
ollama run qwen2.5:7b "Hello"
```

## Setup Bot

1. Create a bot via [@BotFather](https://t.me/BotFather) and get the token

2. Configure environment:
```bash
cp .env.example .env
# Edit .env and set TELEGRAM_BOT_TOKEN
```

3. Start the bot:
```bash
docker-compose up -d
```

4. Check logs:
```bash
docker-compose logs -f bot
```

## Usage

- Send any text message to get a response
- `/start` - Show welcome message
- `/clear` - Clear conversation history

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `TELEGRAM_BOT_TOKEN` | required | Bot token from BotFather |
| `OLLAMA_HOST` | `http://host.docker.internal:11434` | Ollama API URL |
| `MODEL_NAME` | `qwen2.5:72b-instruct-q3_K_M` | Model to use |
| `CONTEXT_SIZE` | `4096` | Context window in tokens |
| `TEMPERATURE` | `0.3` | Generation temperature |
| `MAX_TOKENS` | `512` | Max response tokens |
| `MAX_INPUT_LENGTH` | `2000` | Max input message length |

## Optimization (Day 28)

Performance comparison for 2x RTX 3090 (48GB VRAM):

| Model | Size | Speed | Notes |
|-------|------|-------|-------|
| qwen2.5:72b (Q4_K_M) | 47GB | 10.5 t/s | Default, uses swap |
| qwen2.5:72b-instruct-q3_K_M | 37GB | **16.5 t/s** | **+57% faster**, fits in VRAM |
| qwen2.5:32b | 19GB | ~25 t/s | Fastest, lower quality |

**Optimization tips:**
- Use Q3_K_M quantization for 72B on 48GB VRAM (37GB fits completely)
- Reduce context_size to 4096 if you don't need long conversations
- Set max_tokens to limit response length
- Optimize system prompt for concise answers

## Architecture

```
Telegram API
    ↓
aiogram 3 (Docker)
    ↓
Ollama API (host.docker.internal:11434)
    ↓
Qwen 2.5 7B (Metal GPU)
```

## Limitations

- Conversation history is stored in memory (lost on restart)
- No authentication - anyone with the bot username can use it
- Voice/image messages are ignored
