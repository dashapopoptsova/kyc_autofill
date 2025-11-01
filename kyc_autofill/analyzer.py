from __future__ import annotations
from pathlib import Path
from typing import Dict, List, Any, Optional
from .models import AnalyzerJSON, DetectedField, Target, RenderHint
from docx import Document
import re

def _is_number_or_bullet(s: str) -> bool:
    s = (s or "").strip()
    if not s:
        return False
    if s.isdigit():
        return True
    if s.rstrip(".").isdigit():
        return True
    return s in {"•", "-", "—", "–"}

def _looks_like_placeholder(s: str) -> bool:
    s = (s or "").strip()
    if not s:
        return True
    tokens = set(s.replace(" ", ""))
    return ("____" in s) or tokens <= set("_-.·•·.")

def _pick_label_idx(row) -> Optional[int]:
    """
    Возвращает индекс ячейки с 'подписью' поля:
    - пропускает пустые;
    - если первая непустая выглядит как номер/маркер — пробуем соседнюю справа;
    """
    n = len(row.cells)
    # найти первую непустую
    first = None
    for c, cell in enumerate(row.cells):
        if cell.text.strip():
            first = c
            break
    if first is None:
        return None

    txt = row.cells[first].text.strip()
    if _is_number_or_bullet(txt) and first + 1 < n:
        # соседняя справа часто и есть подпись
        right_txt = row.cells[first + 1].text.strip()
        if right_txt:
            return first + 1
    return first

def _extract_tables_docx(docx_path: Path) -> List[DetectedField]:
    doc = Document(str(docx_path))
    detected: List[DetectedField] = []
    for t, table in enumerate(doc.tables):
        for r, row in enumerate(table.rows):
            label_idx = _pick_label_idx(row)
            if label_idx is None:
                continue

            # первая пригодная ячейка справа как стартовая «цель»
            target_col = None
            for c2 in range(label_idx + 1, len(row.cells)):
                target_col = c2
                break
            if target_col is None:
                continue

            raw_label = row.cells[label_idx].text.strip()
            target = Target(docx={"table": t, "row": r, "col": target_col})
            detected.append(DetectedField(
                raw_label=raw_label,
                context=None,
                field_type="text",
                target=target,
                render=RenderHint(mode="docx_cell"),
                confidence=0.85
            ))
    return detected

def analyze(template_path: str) -> AnalyzerJSON:
    p = Path(template_path)
    if not p.exists():
        raise FileNotFoundError(p)
    suffix = p.suffix.lower()

    if suffix in {".docx"}:
        fields = _extract_tables_docx(p)
        meta: Dict[str, Any] = {
            "doc_type": "docx",
            "tables": len(Document(str(p)).tables),
            "fingerprint": str(hash(p.read_bytes()))
        }
    elif suffix in {".pdf"}:
        # TODO: implement PDF (AcroForm/Overlay/OCR)
        fields = []
        meta = {"doc_type": "pdf", "pages": 0, "fingerprint": str(hash(p.read_bytes()))}
    else:
        fields = []
        meta = {"doc_type": "unknown", "fingerprint": str(hash(p.read_bytes()))}

    return AnalyzerJSON(meta=meta, detected_fields=fields)
