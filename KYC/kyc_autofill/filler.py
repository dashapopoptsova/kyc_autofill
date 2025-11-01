from __future__ import annotations
from pathlib import Path
from typing import Any, Dict, Mapping, Tuple, Set
from docx import Document
from .utils import get_nested, set_docx_cell_text

def _flatten_targets(node: Any, prefix: str = "", acc: Dict[str, Dict[str, Any]] | None = None):
    if acc is None:
        acc = {}
    if isinstance(node, Mapping):
        if "docx" in node or "pdf" in node:
            acc[prefix.lstrip(".")] = dict(node)
            return acc
        for k, v in node.items():
            if k in ("render", "score", "evidence", "target"):
                continue
            _flatten_targets(v, f"{prefix}.{k}" if prefix else k, acc)
    return acc

def _bindings_to_flat_map(bindings_obj: Any) -> Dict[str, Dict[str, Any]]:
    if hasattr(bindings_obj, "bindings"):
        b = getattr(bindings_obj, "bindings")
        if hasattr(b, "model_dump"):
            b = b.model_dump(by_alias=True)
    else:
        b = bindings_obj
    if not isinstance(b, Mapping):
        return {}
    inner = b.get("bindings", b)
    if not isinstance(inner, Mapping):
        return {}
    return _flatten_targets(inner)

def _looks_like_placeholder(s: str) -> bool:
    s = (s or "").strip()
    if not s:
        return True
    # подчёркивания/точки/дефисы как линии
    tokens = set(s.replace(" ", ""))
    return ("____" in s) or tokens <= set("_-.·•·.")

def _guess_value_cell(table, r: int, c: int, canon_key: str) -> int:
    """Если целевая ячейка похожа на подпись или col==0, ищем подходящую справа."""
    try:
        row = table.rows[r]
    except Exception:
        return c
    n = len(row.cells)
    # если явно левая колонка — пробуем первую пригодную справа
    start = max(c + 1, 1) if c == 0 else c
    # 1) если в текущей ячейке уже есть "текст-лейбл" — лучше уйти вправо
    cur_txt = row.cells[c].text if c < n else ""
    prefer_shift = (c == 0) or (cur_txt and not _looks_like_placeholder(cur_txt))
    if prefer_shift:
        for c2 in range(start, n):
            txt = row.cells[c2].text
            if _looks_like_placeholder(txt):
                return c2
        # fallback: если ничего не нашли — хотя бы соседняя правая, если есть
        if c == 0 and n > 1:
            return 1
    return c

def fill(template_path: str, bindings: Any, company_values: Dict[str, Any], out_dir: str) -> str:
    p = Path(template_path)
    out_dir_p = Path(out_dir); out_dir_p.mkdir(parents=True, exist_ok=True)

    if p.suffix.lower() != ".docx":
        out_file = out_dir_p / f"{p.stem}_filled{p.suffix}"
        out_file.write_bytes(p.read_bytes())
        return str(out_file)

    flat = _bindings_to_flat_map(bindings)
    doc = Document(str(p))
    used_cells: Set[Tuple[int, int, int]] = set()

    for canon_key, target in flat.items():
        value = get_nested(company_values, canon_key)
        if (value in (None, "")) and not canon_key.startswith("company."):
            value = get_nested(company_values, f"company.{canon_key}")
        if value in (None, ""):
            continue
        docx_t = target.get("docx")
        if not isinstance(docx_t, Mapping):
            continue

        t, r, c = docx_t.get("table"), docx_t.get("row"), docx_t.get("col")
        if not all(isinstance(x, int) for x in (t, r, c)):
            continue

        # границы таблицы
        try:
            table = doc.tables[t]
            _ = table.rows[r].cells[c]
        except Exception:
            continue

        # автосмещение вправо для подписей/col=0
        c_adj = _guess_value_cell(table, r, c, canon_key)

        key_cell = (t, r, c_adj)
        if key_cell in used_cells:
            continue

        try:
            set_docx_cell_text(table, r, c_adj, str(value))
            used_cells.add(key_cell)
            # отладка: включи при необходимости
            # print(f"[fill] {canon_key} -> t={t}, r={r}, c={c} -> c_adj={c_adj}, val={value}")
        except Exception:
            continue

    out_file = out_dir_p / f"{p.stem}_filled.docx"
    doc.save(str(out_file))
    return str(out_file)
