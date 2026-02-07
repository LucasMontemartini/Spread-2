#!/usr/bin/env python3
"""
Autollenado básico basado en esquema JSON.

Uso:
  python scripts/autofill.py \
    --schema schema_PROYECTOS_ELECTROMECANICOS_DRAFT.json \
    --template "CUESTIONARIO PROYECTOS ELECTROMECÁNICOS (1).xlsx" \
    --input ejemplo_relevamiento.txt \
    --output salida_llenada.xlsx

Descripción:
  - Lee `--schema` (JSON) y un archivo de texto/ docx/ pdf con el relevamiento.
  - Intenta extraer valores para cada campo definido en el esquema usando heurísticas (búsqueda por etiqueta, regex para fechas, teléfonos, números).
  - Escribe únicamente en las celdas `data_cell` especificadas (no modifica títulos/labels).
  - Genera un JSON de trazabilidad `trace_<timestamp>.json` con el valor propuesto, confianza y razón.

Limitaciones:
  - Es un autocompletado heurístico (reglas), no usa LLM externos.
  - No inserta filas nuevas en tablas dinámicas; rellena hasta las filas existentes.
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import openpyxl

try:
    import docx
except Exception:
    docx = None

try:
    import pdfplumber
except Exception:
    pdfplumber = None


def read_text_file(path: Path) -> str:
    if path.suffix.lower() == ".txt":
        return path.read_text(encoding="utf-8", errors="ignore")
    if path.suffix.lower() in (".docx",) and docx:
        doc = docx.Document(str(path))
        return "\n".join(p.text for p in doc.paragraphs)
    if path.suffix.lower() in (".pdf",) and pdfplumber:
        text = []
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                text.append(page.extract_text() or "")
        return "\n".join(text)
    # fallback: try read binary as text
    return path.read_text(encoding="utf-8", errors="ignore")


def find_after_label(text: str, label: str) -> str | None:
    # Normalize label for searching
    if not label:
        return None
    lbl = re.escape(label.rstrip(":"))
    # look for 'Label: value' in same line
    m = re.search(rf"{lbl}\s*[:\-–]?\s*(.+)", text, flags=re.IGNORECASE)
    if m:
        val = m.group(1).strip()
        # stop at line break if present
        return val.split("\n")[0].strip()
    # look for label then newline then next non-empty line
    m2 = re.search(rf"{lbl}\s*[:\-–]?\s*\n\s*([^\n]+)", text, flags=re.IGNORECASE)
    if m2:
        return m2.group(1).strip()
    return None


def extract_date(text: str) -> str | None:
    # common dd/mm/yyyy or yyyy-mm-dd
    m = re.search(r"(\d{2}/\d{2}/\d{4})", text)
    if m:
        return m.group(1)
    m2 = re.search(r"(\d{4}-\d{2}-\d{2})", text)
    if m2:
        return m2.group(1)
    return None


def extract_phone(text: str) -> str | None:
    m = re.search(r"(\+?\d[\d\s\-()]{6,}\d)", text)
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()
    return None


def write_to_cell(ws, coord: str, value):
    # coord may be a single cell or a range 'A14:G17' or column range 'F:G'
    if ":" in coord:
        start = coord.split(":")[0]
    elif "-" in coord:
        # some users may use dash; take first
        start = coord.split("-")[0]
    else:
        start = coord
    try:
        cell = ws[start]
        cell.value = value
    except Exception:
        # If direct access fails, ignore write for this cell
        return


def process_fields(text: str, schema: dict) -> list:
    traces = []
    sections = schema.get("sections", [])
    for sec in sections:
        fields = sec.get("fields") or []
        # some sections may directly have a 'table' which contains columns
        if sec.get("table"):
            # table-level handling later
            continue
        for f in fields:
            fid = f.get("id")
            label = f.get("label") or f.get("title") or ""
            ftype = f.get("type", "text")
            data_cell = f.get("data_cell")
            value = None
            reason = ""
            confidence = "pending"

            # Try label-based extraction
            if label:
                found = find_after_label(text, label)
                if found:
                    value = found
                    reason = f"Matched label '{label}'"
                    confidence = "deduced"

            # Type-based second pass
            if not value:
                if ftype == "date":
                    d = extract_date(text)
                    if d:
                        value = d
                        reason = "Found date pattern"
                        confidence = "deduced"
                elif ftype == "phone":
                    p = extract_phone(text)
                    if p:
                        value = p
                        reason = "Found phone pattern"
                        confidence = "deduced"
                elif ftype == "checkbox":
                    # look for label and 'si'/'sí'/'x'
                    lbl = label.rstrip(":")
                    m = re.search(rf"{re.escape(lbl)}.*(si|sí|x|SI|X)", text, flags=re.IGNORECASE)
                    if m:
                        value = "X"
                        reason = "Checkbox marked in text"
                        confidence = "deduced"
                elif ftype in ("text", "textarea", "dropdown", "time"):
                    # try to capture any short phrase mentioning the label
                    found = find_after_label(text, label)
                    if found:
                        value = found
                        reason = f"Matched label '{label}'"
                        confidence = "deduced"

            if not value:
                reason = "No match found; dejar como pendiente"
                confidence = "pending"

            traces.append({
                "field_id": fid,
                "label": label,
                "data_cell": data_cell,
                "proposed_value": value,
                "confidence": confidence,
                "reason": reason,
            })

    return traces


def process_tables(text: str, schema: dict) -> list:
    traces = []
    sections = schema.get("sections", [])
    for sec in sections:
        table = sec.get("table")
        if not table:
            continue
        tid = table.get("id")
        header = table.get("description") or table.get("id")
        # crude: find lines after table header word
        # search for table id or header label
        # fallback: empty
        traces.append({
            "table_id": tid,
            "proposed_rows": [],
            "confidence": "pending",
            "reason": "Auto-fill tables requiere revisión; no se insertan filas automáticamente en esta versión",
        })
    return traces


def apply_to_workbook(template_path: Path, out_path: Path, traces: list, table_traces: list):
    wb = openpyxl.load_workbook(str(template_path))
    ws = wb.active

    for t in traces:
        cell = t.get("data_cell")
        val = t.get("proposed_value")
        conf = t.get("confidence")
        if not cell:
            continue
        if val is None:
            # leave blank
            continue
        # if range like 'A14:G17', write to start cell
        write_to_cell(ws, cell, val)

    # note: table_traces currently not applying row insertion

    wb.save(str(out_path))


def main():
    p = argparse.ArgumentParser(description="Autollenado heurístico usando schema JSON")
    p.add_argument("--schema", required=True)
    p.add_argument("--template", required=True)
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()

    schema_path = Path(args.schema)
    template_path = Path(args.template)
    input_path = Path(args.input)
    out_path = Path(args.output)

    if not schema_path.exists():
        print("Schema not found:", schema_path)
        sys.exit(1)
    if not template_path.exists():
        print("Template not found:", template_path)
        sys.exit(1)
    if not input_path.exists():
        print("Input file not found:", input_path)
        sys.exit(1)

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    text = read_text_file(input_path)

    traces = process_fields(text, schema)
    table_traces = process_tables(text, schema)

    timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    trace_file = out_path.with_name(f"trace_{timestamp}.json")
    out = {"schema_file": str(schema_path), "template": str(template_path), "input": str(input_path), "generated_at": timestamp, "fields": traces, "tables": table_traces}
    trace_file.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    apply_to_workbook(template_path, out_path, traces, table_traces)

    print(f"Autollenado: archivo resultante -> {out_path}")
    print(f"Trazabilidad -> {trace_file}")


if __name__ == "__main__":
    main()
