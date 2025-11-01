from __future__ import annotations
import os
import httpx
from openai import OpenAI

def get_or_client() -> OpenAI:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY не задан.")

    base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

    http_client: httpx.Client
    if os.getenv("OPENROUTER_INSECURE") == "1":
        # ⚠️ dev only: отключаем проверку сертификата
        http_client = httpx.Client(verify=False, timeout=60.0)
    else:
        # если передан кастомный CA-бандл — используем его
        ca_bundle = os.getenv("SSL_CERT_FILE") or os.getenv("REQUESTS_CA_BUNDLE")
        http_client = httpx.Client(verify=ca_bundle or True, timeout=60.0)

    return OpenAI(
        api_key=api_key,
        base_url=base_url,
        default_headers={"HTTP-Referer": "http://localhost", "X-Title": "kyc-autofill"},
        http_client=http_client,
    )
