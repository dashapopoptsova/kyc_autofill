from __future__ import annotations
from pathlib import Path
from typing import Dict, List, Any, Optional
from .models import AnalyzerJSON, DetectedField, Target, RenderHint
from docx import Document


def _extract_tables_docx(docx_path: Path) -> List[DetectedField]:
    doc = Document(str(docx_path))
    detected: List[DetectedField] = []
    table_idx = -1
    for t, table in enumerate(doc.tables):
        table_idx = t
        for r, row in enumerate(table.rows):
            # simple heuristic: first non-empty cell as label; nearest right cell as target
            label_idx: Optional[int] = None
            for c, cell in enumerate(row.cells):
                txt = cell.text.strip()
                if txt:
                    label_idx = c
                    break
            if label_idx is None:
                continue
            # find first cell to the right
            target_col = None
            for c2 in range(label_idx + 1, len(row.cells)):
                target_col = c2
                break
            if target_col is None:
                continue

            raw_label = row.cells[label_idx].text.strip()
            target = Target(docx={"table": table_idx, "row": r, "col": target_col})
            detected.append(DetectedField(
                raw_label=raw_label,
                context=None,
                field_type="text",  # базовый тип; уточним позже
                target=target,
                render=RenderHint(mode="docx_cell"),
                confidence=0.8
            ))
    return detected


def analyze(template_path: str) -> AnalyzerJSON:
    p = Path(template_path)
    if not p.exists():
        raise FileNotFoundError(p)
    suffix = p.suffix.lower()

    if suffix in {".docx"}:
        fields = _extract_tables_docx(p)
        meta: Dict[str, Any] = {"doc_type": "docx", "tables": len(Document(str(p)).tables), "fingerprint": str(hash(p.read_bytes()))}
    elif suffix in {".pdf"}:
        # TODO: implement PDF (AcroForm/Overlay/OCR)
        fields = []
        meta = {"doc_type": "pdf", "pages": 0, "fingerprint": str(hash(p.read_bytes()))}
    else:
        fields = []
        meta = {"doc_type": "unknown", "fingerprint": str(hash(p.read_bytes()))}

    return AnalyzerJSON(meta=meta, detected_fields=fields)
