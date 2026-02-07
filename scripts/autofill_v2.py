#!/usr/bin/env python3
"""
Autollenado mejorado con extracción semántica usando LLM.

Uso básico (heurístico):
  python scripts/autofill.py \
    --schema schema_PROYECTOS_ELECTROMECANICOS_DRAFT.json \
    --template "CUESTIONARIO PROYECTOS ELECTROMECÁNICOS (1).xlsx" \
    --input ejemplo_relevamiento.txt \
    --output salida_llenada.xlsx

Con LLM (Ollama local):
  python scripts/autofill.py \
    --schema schema_PROYECTOS_ELECTROMECANICOS_DRAFT.json \
    --template "CUESTIONARIO PROYECTOS ELECTROMECÁNICOS (1).xlsx" \
    --input ejemplo_relevamiento.pdf \
    --output salida_llenada.xlsx \
    --llm-backend ollama \
    --llm-model mistral

Con LLM (OpenAI):
  python scripts/autofill.py ... --llm-backend openai --llm-model gpt-3.5-turbo

Descripción:
  - Lee esquema JSON y archivo de relevamiento (txt/docx/pdf).
  - Sin --llm: usa heurísticas (búsqueda por etiqueta, regex).
  - Con --llm: usa agente LLM para extracción semántica.
  - Escribe únicamente en celdas data_cell (no modifica títulos).
  - Genera trace JSON con confianza y razón.
"""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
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


# Add parent directory to path for agent imports
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from agents.electromecanicos_agent import ElectromechanicosAgent
    from llm_client import create_llm_client
    LLM_AVAILABLE = True
except Exception as e:
    LLM_AVAILABLE = False
    LLM_ERROR = str(e)


def read_text_file(path: Path) -> str:
    """Read text from txt, docx, or pdf file."""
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
    # fallback
    return path.read_text(encoding="utf-8", errors="ignore")


def find_after_label(text: str, label: str) -> str | None:
    """Find value after label using regex patterns."""
    if not label:
        return None
    lbl = re.escape(label.rstrip(":"))
    # Match 'Label: value' on same line
    m = re.search(rf"{lbl}\s*[:\-–]?\s*(.+)", text, flags=re.IGNORECASE)
    if m:
        val = m.group(1).strip()
        return val.split("\n")[0].strip()
    # Match label then newline then next line
    m2 = re.search(rf"{lbl}\s*[:\-–]?\s*\n\s*([^\n]+)", text, flags=re.IGNORECASE)
    if m2:
        return m2.group(1).strip()
    return None


def extract_date(text: str) -> str | None:
    """Extract date in dd/mm/yyyy or yyyy-mm-dd format."""
    m = re.search(r"(\d{2}/\d{2}/\d{4})", text)
    if m:
        return m.group(1)
    m2 = re.search(r"(\d{4}-\d{2}-\d{2})", text)
    if m2:
        return m2.group(1)
    return None


def extract_phone(text: str) -> str | None:
    """Extract phone number."""
    m = re.search(r"(\+?\d[\d\s\-()]{6,}\d)", text)
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()
    return None


def write_to_cell(ws, coord: str, value):
    """Write value to Excel cell, handling ranges."""
    if not coord:
        return
    if ":" in coord:
        start = coord.split(":")[0]
    elif "-" in coord:
        start = coord.split("-")[0]
    else:
        start = coord
    try:
        cell = ws[start]
        cell.value = value
    except Exception:
        return


def process_fields_heuristic(text: str, schema: dict) -> list:
    """Heuristic-based field extraction (fallback)."""
    traces = []
    sections = schema.get("sections", [])
    for sec in sections:
        fields = sec.get("fields") or []
        if sec.get("table"):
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
                    lbl = label.rstrip(":")
                    m = re.search(rf"{re.escape(lbl)}.*(si|sí|x|SI|X)", text, flags=re.IGNORECASE)
                    if m:
                        value = "X"
                        reason = "Checkbox marked in text"
                        confidence = "deduced"

            if not value:
                reason = "No match found"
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


def process_fields_llm(text: str, schema: dict, llm_backend: str, llm_model: str) -> list:
    """LLM-based semantic field extraction."""
    if not LLM_AVAILABLE:
        print(f"Warning: LLM extraction not available ({LLM_ERROR}). Falling back to heuristic.", file=sys.stderr)
        return process_fields_heuristic(text, schema)

    try:
        # Create LLM client
        llm_client = create_llm_client(backend=llm_backend, model=llm_model)

        # Create agent
        agent = ElectromechanicosAgent(schema)

        # Extract
        response = agent.extract(text, llm_client)

        # Convert to trace format
        traces = []
        for field_ex in response.fields:
            traces.append({
                "field_id": field_ex.field_id,
                "label": field_ex.label,
                "data_cell": field_ex.data_cell,
                "proposed_value": field_ex.proposed_value,
                "confidence": field_ex.confidence,
                "reason": field_ex.reason,
            })

        return traces

    except Exception as e:
        print(f"Error in LLM extraction: {str(e)}", file=sys.stderr)
        print("Falling back to heuristic extraction.", file=sys.stderr)
        return process_fields_heuristic(text, schema)


def process_tables(text: str, schema: dict) -> list:
    """Extract table rows (not yet fully implemented for dynamics)."""
    traces = []
    sections = schema.get("sections", [])
    for sec in sections:
        table = sec.get("table")
        if not table:
            continue
        tid = table.get("id")
        traces.append({
            "table_id": tid,
            "proposed_rows": [],
            "confidence": "pending",
            "reason": "Dynamic table insertion not yet implemented",
        })
    return traces


def apply_to_workbook(template_path: Path, out_path: Path, traces: list):
    """Write extracted values to Excel template."""
    wb = openpyxl.load_workbook(str(template_path))
    ws = wb.active

    for t in traces:
        cell = t.get("data_cell")
        val = t.get("proposed_value")
        if not cell or val is None:
            continue
        write_to_cell(ws, cell, val)

    wb.save(str(out_path))


def main():
    p = argparse.ArgumentParser(description="Autollenado con extracción heurística o LLM")
    p.add_argument("--schema", required=True, help="Archivo JSON del esquema")
    p.add_argument("--template", required=True, help="Archivo XLSX del cuestionario")
    p.add_argument("--input", required=True, help="Archivo de relevamiento (txt/docx/pdf)")
    p.add_argument("--output", required=True, help="Archivo XLSX de salida")
    p.add_argument("--llm-backend", default=None, help="Backend LLM: 'ollama' o 'openai'")
    p.add_argument("--llm-model", default="mistral", help="Modelo LLM (default: mistral)")
    args = p.parse_args()

    schema_path = Path(args.schema)
    template_path = Path(args.template)
    input_path = Path(args.input)
    out_path = Path(args.output)

    # Validate files
    for path, name in [(schema_path, "Schema"), (template_path, "Template"), (input_path, "Input")]:
        if not path.exists():
            print(f"{name} not found: {path}")
            sys.exit(1)

    # Load schema and text
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    text = read_text_file(input_path)

    # Extract fields
    if args.llm_backend:
        print(f"Extracting with LLM backend: {args.llm_backend} (model: {args.llm_model})", file=sys.stderr)
        traces = process_fields_llm(text, schema, args.llm_backend, args.llm_model)
    else:
        print("Extracting with heuristic method", file=sys.stderr)
        traces = process_fields_heuristic(text, schema)

    table_traces = process_tables(text, schema)

    # Generate trace file
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    trace_file = out_path.with_name(f"trace_{timestamp}.json")
    trace_output = {
        "schema_file": str(schema_path),
        "template": str(template_path),
        "input": str(input_path),
        "generated_at": timestamp,
        "extraction_method": args.llm_backend or "heuristic",
        "fields": traces,
        "tables": table_traces,
    }
    trace_file.write_text(json.dumps(trace_output, ensure_ascii=False, indent=2), encoding="utf-8")

    # Apply to workbook
    apply_to_workbook(template_path, out_path, traces)

    print(f"Autollenado completado")
    print(f"  Archivo de salida: {out_path}")
    print(f"  Trazabilidad: {trace_file}")


if __name__ == "__main__":
    main()
