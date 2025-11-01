# -*- coding: utf-8 -*-
from __future__ import annotations
import os
import httpx
from openai import OpenAI

def get_or_client() -> OpenAI:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY не задан.")

    base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

    # honour corporate proxy + CA from environment
    ca_bundle = os.getenv("SSL_CERT_FILE") or os.getenv("REQUESTS_CA_BUNDLE") or True

    # trust_env=True — httpx сам возьмёт HTTPS_PROXY/HTTP_PROXY/NO_PROXY
    # timeout увеличен (LLM может отвечать дольше за крупные документы)
    insecure = os.getenv("OPENROUTER_INSECURE") == "1"
    http_client = httpx.Client(
        verify=False if insecure else ca_bundle,
        timeout=httpx.Timeout(120.0),
        trust_env=True,
    )

    return OpenAI(
        api_key=api_key,
        base_url=base_url,
        default_headers={"HTTP-Referer": "http://localhost", "X-Title": "kyc-autofill"},
        http_client=http_client,
    )
