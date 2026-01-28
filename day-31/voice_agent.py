#!/usr/bin/env python3
"""Voice Agent: Speech -> LLM -> Text"""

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
    print("Recording...")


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
            if len(audio) > 0:
                print(f"Recorded {len(audio) / SAMPLE_RATE:.1f} sec")
            else:
                print("Empty recording")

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
