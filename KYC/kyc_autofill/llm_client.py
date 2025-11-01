# -*- coding: utf-8 -*-
"""
kyc_autofill/llm_client.py
Простой клиент OpenAI Responses API.
Нужна переменная окружения OPENAI_API_KEY.
"""

from __future__ import annotations
import os
from openai import OpenAI

def get_client() -> OpenAI:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY не задан. Установите его в окружении.")
    return OpenAI(api_key=api_key)
