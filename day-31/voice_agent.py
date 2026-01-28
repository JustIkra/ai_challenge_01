#!/usr/bin/env python3
"""Voice Agent: Speech -> LLM -> Text"""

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
OLLAMA_MODEL = "qwen2.5:7b"

# State
is_recording = False
audio_frames = []

# Whisper model (loaded once at startup)
print("Loading Whisper model...")
whisper_model = whisper.load_model("base")
print("Model loaded\n")


def start_recording():
    """Start recording audio from microphone."""
    global is_recording, audio_frames
    audio_frames = []
    is_recording = True
    print("Recording...")


def stop_recording() -> np.ndarray:
    """Stop recording and return audio data."""
    global is_recording
    is_recording = False
    if not audio_frames:
        return np.array([])
    return np.concatenate(audio_frames)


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


def ask_ollama(prompt: str) -> str:
    """Send prompt to Ollama and get response."""
    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "system": "Отвечай кратко и по делу на русском языке.",
                "stream": False,
            },
            timeout=60,
        )
        response.raise_for_status()
        return response.json()["response"].strip()
    except requests.exceptions.ConnectionError:
        return "Ollama unavailable. Run: docker-compose up -d ollama"
    except Exception as e:
        return f"Error: {e}"


def paste_response(text: str):
    """Copy text to clipboard and paste via Cmd+V."""
    pyperclip.copy(text)
    time.sleep(0.1)  # Small delay for clipboard

    # Simulate Cmd+V using AppleScript (most reliable for macOS)
    subprocess.run([
        "osascript", "-e",
        'tell application "System Events" to keystroke "v" using command down'
    ], check=True)


def audio_callback(indata, frames, time, status):
    """Callback for audio stream."""
    if is_recording:
        audio_frames.append(indata.copy().flatten())


def main():
    print("Voice Agent")
    print("   Hold SPACE to speak...")
    print("   Ctrl+C to exit\n")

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
            if len(audio) > SAMPLE_RATE * 0.5:
                print("Transcribing...")
                text = transcribe(audio)
                if text:
                    print(f'"{text}"')
                    print("Thinking...")
                    response = ask_ollama(text)
                    print(f"Response: {response[:50]}...")  # Preview
                    paste_response(response)
                    print("Pasted!")
                else:
                    print("Could not transcribe")
            else:
                print("Recording too short")

    with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
        try:
            listener.join()
        except KeyboardInterrupt:
            print("\nExit")
        finally:
            stream.stop()
            stream.close()


if __name__ == "__main__":
    main()
