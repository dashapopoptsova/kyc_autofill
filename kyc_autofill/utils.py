# -*- coding: utf-8 -*-
"""
Модуль: kyc_autofill/utils.py
Назначение: утилиты проекта — JSON I/O, разворачивание ключей канона,
нормализация лейблов для маппера, доступ к вложенным значениям,
помощники для записи в DOCX-ячейки.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

__all__ = [
    "load_json",
    "save_json",
    "flatten_canon_keys",
    "normalize_label",
    "canon_key_to_label",
    "get_nested",
    "set_docx_cell_text",
]


# ------------------------- JSON I/O ------------------------- #

def load_json(path: str | Path) -> Dict[str, Any]:
    """Читает JSON с диска (UTF-8)."""
    p = Path(path)
    with p.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(obj: Any, path: str | Path) -> None:
    """Пишет JSON на диск (UTF-8, с отступами). Создаёт каталоги при необходимости."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


# --------------------- Канон: разворачивание --------------------- #

def flatten_canon_keys(canon: Dict[str, Any], prefix: str = "") -> List[str]:
    """
    Рекурсивно разворачивает вложенный канон-словарь в плоский список "точечных" ключей.
    Пример:
        {"company": {"inn": "", "addresses": {"legal": {"city": ""}}}}
    ->  ["company.inn", "company.addresses.legal.city"]
    """
    out: List[str] = []
    for k, v in canon.items():
        full = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            # Идём вглубь до листа (не dict). Пустые dict'ы тоже подразумеваем как узлы.
            out.extend(flatten_canon_keys(v, full))
        else:
            out.append(full)
    return out


# --------------------- Нормализация лейблов --------------------- #

# Базовые соответствия для частых русских терминов → англ. токены (для устойчивого сравнения).
# Канон НЕ содержит синонимов — это только внутренняя нормализация mapper'а.
_CYR_ALIASES = {
    "инн": "inn",
    "кпп": "kpp",
    "огрн": "ogrn",
    "бик": "bic",
    "swift": "swift",
    "свифт": "swift",
    "телефон": "phone",
    "e-mail": "email",
    "электронная почта": "email",
    "почтовый индекс": "postal code",
    "индекс": "postal code",
    "юридический адрес": "legal address",
    "фактический адрес": "actual address",
    "почтовый адрес": "postal address",
    "фио": "full name",
    "фамилия": "full name",
    "имя": "full name",
    "отчество": "full name",
    "наименование": "name",
    "полное наименование": "legal name",
    "сокращенное наименование": "short name",
}

def normalize_label(s: str) -> str:
    """
    Нормализует подписи полей для сравнения с ключами канона:
    - trim + lower + NFKC
    - схлопывает пробелы
    - приводит частые русские слова к устойчивым англ. токенам (см. _CYR_ALIASES)
    - убирает пунктуацию
    """
    s = s.strip().lower()
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"\s+", " ", s)

    # Лёгкая унификация терминов
    for cyr, eng in _CYR_ALIASES.items():
        s = s.replace(cyr, eng)

    s = re.sub(r"[^\w\s]", " ", s)   # убрать пунктуацию
    s = re.sub(r"\s+", " ", s).strip()
    return s


def canon_key_to_label(key: str) -> str:
    """Берёт «хвост» канон-ключа и превращает в читабельную подпись: company.legal_name → 'legal name'."""
    return key.split(".")[-1].replace("_", " ").lower()


# -------------------- Доступ к вложенным данным -------------------- #

def get_nested(d: Dict[str, Any], dotted_key: str, default: Optional[Any] = None) -> Any:
    """
    Безопасно вытаскивает вложенное значение по "точечному" ключу.
    get_nested(data, "company.addresses.legal.city")
    """
    cur: Any = d
    for part in dotted_key.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return default
    return cur


# ----------------------- DOCX helpers ----------------------- #

def set_docx_cell_text(tbl, row: int, col: int, text: Any) -> None:
    """
    Заменяет содержимое ячейки таблицы на заданный текст.
    Предполагается, что tbl = python-docx Table.
    """
    try:
        cell = tbl.rows[row].cells[col]
    except Exception:
        # таблица/индекс вне диапазона — молча пропускаем (без падения пайплайна)
        return
    # Простая замена: одно значение — один параграф.
    cell.text = "" if text is None else str(text)
