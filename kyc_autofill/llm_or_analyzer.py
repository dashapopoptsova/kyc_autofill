from __future__ import annotations
from pathlib import Path
from typing import Any, Dict, List
import json, re, httpx
from docx import Document
from .llm_or_client import get_or_client

SYSTEM_PROMPT = (
    "Ты — эксперт по разметке пустых анкет. По таблицам DOCX найди подписи полей "
    "и сопоставь с ключами канона. Ответ — только один JSON: {\"bindings\": {...}, \"unmapped\": [...] }."
)

USER_PROMPT_TEMPLATE = """Входные данные:
1) CANON (только названия полей, без значений):
{canon_json}

2) ШАБЛОН (упрощённый layout DOCX):
{layout_json}

Требования:
- Ищи подписи полей (лейблы) в таблицах; поле обычно в ячейке справа от подписи.
- Сопоставь с ключами канона по смыслу (RU/EN, аббревиатуры: ИНН, ОГРН, ОКПО, ОКВЭД, e-mail, телефон и т.п.).
- Для цели указывай координаты ячейки DOCX: {{"docx": {{"table": <idx>, "row": <idx>, "col": <idx>}}}}
- Если поле повторяется, выбери основное (обычно первое встречающееся).
- Сомнительные — в "unmapped" с исходным лейблом.
- НЕ ПОДСТАВЛЯЙ значения компании — только привязки.
- Верни строго валидный JSON по схеме: bindings/unmapped.

- Каждый ключ в "bindings" — ПЛОСКИЙ канон-ключ и начинается с "company." (например, "company.legal_name", "company.inn").
- "col" всегда указывает на ячейку справа, куда вводится значение, а не на левую подпись.
- Не используй одну и ту же целевую ячейку для разных ключей (исключи коллизии).
- Если видишь адресные подполя, используй: 
  company.addresses.legal.postal_code / country / region / city / address_line
"""

def _docx_to_layout(p: Path,
                    max_tables: int = 12,
                    max_rows_per_table: int = 80,
                    max_cols_per_row: int = 6,
                    max_cell_len: int = 120) -> Dict[str, Any]:
    """Компактное представление DOCX: режем по таблицам/строкам/колонкам, обрезаем длинный текст."""
    doc = Document(str(p))
    tables: List[Dict[str, Any]] = []
    for ti, tb in enumerate(doc.tables[:max_tables]):
        rows = []
        for ri, row in enumerate(tb.rows[:max_rows_per_table]):
            cols = []
            for ci, cell in enumerate(row.cells[:max_cols_per_row]):
                txt = (cell.text or "").strip()
                txt = re.sub(r"\s+", " ", txt)[:max_cell_len]
                cols.append({"c": ci, "text": txt})
            rows.append({"r": ri, "cols": cols})
        tables.append({"t": ti, "rows": rows})
    return {"doc_type": "docx", "tables": tables}

def analyze_template_with_openrouter(template_path: str | Path,
                                     canon_path: str | Path,
                                     model: str = "openai/gpt-4o-mini") -> Dict[str, Any]:
    p = Path(template_path); c = Path(canon_path)

    print(f"[llm] building DOCX layout from {p} ...")
    layout = _docx_to_layout(p)
    canon = json.loads(c.read_text(encoding="utf-8"))
    layout_json = json.dumps(layout, ensure_ascii=False, indent=2)
    canon_json = json.dumps(canon, ensure_ascii=False, indent=2)

    client = get_or_client()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": USER_PROMPT_TEMPLATE.format(
            canon_json=canon_json, layout_json=layout_json
        )}
    ]
    print(f"[llm] calling model={model} ...", flush=True)

    raw = client.chat.completions.with_raw_response.create(
        model=model,
        messages=messages,
        temperature=0,
        response_format={"type": "json_object"},
    )

    status = getattr(raw, "status_code", None)
    print(f"[llm] http status = {status}", flush=True)

    # Успех = любой 2xx
    if status is not None and 200 <= status < 300:
        resp_obj = raw.parse()  # типизированный объект SDK
        text = resp_obj.choices[0].message.content
    else:
        # Показать тело ответа для диагностики (HTML/текст от прокси/ошибки)
        body = getattr(raw, "text", None)
        if body is None:
            # некоторые версии SDK хранят ответ внутри http_response
            http_resp = getattr(raw, "http_response", None)
            body = getattr(http_resp, "text", None)
        print(f"[llm] error body (head):\n{(body or '')[:500]}\n---", flush=True)
        raise RuntimeError(f"LLM HTTP {status}")

    # Безопасный разбор JSON
    try:
        data = json.loads(text)
    except Exception:
        s = text.strip()
        s = re.sub(r"^[^{\[]+", "", s, flags=re.S)
        s = re.sub(r"[^}\]]+$", "", s, flags=re.S)
        data = json.loads(s)

    if not isinstance(data, dict) or "bindings" not in data or "unmapped" not in data:
        raise ValueError("LLM вернул невалидный JSON.")
    print(f"[llm] bindings={len(data.get('bindings', {}))} unmapped={len(data.get('unmapped', []))}", flush=True)
    return data

