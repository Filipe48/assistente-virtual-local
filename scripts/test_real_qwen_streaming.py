from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

# Add src to sys.path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from assistant_core.service import AssistantApplication
from assistant_core.settings import load_settings


async def run_real_test(query: str, service: AssistantApplication) -> dict:
    print(f"\n=======================================================")
    print(f"TESTE REAL: '{query}'")
    print(f"=======================================================")

    tokens_received: list[str] = []
    first_token_time: float | None = None
    start_time = time.perf_counter()

    async for item in service.chat_stream(None, query):
        item_type = item.get("type")
        if item_type == "step":
            data = item.get("data", {})
            print(f"[STEP] {data.get('label')} - {data.get('detail', '')}")
        elif item_type == "token":
            now = time.perf_counter()
            if first_token_time is None:
                first_token_time = now
                print(f"[STREAMING INICIADO - TTFT: {((first_token_time - start_time)*1000):.1f} ms]")
                print(">> ", end="", flush=True)
            text = item.get("data", {}).get("text", "")
            tokens_received.append(text)
            print(text, end="", flush=True)
        elif item_type == "result":
            print("\n[RESULT RECEBIDO - FINAL]")
            final_data = item.get("data", {})
        elif item_type == "error":
            print(f"\n[ERRO]: {item.get('data')}")

    end_time = time.perf_counter()
    total_time = end_time - start_time
    ttft = (first_token_time - start_time) if first_token_time else total_time
    chunks_count = len(tokens_received)
    tokens_per_sec = chunks_count / max(total_time - (ttft if first_token_time else 0), 0.001)

    print(f"\n--- Métricas ---")
    print(f"TTFT (Time To First Token): {ttft*1000:.1f} ms ({ttft:.2f}s)")
    print(f"Tempo Total: {total_time:.2f}s")
    print(f"Chunks/Tokens gerados: {chunks_count}")
    print(f"Tokens/s (geração): {tokens_per_sec:.2f}")

    return {
        "query": query,
        "ttft_ms": ttft * 1000,
        "total_time_s": total_time,
        "chunks_count": chunks_count,
        "tokens_per_second": tokens_per_sec,
        "full_text": "".join(tokens_received),
    }


async def main():
    settings = load_settings()
    print(f"Carregando modelo: {settings.model_path}")
    service = AssistantApplication(settings)

    queries = [
        "Olá, tudo bem?",
        "Explique o que é uma variável em programação.",
        "Explique de forma simples o que é uma árvore em grafos.",
        "O que é HTTP e para que ele serve?",
        "Explique detalhadamente a diferença entre RAM e armazenamento.",
    ]

    results = []
    for q in queries:
        res = await run_real_test(q, service)
        results.append(res)

    print("\n\n=======================================================")
    print("RESUMO DAS MEDIÇÕES REAIS COM O QWEN")
    print("=======================================================")
    for r in results:
        print(f"Pergunta: {r['query']}")
        print(f"  TTFT: {r['ttft_ms']:.1f} ms | Total: {r['total_time_s']:.2f}s | Chunks: {r['chunks_count']} | Tokens/s: {r['tokens_per_second']:.2f}")


if __name__ == "__main__":
    asyncio.run(main())
