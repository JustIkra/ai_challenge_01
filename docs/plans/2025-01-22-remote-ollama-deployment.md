# Remote LLM Deployment Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Deploy Telegram bot with local LLM (Qwen 2.5 72B) on remote server with 2x RTX 3090 GPUs.

**Architecture:**
```
Remote Server (172.25.0.78)
├── Ollama (NVIDIA GPU container)
│   └── Qwen 2.5 72B (2x RTX 3090, ~48GB VRAM)
└── Telegram Bot (aiogram 3)
    └── connects to Ollama on localhost:11434
```

**Tech Stack:** Docker, NVIDIA Container Toolkit, Ollama, aiogram 3, Python 3.11

---

## Prerequisites Check

**Server Access:**
- SSH: `ssh remote-admin@172.25.0.78`
- Deploy folder: `~/maksim_project/`

**Hardware:**
- 2x NVIDIA RTX 3090 (24GB VRAM each = 48GB total)
- 700GB RAM
- Ubuntu (assumed)

---

### Task 1: Verify Server Environment

**Files:**
- None (remote server check)

**Step 1: SSH to server and check GPU**

```bash
ssh remote-admin@172.25.0.78
```

Then run:
```bash
nvidia-smi
```

Expected: Two RTX 3090 GPUs listed

**Step 2: Check Docker and NVIDIA Container Toolkit**

```bash
docker --version
docker run --rm --gpus all nvidia/cuda:12.0-base nvidia-smi
```

Expected: Docker version and GPU visible inside container

**Step 3: Create project directory**

```bash
mkdir -p ~/maksim_project/ollama-bot
cd ~/maksim_project/ollama-bot
```

**Step 4: Note the results**

Record:
- [ ] GPUs detected: ___
- [ ] Docker version: ___
- [ ] NVIDIA Container Toolkit works: yes/no
- [ ] If no Docker/NVIDIA toolkit, proceed to Task 1b

---

### Task 1b: Install Docker & NVIDIA Toolkit (if needed)

**Step 1: Install Docker**

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
newgrp docker
```

**Step 2: Install NVIDIA Container Toolkit**

```bash
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
curl -s -L https://nvidia.github.io/libnvidia-container/$distribution/libnvidia-container.list | \
  sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
  sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list

sudo apt-get update
sudo apt-get install -y nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
```

**Step 3: Verify installation**

```bash
docker run --rm --gpus all nvidia/cuda:12.0-base nvidia-smi
```

Expected: Both GPUs visible

---

### Task 2: Create Deployment Files

**Files:**
- Create: `~/maksim_project/ollama-bot/docker-compose.yml`
- Create: `~/maksim_project/ollama-bot/Dockerfile`
- Create: `~/maksim_project/ollama-bot/requirements.txt`
- Create: `~/maksim_project/ollama-bot/.env.example`
- Create: `~/maksim_project/ollama-bot/src/` (all bot files)

**Step 1: Create docker-compose.yml**

```yaml
services:
  ollama:
    image: ollama/ollama:latest
    container_name: ollama
    runtime: nvidia
    environment:
      - NVIDIA_VISIBLE_DEVICES=all
    ports:
      - "11434:11434"
    volumes:
      - ollama_data:/root/.ollama
    restart: unless-stopped
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]

  bot:
    build: .
    container_name: ollama-bot
    restart: unless-stopped
    depends_on:
      - ollama
    environment:
      - OLLAMA_HOST=http://ollama:11434
    env_file:
      - .env

volumes:
  ollama_data:
```

**Step 2: Create Dockerfile**

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/

CMD ["python", "-m", "src.main"]
```

**Step 3: Create requirements.txt**

```txt
aiogram>=3.3.0
aiohttp>=3.9.0
pydantic-settings>=2.0.0
```

**Step 4: Create .env.example**

```bash
TELEGRAM_BOT_TOKEN=your_token_here
MODEL_NAME=qwen2.5:72b
CONTEXT_SIZE=8192
TEMPERATURE=0.3
MAX_INPUT_LENGTH=4000
```

---

### Task 3: Copy Bot Source Code

**Files:**
- Copy: `ollama-bot/src/` from local to remote

**Step 1: Update config.py for remote deployment**

Local file `ollama-bot/src/config.py` should have:

```python
"""Bot configuration."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    telegram_bot_token: str
    ollama_host: str = "http://ollama:11434"  # Changed for Docker network
    model_name: str = "qwen2.5:72b"  # Upgraded model
    context_size: int = 8192
    temperature: float = 0.3
    max_input_length: int = 4000  # Increased for larger model

    class Config:
        env_file = ".env"


settings = Settings()
```

**Step 2: Copy files to server**

From local machine:
```bash
cd "/Users/maksim/git_projects/ai_challenges/day 1/ollama-bot"
scp -r src/ remote-admin@172.25.0.78:~/maksim_project/ollama-bot/
scp Dockerfile requirements.txt remote-admin@172.25.0.78:~/maksim_project/ollama-bot/
```

**Step 3: Create docker-compose.yml on server**

```bash
ssh remote-admin@172.25.0.78 "cat > ~/maksim_project/ollama-bot/docker-compose.yml << 'EOF'
services:
  ollama:
    image: ollama/ollama:latest
    container_name: ollama
    runtime: nvidia
    environment:
      - NVIDIA_VISIBLE_DEVICES=all
    ports:
      - \"11434:11434\"
    volumes:
      - ollama_data:/root/.ollama
    restart: unless-stopped
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]

  bot:
    build: .
    container_name: ollama-bot
    restart: unless-stopped
    depends_on:
      - ollama
    environment:
      - OLLAMA_HOST=http://ollama:11434
    env_file:
      - .env

volumes:
  ollama_data:
EOF"
```

---

### Task 4: Configure and Start Services

**Step 1: Create .env file on server**

```bash
ssh remote-admin@172.25.0.78
cd ~/maksim_project/ollama-bot

cat > .env << 'EOF'
TELEGRAM_BOT_TOKEN=<YOUR_ACTUAL_TOKEN>
MODEL_NAME=qwen2.5:72b
CONTEXT_SIZE=8192
TEMPERATURE=0.3
MAX_INPUT_LENGTH=4000
EOF
```

Replace `<YOUR_ACTUAL_TOKEN>` with real Telegram bot token.

**Step 2: Start Ollama container**

```bash
docker-compose up -d ollama
```

Expected: Container starts

**Step 3: Download Qwen 2.5 72B model**

```bash
docker exec -it ollama ollama pull qwen2.5:72b
```

Expected: ~40GB download, takes time depending on internet speed

**Step 4: Verify model loaded on GPU**

```bash
docker exec -it ollama ollama run qwen2.5:72b "Hello, who are you?"
```

Check GPU usage:
```bash
nvidia-smi
```

Expected: Both GPUs showing memory usage

---

### Task 5: Start Bot and Test

**Step 1: Build and start bot**

```bash
cd ~/maksim_project/ollama-bot
docker-compose up -d --build bot
```

**Step 2: Check logs**

```bash
docker-compose logs -f bot
```

Expected: "Bot started" or similar

**Step 3: Test via Telegram**

1. Open Telegram
2. Find your bot
3. Send `/start`
4. Send a test message

Expected: Response from Qwen 2.5 72B

**Step 4: Verify GPU usage during generation**

```bash
watch -n 1 nvidia-smi
```

Expected: GPU utilization increases during inference

---

### Task 6: Commit Changes

**Step 1: Add remote deployment config to local repo**

Create `ollama-bot/docker-compose.remote.yml`:

```yaml
# For deployment on remote server with NVIDIA GPUs
services:
  ollama:
    image: ollama/ollama:latest
    container_name: ollama
    runtime: nvidia
    environment:
      - NVIDIA_VISIBLE_DEVICES=all
    ports:
      - "11434:11434"
    volumes:
      - ollama_data:/root/.ollama
    restart: unless-stopped
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]

  bot:
    build: .
    container_name: ollama-bot
    restart: unless-stopped
    depends_on:
      - ollama
    environment:
      - OLLAMA_HOST=http://ollama:11434
    env_file:
      - .env

volumes:
  ollama_data:
```

**Step 2: Update config.py for flexible host**

```python
ollama_host: str = "http://ollama:11434"  # Works in Docker network
model_name: str = "qwen2.5:72b"  # Default to large model
```

**Step 3: Commit**

```bash
git add ollama-bot/
git commit -m "feat(day-27): add remote deployment config for NVIDIA GPUs

- Add docker-compose.remote.yml for 2x RTX 3090 setup
- Update config for Qwen 2.5 72B model
- Ollama runs with GPU acceleration via nvidia runtime

Co-Authored-By: Claude Opus 4.5 <noreply@anthropic.com>"
```

---

## Quick Reference Commands

**On Remote Server:**
```bash
# Start everything
cd ~/maksim_project/ollama-bot
docker-compose up -d

# Check status
docker-compose ps
docker-compose logs -f

# Stop
docker-compose down

# Restart bot only
docker-compose restart bot

# Check GPU
nvidia-smi

# Pull different model
docker exec ollama ollama pull <model-name>
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| GPU not detected in container | Check `nvidia-ctk runtime configure --runtime=docker` |
| Out of VRAM | Use smaller model: `qwen2.5:32b` |
| Bot can't connect to Ollama | Check `docker network ls`, ensure same network |
| Slow generation | Normal for 72B, ~20 tok/s expected |

---

## Acceptance Criteria

- [ ] SSH access to server works
- [ ] Docker + NVIDIA Container Toolkit installed
- [ ] Ollama container starts with GPU access
- [ ] Qwen 2.5 72B model downloaded
- [ ] Bot responds to `/start`
- [ ] Bot generates responses using GPU
- [ ] Both GPUs utilized during inference
