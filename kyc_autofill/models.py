from __future__ import annotations
from typing import Dict, List, Optional, Literal, Union
from pydantic import BaseModel, Field


FieldType = Literal["text", "multiline", "checkbox", "radio", "date", "email", "phone"]

class TargetDocx(BaseModel):
    table: int   # 0-based index
    row: int     # 0-based index
    col: int     # 0-based index

class TargetPdf(BaseModel):
    page: int
    bbox: List[float]  # [x1,y1,x2,y2]  (PDF user-space coords)

class Target(BaseModel):
    docx: Optional[TargetDocx] = None
    pdf: Optional[TargetPdf] = None

class RenderHint(BaseModel):
    mode: Literal["docx_cell", "acroform", "overlay_baseline"] = "docx_cell"
    font_pt: Optional[int] = None
    align: Optional[Literal["baseline", "left", "right", "center"]] = None
    wrap: Optional[bool] = None

class DetectedField(BaseModel):
    raw_label: str
    context: Optional[str] = None
    field_type: FieldType = "text"
    target: Target
    render: Optional[RenderHint] = None
    confidence: float = 0.8

class AnalyzerJSON(BaseModel):
    meta: Dict[str, Union[str, int]]
    detected_fields: List[DetectedField]

class Binding(BaseModel):
    from_: Dict[str, Optional[str]] = Field(alias="from")
    target: Target
    render: Optional[RenderHint] = None
    score: float
    evidence: List[str] = []

    class Config:
        populate_by_name = True

class BindingsJSON(BaseModel):
    bindings: Dict[str, Binding] = {}
    unmapped: List[Dict[str, Optional[str]]] = []
