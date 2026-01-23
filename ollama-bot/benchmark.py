#!/usr/bin/env python3
"""Benchmark script for Ollama model optimization."""

import json
import time
import subprocess
import sys
from dataclasses import dataclass


@dataclass
class BenchmarkResult:
    model: str
    test_name: str
    total_time: float  # seconds
    load_time: float  # seconds (model loading)
    prompt_eval_time: float  # seconds
    generation_time: float  # seconds
    prompt_tokens: int
    output_tokens: int
    tokens_per_second: float
    response: str


def run_benchmark(host: str, model: str, prompt: str, test_name: str) -> BenchmarkResult | None:
    """Run a single benchmark test."""
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {
            "num_ctx": 4096,  # Smaller context for speed
            "temperature": 0.3,
        }
    })

    start = time.time()
    try:
        result = subprocess.run(
            ["curl", "-s", f"{host}/api/chat", "-d", payload],
            capture_output=True,
            text=True,
            timeout=300
        )
        elapsed = time.time() - start

        if result.returncode != 0:
            print(f"  ERROR: curl failed: {result.stderr}")
            return None

        data = json.loads(result.stdout)

        # Convert nanoseconds to seconds
        load_time = data.get("load_duration", 0) / 1e9
        prompt_eval_time = data.get("prompt_eval_duration", 0) / 1e9
        generation_time = data.get("eval_duration", 0) / 1e9
        output_tokens = data.get("eval_count", 0)
        prompt_tokens = data.get("prompt_eval_count", 0)

        tps = output_tokens / generation_time if generation_time > 0 else 0

        return BenchmarkResult(
            model=model,
            test_name=test_name,
            total_time=elapsed,
            load_time=load_time,
            prompt_eval_time=prompt_eval_time,
            generation_time=generation_time,
            prompt_tokens=prompt_tokens,
            output_tokens=output_tokens,
            tokens_per_second=tps,
            response=data.get("message", {}).get("content", "")[:100]
        )
    except subprocess.TimeoutExpired:
        print(f"  ERROR: Timeout after 300s")
        return None
    except json.JSONDecodeError as e:
        print(f"  ERROR: Invalid JSON response: {e}")
        return None
    except Exception as e:
        print(f"  ERROR: {e}")
        return None


def print_result(r: BenchmarkResult):
    """Print benchmark result in a readable format."""
    print(f"\n  Model: {r.model}")
    print(f"  Test: {r.test_name}")
    print(f"  Total time: {r.total_time:.2f}s")
    print(f"  - Load time: {r.load_time:.2f}s")
    print(f"  - Prompt eval: {r.prompt_eval_time:.2f}s ({r.prompt_tokens} tokens)")
    print(f"  - Generation: {r.generation_time:.2f}s ({r.output_tokens} tokens)")
    print(f"  Speed: {r.tokens_per_second:.1f} tokens/sec")
    print(f"  Response: {r.response}...")


TESTS = [
    ("short", "Hello, how are you?"),
    ("medium", "Explain what Python is in 2-3 sentences."),
    ("longer", "Write a short Python function that calculates factorial. Include a docstring."),
]


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:11434"
    models = sys.argv[2].split(",") if len(sys.argv) > 2 else ["qwen2.5:72b"]

    print(f"Benchmarking Ollama at {host}")
    print(f"Models to test: {models}")
    print("=" * 60)

    results = []

    for model in models:
        print(f"\n>>> Testing model: {model}")

        # Warmup run (loads model into memory)
        print("  Warmup run...")
        warmup = run_benchmark(host, model, "Hi", "warmup")
        if warmup:
            print(f"  Warmup complete (load: {warmup.load_time:.1f}s)")
        else:
            print(f"  Warmup failed, skipping model")
            continue

        # Actual benchmarks (model should be loaded now)
        for test_name, prompt in TESTS:
            print(f"  Running test: {test_name}...")
            result = run_benchmark(host, model, prompt, test_name)
            if result:
                results.append(result)
                print_result(result)

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"{'Model':<25} {'Test':<10} {'Total':<8} {'Gen':<8} {'TPS':<8}")
    print("-" * 60)
    for r in results:
        print(f"{r.model:<25} {r.test_name:<10} {r.total_time:<8.2f} {r.generation_time:<8.2f} {r.tokens_per_second:<8.1f}")


if __name__ == "__main__":
    main()
