from django.conf import settings
from groq import Groq


def groq_chat(messages: list[dict], max_tokens: int = 1024) -> str:
    api_key = settings.GROQ_API_KEY
    if not api_key:
        raise RuntimeError("GROQ_API_KEY not set in .env")
    client = Groq(api_key=api_key)
    res = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=messages,
        max_tokens=max_tokens,
    )
    return res.choices[0].message.content
