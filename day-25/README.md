# Day 25: Local LLM with Ollama + Qwen 2.5

Run a local LLM (Qwen 2.5-7B) with Docker and interact via CLI and API.

## Quick Start

### 1. Start Ollama

```bash
docker-compose up -d
```

### 2. Pull the Model

```bash
docker exec -it ollama ollama pull qwen2.5:7b-instruct-q4_K_M
```

First pull downloads ~4GB. Progress shown in terminal.

### 3. CLI Chat

```bash
docker exec -it ollama ollama run qwen2.5:7b-instruct-q4_K_M
```

Type your message and press Enter. Use `/bye` to exit.

### 4. API Request

```bash
curl http://localhost:11434/api/chat -d '{
  "model": "qwen2.5:7b-instruct-q4_K_M",
  "messages": [{"role": "user", "content": "Hello!"}],
  "stream": false
}'
```

### 5. Python Demo

```bash
pip install requests
python demo.py
```

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `POST /api/chat` | Native Ollama chat completion |
| `POST /v1/chat/completions` | OpenAI-compatible endpoint |
| `GET /api/tags` | List available models |

## Commands

```bash
# List models
docker exec -it ollama ollama list

# Show model info
docker exec -it ollama ollama show qwen2.5:7b-instruct-q4_K_M

# Remove model
docker exec -it ollama ollama rm qwen2.5:7b-instruct-q4_K_M

# Stop Ollama
docker-compose down

# Stop and remove model data
docker-compose down -v
```

## Model Info

- **Name:** Qwen 2.5-7B Instruct (Q4_K_M quantization)
- **Size:** ~4GB
- **Type:** Chat/Instruction following
- **Languages:** English, Chinese, and other languages including Russian

## System Requirements

- Docker
- 8GB+ RAM (16GB recommended)
- ~5GB disk space for model
