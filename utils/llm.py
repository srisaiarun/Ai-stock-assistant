import json
import os
from typing import Any, Dict

from dotenv import load_dotenv
from groq import Groq

# Load environment variables
load_dotenv()

# Initialize Groq client
client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

# Recommended Groq model
DEFAULT_MODEL = "llama-3.3-70b-versatile"
# If unavailable in your account, use:
# DEFAULT_MODEL = "llama-3.1-8b-instant"


def build_llm_prompt(analytics: Dict[str, Any], question: str) -> str:
    analytics_json = json.dumps(
        analytics,
        indent=2,
        default=str
    )

    return f"""
You are a professional Data Analyst.

Rules:
- Only explain the structured analytics provided.
- Never invent values.
- Never estimate numbers.
- Never perform calculations.
- All calculations are already performed in Python.
- If information is unavailable, respond exactly:
  "The uploaded dataset does not contain enough information."
- Keep responses concise.
- Use bullet points whenever appropriate.
- Use professional business language.

Structured Analytics:
{analytics_json}

User Question:
{question}
"""


def ask_llm(analytics: Dict[str, Any], question: str) -> str:
    prompt = build_llm_prompt(
        analytics,
        question,
    )

    response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an expert business analyst. "
                    "Never invent numbers. "
                    "Only explain the analytics provided."
                ),
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        temperature=0.2,
        max_completion_tokens=512,
    )

    return response.choices[0].message.content.strip()


def get_direct_answer(analytics: Dict[str, Any], question: str):
    """
    Return None to allow the LLM to answer.
    This function can later be extended to answer
    averages, sums, counts, filters, etc. directly
    from Python without calling the LLM.
    """
    return None