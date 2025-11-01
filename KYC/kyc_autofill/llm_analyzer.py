# -*- coding: utf-8 -*-
"""
kyc_autofill/llm_analyzer.py
LLM-анализ пустой анкеты: docx/pdf + canon.json -> bindings.json по строгой JSON-схеме.
"""

from __future__ import annotations
import json
from pathlib import Path
from typing import Any, Dict
from .llm_client import get_client

SYSTEM_PROMPT = """\
Ты — эксперт по анализу шаблонов анкет (пустых бланков). Твоя задача:
1) Прочитать шаблон анкеты (DOCX/PDF), найти места для заполнения (поля).
2) Сопоставить найденные поля с каноническими ключами (canon.json).
3) Выдать строго JSON с привязками (bindings): {канон-ключ -> координаты/ячейка}, без значений.
Требования:
- Не придумывай полей, которых нет в шаблоне.
- Если есть сомнение — поле попадает в `unmapped`.
- Никакого текста вне JSON. Только один JSON по заданной схеме.
"""

USER_INSTRUCTIONS = """\
Вход:
- File[0]: шаблон анкеты (пустой) — DOCX или PDF.
- File[1]: canon.json — только названия полей (без значений).
Задача:
- Проанализируй макет. Для таблиц: обычно подпись слева, поле справа. Для PDF без форм: текстовые подписи + линии/боксы; чекбоксы/радио — маленькие квадраты/кружки с подписями.
- Сопоставь найденные подписи с ключами канона по смыслу (учитывай RU/EN, сокращения типа ИНН/OGRN/OKPO/OKVED, “электронная почта” ~ email).
- Верни JSON строго по схеме: bindings + unmapped.

ВАЖНО:
- Значения компании НЕ подставляем и не генерируем.
- Для DOCX указывай target как { "docx": {"table": <idx>, "row": <idx>, "col": <idx>} }.
- Для PDF с формами — { "pdf": {"page": <n>, "bbox": [x1,y1,x2,y2]} } или пометка acroform.
- Для плоского PDF — overlay по bbox. 
"""

# JSON Schema для строгого Structured Output (минимально нужный)
BINDINGS_JSON_SCHEMA: Dict[str, Any] = {
    "name": "BindingsJSON",
    "schema": {
        "type": "object",
        "properties": {
            "bindings": {
                "type": "object",
                "additionalProperties": {
                    "type": "object",
                    "properties": {
                        "target": {
                            "type": "object",
                            "properties": {
                                "docx": {
                                    "type": "object",
                                    "properties": {
                                        "table": {"type": "integer"},
                                        "row": {"type": "integer"},
                                        "col": {"type": "integer"}
                                    },
                                    "required": ["table", "row", "col"],
                                    "additionalProperties": False
                                },
                                "pdf": {
                                    "type": "object",
                                    "properties": {
                                        "page": {"type": "integer"},
                                        "bbox": {
                                            "type": "array",
                                            "items": {"type": "number"},
                                            "minItems": 4,
                                            "maxItems": 4
                                        },
                                        "acroform": {"type": "boolean"}
                                    },
                                    "required": [],
                                    "additionalProperties": True
                                }
                            },
                            "additionalProperties": False
                        },
                        "render": {
                            "type": "object",
                            "properties": {
                                "mode": {
                                    "type": "string",
                                    "enum": ["docx_cell", "acroform", "overlay_baseline"]
                                }
                            },
                            "required": ["mode"],
                            "additionalProperties": True
                        },
                        "score": {"type": "number"},
                        "evidence": {
                            "type": "array",
                            "items": {"type": "string"}
                        }
                    },
                    "required": ["target"],
                    "additionalProperties": False
                }
            },
            "unmapped": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "raw_label": {"type": "string"},
                        "context": {"type": "string"}
                    },
                    "required": ["raw_label"],
                    "additionalProperties": False
                }
            }
        },
        "required": ["bindings", "unmapped"],
        "additionalProperties": False
    },
    "strict": True
}

def analyze_with_llm(template_path: str | Path, canon_path: str | Path, model: str = "gpt-5") -> Dict[str, Any]:
    """
    Отправляет в OpenAI: пустой шаблон анкеты + canon.json.
    Возвращает dict (bindings.json) строго по JSON-схеме.
    """
    client = get_client()

    # 1) Загрузка файлов на Files API (purpose=responses)
    f_template = client.files.create(
        file=open(str(template_path), "rb"),
        purpose="responses"
    )
    f_canon = client.files.create(
        file=open(str(canon_path), "rb"),
        purpose="responses"
    )

    # 2) Вызов Responses API с Structured Outputs
    resp = client.responses.create(
        model=model,  # gpt-5 / gpt-5-mini / gpt-5-nano
        input=[
            {"role": "system", "content": [{"type": "text", "text": SYSTEM_PROMPT}]},
            {"role": "user", "content": [
                {"type": "input_text", "text": USER_INSTRUCTIONS},
                {"type": "input_file", "file_id": f_template.id, "name": Path(template_path).name},
                {"type": "input_file", "file_id": f_canon.id, "name": Path(canon_path).name}
            ]}
        ],
        response_format={"type": "json_schema", "json_schema": BINDINGS_JSON_SCHEMA}
    )

    # 3) Читаем JSON-ответ
    text = resp.output_text  # удобное свойство SDK; даёт строку JSON
    return json.loads(text)
