#!/usr/bin/env python3
"""
Validate that schema_*_FINAL.json files match their XLSX templates.
Checks:
- schema "file" exists
- label_cell matches label text
- title_cell matches section title (when provided)
- data_cell coordinates are within worksheet bounds
"""

import json
import re
from pathlib import Path
from typing import Dict, List

import openpyxl
from openpyxl.utils import column_index_from_string


ROOT = Path(__file__).resolve().parent.parent


def normalize_text(value) -> str:
    if value is None:
        return ""
    text = str(value)
    text = text.replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def start_cell(coord: str) -> str:
    if not coord:
        return coord
    if ":" in coord:
        return coord.split(":", 1)[0]
    if "-" in coord:
        return coord.split("-", 1)[0]
    return coord


def cell_in_bounds(ws, coord: str) -> bool:
    if not coord:
        return False
    try:
        m = re.match(r"^([A-Za-z]+)(\d+)$", coord)
        if not m:
            return False
        col = column_index_from_string(m.group(1))
        row = int(m.group(2))
        return 1 <= row <= ws.max_row and 1 <= col <= ws.max_column
    except Exception:
        return False


def validate_schema(schema_path: Path) -> Dict:
    data = json.loads(schema_path.read_text(encoding="utf-8"))
    xlsx_name = data.get("file")
    report = {
        "schema": schema_path.name,
        "xlsx": xlsx_name,
        "errors": [],
        "warnings": [],
    }

    if not xlsx_name:
        report["errors"].append("schema.file missing")
        return report

    xlsx_path = ROOT / xlsx_name
    if not xlsx_path.exists():
        report["errors"].append(f"xlsx not found: {xlsx_name}")
        return report

    wb = openpyxl.load_workbook(str(xlsx_path))
    ws = wb.active

    for section in data.get("sections", []):
        title_cell = section.get("title_cell")
        title = section.get("title")
        if title_cell and title:
            sc = start_cell(title_cell)
            if not cell_in_bounds(ws, sc):
                report["errors"].append(f"section title_cell out of bounds: {title_cell}")
            else:
                actual = normalize_text(ws[sc].value)
                expected = normalize_text(title)
                if actual != expected:
                    report["errors"].append(
                        f"section title mismatch at {title_cell}: expected '{expected}', found '{actual}'"
                    )

        for field in section.get("fields", []) or []:
            label = field.get("label")
            label_cell = field.get("label_cell")
            data_cell = field.get("data_cell")

            if label_cell and label:
                lc = start_cell(label_cell)
                if not cell_in_bounds(ws, lc):
                    report["errors"].append(f"label_cell out of bounds: {label_cell} (field {field.get('id')})")
                else:
                    actual = normalize_text(ws[lc].value)
                    expected = normalize_text(label)
                    if actual != expected:
                        report["errors"].append(
                            f"label mismatch at {label_cell} (field {field.get('id')}): expected '{expected}', found '{actual}'"
                        )

            if data_cell:
                dc = start_cell(data_cell)
                if not cell_in_bounds(ws, dc):
                    report["errors"].append(f"data_cell out of bounds: {data_cell} (field {field.get('id')})")

    return report


def main():
    schemas = sorted(ROOT.glob("schema_*_FINAL.json"))
    if not schemas:
        print("No schema_*_FINAL.json files found")
        return 1

    all_errors = 0
    for schema_path in schemas:
        report = validate_schema(schema_path)
        errors = report["errors"]
        if errors:
            all_errors += len(errors)
            print(f"[FAIL] {report['schema']} -> {report['xlsx']}")
            for err in errors:
                print(f"  - {err}")
        else:
            print(f"[OK] {report['schema']} -> {report['xlsx']}")

    if all_errors:
        print(f"\nTotal errors: {all_errors}")
        return 2
    print("\nAll schemas validated successfully")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
