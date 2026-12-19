#!/usr/bin/env python3
"""Confirm the configured Gemini key works and list models it can call. Prints no secrets."""
from google import genai

from credentialing.config import get_settings


def main() -> None:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise SystemExit("GEMINI_API_KEY is not set in backend/config/.env")
    client = genai.Client(api_key=settings.gemini_api_key)
    names = [
        model.name.removeprefix("models/")
        for model in client.models.list()
        if "generateContent" in (model.supported_actions or [])
    ]
    print(f"Models available to this key: {len(names)}")
    print("\n".join(f"  {name}" for name in sorted(names) if "flash" in name or "pro" in name))
    print(f"\nTesting {settings.gemini_model} ...")
    try:
        reply = client.models.generate_content(model=settings.gemini_model, contents="Reply with the word OK.")
    except Exception as exc:
        raise SystemExit(
            f"Call failed: {exc}\nA 429 with limit 0 means this model has no free quota, so set GEMINI_MODEL "
            "to a Flash model listed above. A 402 means this project's prepaid credits are used up."
        )
    print(f"Success: {(reply.text or '').strip()}")


if __name__ == "__main__":
    main()
