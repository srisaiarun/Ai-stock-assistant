import json
import os
from typing import Any, Dict

from ollama import Client

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:1b")


def build_llm_prompt(analytics: Dict[str, Any], question: str) -> str:
    analytics_json = json.dumps(analytics, indent=2, default=str)

    return (
        "You are a professional Data Analyst.\n\n"
        "Rules:\n"
        "- Only explain the structured analytics provided.\n"
        "- Never invent values.\n"
        "- Never estimate numbers.\n"
        "- Never perform calculations.\n"
        "- If information is unavailable, say: "
        "'The uploaded dataset does not contain enough information.'\n\n"
        "Structured Analytics:\n"
        f"{analytics_json}\n\n"
        f"User Question:\n{question}"
    )


def ask_llm(analytics: Dict[str, Any], question: str) -> str:
    client = Client(host=OLLAMA_HOST)

    prompt = build_llm_prompt(analytics, question)

    response = client.chat(
        model=DEFAULT_MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt,
            }
        ],
        options={
            "temperature": 0.2,
            "num_predict": 512,
        },
    )

    if hasattr(response, "message"):
        return response.message.content.strip()

    if isinstance(response, dict):
        return response["message"]["content"].strip()

    return str(response).strip()


def get_direct_answer(analytics: Dict[str, Any], question: str):
    """
    Return None to let the LLM answer.
    You can later extend this function to answer
    averages, sums, counts, etc. directly using Python.
    """
    return None