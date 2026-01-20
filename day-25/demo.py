#!/usr/bin/env python3
"""
Demo script for Ollama + Qwen 2.5 local LLM.
Day 25 AI Challenge.
"""

import requests
import json


OLLAMA_BASE_URL = "http://localhost:11434"
MODEL_NAME = "qwen2.5:7b-instruct-q4_K_M"


def chat_completion(messages: list[dict], stream: bool = False) -> str:
    """Send chat completion request to Ollama API."""
    url = f"{OLLAMA_BASE_URL}/api/chat"
    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": stream
    }

    response = requests.post(url, json=payload, timeout=120)
    response.raise_for_status()

    data = response.json()
    return data["message"]["content"]


def openai_compatible_completion(messages: list[dict]) -> str:
    """Send chat completion request using OpenAI-compatible endpoint."""
    url = f"{OLLAMA_BASE_URL}/v1/chat/completions"
    payload = {
        "model": MODEL_NAME,
        "messages": messages
    }

    response = requests.post(url, json=payload, timeout=120)
    response.raise_for_status()

    data = response.json()
    return data["choices"][0]["message"]["content"]


def main():
    print("=" * 60)
    print("Ollama + Qwen 2.5 Demo")
    print("=" * 60)

    # Test 1: Russian query
    print("\n[Test 1] Russian query (native Ollama API)")
    print("-" * 40)
    messages_ru = [
        {"role": "user", "content": "Привет! Расскажи о себе в двух предложениях."}
    ]
    response_ru = chat_completion(messages_ru)
    print(f"Q: {messages_ru[0]['content']}")
    print(f"A: {response_ru}")

    # Test 2: English query
    print("\n[Test 2] English query (native Ollama API)")
    print("-" * 40)
    messages_en = [
        {"role": "user", "content": "What is the capital of France? Answer in one sentence."}
    ]
    response_en = chat_completion(messages_en)
    print(f"Q: {messages_en[0]['content']}")
    print(f"A: {response_en}")

    # Test 3: OpenAI-compatible endpoint
    print("\n[Test 3] OpenAI-compatible endpoint")
    print("-" * 40)
    messages_openai = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "What is 2 + 2?"}
    ]
    response_openai = openai_compatible_completion(messages_openai)
    print(f"Q: {messages_openai[1]['content']}")
    print(f"A: {response_openai}")

    print("\n" + "=" * 60)
    print("All tests completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    main()
