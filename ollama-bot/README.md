# Ollama Telegram Bot

Local LLM data analyst powered by Qwen 2.5 through Ollama. Analyze CSV, JSON, and log files with natural language questions - entirely offline!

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

### Data Analysis (Day 29)

1. Send a data file (CSV, JSON, or log) to the bot
2. Ask questions in natural language:
   - "What errors occur most frequently?"
   - "Show me the top 5 endpoints by response time"
   - "Where do users drop off?"
   - "Summarize the main issues"

### Commands

- `/start` - Show welcome message
- `/clear` - Clear conversation history and uploaded data
- `/data` - Show currently loaded data info

### Supported File Types

| Format | Example |
|--------|---------|
| CSV | `server_logs.csv` - structured data with columns |
| JSON | `events.json` - arrays of objects |
| Log files | `nginx.log`, `app.log` - plain text logs |

### Test Data

Test files are included in `test_data/`:
- `server_logs.csv` - API logs with errors and response times
- `nginx_access.log` - Nginx access logs
- `app_events.json` - User behavior events (page views, purchases, bounces)

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `TELEGRAM_BOT_TOKEN` | required | Bot token from BotFather |
| `OLLAMA_HOST` | `http://host.docker.internal:11434` | Ollama API URL |
| `MODEL_NAME` | `qwen2.5:72b-instruct-q3_K_M` | Model to use |
| `CONTEXT_SIZE` | `8192` | Context window (increased for data analysis) |
| `TEMPERATURE` | `0.3` | Generation temperature |
| `MAX_TOKENS` | `1024` | Max response tokens |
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
