# Voice Agent Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Create a voice agent that captures speech via push-to-talk, transcribes with Whisper, sends to Ollama, and pastes the response into the active window.

**Architecture:** Python CLI script running on host. Push-to-talk (spacebar) triggers microphone recording. Whisper transcribes locally. Ollama (in Docker) generates response. Response is copied to clipboard and pasted via Cmd+V.

**Tech Stack:** Python 3.10+, openai-whisper, sounddevice, pynput, pyperclip, requests

---

## Task 1: Project Setup

**Files:**
- Create: `day-31/requirements.txt`
- Create: `day-31/README.md`

**Step 1: Create project directory**

```bash
mkdir -p "/Users/maksim/git_projects/ai_challenges/day 1/day-31"
```

**Step 2: Create requirements.txt**

```txt
openai-whisper>=20231117
sounddevice>=0.4.6
numpy>=1.24.0
pynput>=1.7.6
pyperclip>=1.8.2
requests>=2.31.0
```

**Step 3: Create README.md**

```markdown
# Day 31: Voice Agent (Speech → LLM → Text)

Голосовой агент с push-to-talk. Распознаёт речь через Whisper, отправляет в Ollama, вставляет ответ в активное окно.

## Требования

- Python 3.10+
- Ollama запущен на http://localhost:11434
- macOS (для Cmd+V вставки)

## Установка

```bash
cd day-31
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Разрешения macOS

1. System Settings → Privacy & Security → Microphone → Terminal (разрешить)
2. System Settings → Privacy & Security → Accessibility → Terminal (разрешить)

## Запуск

```bash
python voice_agent.py
```

## Использование

1. Зажми **пробел** и говори
2. Отпусти — агент распознает речь и отправит в LLM
3. Ответ автоматически вставится в активное окно

## Тестовые запросы

- "Посчитай 15 умножить на 7"
- "Дай определение рекурсии"
- "Расскажи короткий анекдот"
```

**Step 4: Install dependencies**

Run: `cd "/Users/maksim/git_projects/ai_challenges/day 1/day-31" && python -m venv venv && source venv/bin/activate && pip install -r requirements.txt`

Expected: All packages installed successfully

**Step 5: Commit**

```bash
git add day-31/
git commit -m "feat(day-31): init voice agent project with dependencies"
```

---

## Task 2: Audio Recording Module

**Files:**
- Create: `day-31/voice_agent.py`

**Step 1: Create basic audio recording**

```python
#!/usr/bin/env python3
"""Voice Agent: Speech → LLM → Text"""

import sounddevice as sd
import numpy as np
from pynput import keyboard

# Audio settings
SAMPLE_RATE = 16000
CHANNELS = 1

# State
is_recording = False
audio_frames = []


def start_recording():
    """Start recording audio from microphone."""
    global is_recording, audio_frames
    audio_frames = []
    is_recording = True
    print("🔴 Запись...")


def stop_recording() -> np.ndarray:
    """Stop recording and return audio data."""
    global is_recording
    is_recording = False
    if not audio_frames:
        return np.array([])
    return np.concatenate(audio_frames)


def audio_callback(indata, frames, time, status):
    """Callback for audio stream."""
    if is_recording:
        audio_frames.append(indata.copy().flatten())


def main():
    print("🎤 Voice Agent")
    print("   Зажми ПРОБЕЛ чтобы говорить...")
    print("   Ctrl+C для выхода\n")

    # Start audio stream
    stream = sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=CHANNELS,
        dtype=np.float32,
        callback=audio_callback,
    )
    stream.start()

    def on_press(key):
        if key == keyboard.Key.space:
            if not is_recording:
                start_recording()

    def on_release(key):
        if key == keyboard.Key.space:
            audio = stop_recording()
            if len(audio) > 0:
                print(f"⏳ Записано {len(audio) / SAMPLE_RATE:.1f} сек")
            else:
                print("⚠️  Пустая запись")

    with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
        try:
            listener.join()
        except KeyboardInterrupt:
            print("\n👋 Выход")
        finally:
            stream.stop()
            stream.close()


if __name__ == "__main__":
    main()
```

**Step 2: Test audio recording manually**

Run: `cd "/Users/maksim/git_projects/ai_challenges/day 1/day-31" && source venv/bin/activate && python voice_agent.py`

Expected:
- Press and hold spacebar → "🔴 Запись..."
- Release → "⏳ Записано X.X сек"
- Ctrl+C to exit

**Step 3: Commit**

```bash
git add day-31/voice_agent.py
git commit -m "feat(day-31): add audio recording with push-to-talk"
```

---

## Task 3: Whisper Integration

**Files:**
- Modify: `day-31/voice_agent.py`

**Step 1: Add Whisper transcription**

Add imports at top:
```python
import whisper
```

Add after audio settings:
```python
# Whisper model (loaded once at startup)
print("📦 Загрузка Whisper модели...")
whisper_model = whisper.load_model("base")
print("✅ Модель загружена\n")
```

Add transcribe function after stop_recording:
```python
def transcribe(audio: np.ndarray) -> str:
    """Transcribe audio using Whisper."""
    # Whisper expects float32 audio normalized to [-1, 1]
    audio = audio.astype(np.float32)

    # Transcribe
    result = whisper_model.transcribe(
        audio,
        language="ru",
        fp16=False,  # M1/M2/M3 doesn't support fp16
    )
    return result["text"].strip()
```

Update on_release in main:
```python
    def on_release(key):
        if key == keyboard.Key.space:
            audio = stop_recording()
            if len(audio) > SAMPLE_RATE * 0.5:  # At least 0.5 sec
                print("⏳ Распознаю...")
                text = transcribe(audio)
                if text:
                    print(f'💬 "{text}"')
                else:
                    print("⚠️  Не удалось распознать")
            else:
                print("⚠️  Слишком короткая запись")
```

**Step 2: Test Whisper transcription**

Run: `cd "/Users/maksim/git_projects/ai_challenges/day 1/day-31" && source venv/bin/activate && python voice_agent.py`

Expected:
- Model loads on startup
- Press spacebar, say "Привет", release
- Output: 💬 "Привет"

**Step 3: Commit**

```bash
git add day-31/voice_agent.py
git commit -m "feat(day-31): add Whisper speech recognition"
```

---

## Task 4: Ollama Integration

**Files:**
- Modify: `day-31/voice_agent.py`

**Step 1: Add Ollama request function**

Add import:
```python
import requests
```

Add settings:
```python
# Ollama settings
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen2.5:3b"
```

Add function after transcribe:
```python
def ask_ollama(prompt: str) -> str:
    """Send prompt to Ollama and get response."""
    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
            },
            timeout=60,
        )
        response.raise_for_status()
        return response.json()["response"].strip()
    except requests.exceptions.ConnectionError:
        return "❌ Ollama недоступен. Запусти: docker-compose up -d ollama"
    except Exception as e:
        return f"❌ Ошибка: {e}"
```

Update on_release to call Ollama:
```python
    def on_release(key):
        if key == keyboard.Key.space:
            audio = stop_recording()
            if len(audio) > SAMPLE_RATE * 0.5:
                print("⏳ Распознаю...")
                text = transcribe(audio)
                if text:
                    print(f'💬 "{text}"')
                    print("🤖 Думаю...")
                    response = ask_ollama(text)
                    print(f"📝 {response}")
                else:
                    print("⚠️  Не удалось распознать")
            else:
                print("⚠️  Слишком короткая запись")
```

**Step 2: Test Ollama integration**

Run: `cd "/Users/maksim/git_projects/ai_challenges/day 1/day-31" && source venv/bin/activate && python voice_agent.py`

Expected:
- Say "Посчитай два плюс два"
- Output shows LLM response

**Step 3: Commit**

```bash
git add day-31/voice_agent.py
git commit -m "feat(day-31): add Ollama LLM integration"
```

---

## Task 5: Clipboard Paste Output

**Files:**
- Modify: `day-31/voice_agent.py`

**Step 1: Add clipboard paste function**

Add imports:
```python
import pyperclip
import subprocess
import time
```

Add function after ask_ollama:
```python
def paste_response(text: str):
    """Copy text to clipboard and paste via Cmd+V."""
    pyperclip.copy(text)
    time.sleep(0.1)  # Small delay for clipboard

    # Simulate Cmd+V using AppleScript (most reliable for macOS)
    subprocess.run([
        "osascript", "-e",
        'tell application "System Events" to keystroke "v" using command down'
    ], check=True)
```

Update on_release to paste:
```python
    def on_release(key):
        if key == keyboard.Key.space:
            audio = stop_recording()
            if len(audio) > SAMPLE_RATE * 0.5:
                print("⏳ Распознаю...")
                text = transcribe(audio)
                if text:
                    print(f'💬 "{text}"')
                    print("🤖 Думаю...")
                    response = ask_ollama(text)
                    print(f"📝 {response[:50]}...")  # Preview
                    paste_response(response)
                    print("✅ Вставлено!")
                else:
                    print("⚠️  Не удалось распознать")
            else:
                print("⚠️  Слишком короткая запись")
```

**Step 2: Test clipboard paste**

1. Open TextEdit or any text editor
2. Run voice agent in terminal
3. Click on text editor to focus
4. Press spacebar, say "Привет", release
5. Response should appear in text editor

Run: `cd "/Users/maksim/git_projects/ai_challenges/day 1/day-31" && source venv/bin/activate && python voice_agent.py`

Expected: LLM response pasted into active window

**Step 3: Commit**

```bash
git add day-31/voice_agent.py
git commit -m "feat(day-31): add clipboard paste output"
```

---

## Task 6: Final Testing

**Files:**
- None (testing only)

**Step 1: Run all test queries**

1. Open TextEdit or Notes
2. Run voice agent
3. Test each query:

| Query | Expected Result |
|-------|-----------------|
| "Посчитай 15 умножить на 7" | Number 105 (or calculation) |
| "Дай определение рекурсии" | Definition of recursion |
| "Расскажи короткий анекдот" | A short joke |

**Step 2: Final commit**

```bash
git add -A
git commit -m "feat(day-31): complete voice agent with speech-to-LLM-to-text"
```

---

## Final Code Reference

<details>
<summary>Complete voice_agent.py</summary>

```python
#!/usr/bin/env python3
"""Voice Agent: Speech → LLM → Text

Push-to-talk voice agent that:
1. Records audio while spacebar is held
2. Transcribes with Whisper
3. Sends to Ollama LLM
4. Pastes response into active window
"""

import subprocess
import time

import numpy as np
import pyperclip
import requests
import sounddevice as sd
import whisper
from pynput import keyboard

# Audio settings
SAMPLE_RATE = 16000
CHANNELS = 1

# Ollama settings
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen2.5:3b"

# State
is_recording = False
audio_frames = []

# Whisper model (loaded once at startup)
print("📦 Загрузка Whisper модели...")
whisper_model = whisper.load_model("base")
print("✅ Модель загружена\n")


def start_recording():
    """Start recording audio from microphone."""
    global is_recording, audio_frames
    audio_frames = []
    is_recording = True
    print("🔴 Запись...")


def stop_recording() -> np.ndarray:
    """Stop recording and return audio data."""
    global is_recording
    is_recording = False
    if not audio_frames:
        return np.array([])
    return np.concatenate(audio_frames)


def audio_callback(indata, frames, time, status):
    """Callback for audio stream."""
    if is_recording:
        audio_frames.append(indata.copy().flatten())


def transcribe(audio: np.ndarray) -> str:
    """Transcribe audio using Whisper."""
    audio = audio.astype(np.float32)
    result = whisper_model.transcribe(
        audio,
        language="ru",
        fp16=False,
    )
    return result["text"].strip()


def ask_ollama(prompt: str) -> str:
    """Send prompt to Ollama and get response."""
    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
            },
            timeout=60,
        )
        response.raise_for_status()
        return response.json()["response"].strip()
    except requests.exceptions.ConnectionError:
        return "❌ Ollama недоступен. Запусти: docker-compose up -d ollama"
    except Exception as e:
        return f"❌ Ошибка: {e}"


def paste_response(text: str):
    """Copy text to clipboard and paste via Cmd+V."""
    pyperclip.copy(text)
    time.sleep(0.1)
    subprocess.run([
        "osascript", "-e",
        'tell application "System Events" to keystroke "v" using command down'
    ], check=True)


def main():
    print("🎤 Voice Agent")
    print("   Зажми ПРОБЕЛ чтобы говорить...")
    print("   Ctrl+C для выхода\n")

    stream = sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=CHANNELS,
        dtype=np.float32,
        callback=audio_callback,
    )
    stream.start()

    def on_press(key):
        if key == keyboard.Key.space:
            if not is_recording:
                start_recording()

    def on_release(key):
        if key == keyboard.Key.space:
            audio = stop_recording()
            if len(audio) > SAMPLE_RATE * 0.5:
                print("⏳ Распознаю...")
                text = transcribe(audio)
                if text:
                    print(f'💬 "{text}"')
                    print("🤖 Думаю...")
                    response = ask_ollama(text)
                    print(f"📝 {response[:50]}...")
                    paste_response(response)
                    print("✅ Вставлено!")
                else:
                    print("⚠️  Не удалось распознать")
            else:
                print("⚠️  Слишком короткая запись")

    with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
        try:
            listener.join()
        except KeyboardInterrupt:
            print("\n👋 Выход")
        finally:
            stream.stop()
            stream.close()


if __name__ == "__main__":
    main()
```

</details>
