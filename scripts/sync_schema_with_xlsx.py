#!/usr/bin/env python3
"""
Sync schema labels/title cells with actual XLSX content.
- Fixes label/title mismatches by locating the correct cell in the sheet.
- Updates label text to match sheet when needed.
- Adjusts out-of-bounds data_cell based on label position.
"""

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import openpyxl
from openpyxl.utils import column_index_from_string, get_column_letter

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


def parse_cell(coord: str) -> Optional[Tuple[int, int]]:
    if not coord:
        return None
    m = re.match(r"^([A-Za-z]+)(\d+)$", coord)
    if not m:
        return None
    col = column_index_from_string(m.group(1))
    row = int(m.group(2))
    return row, col


def cell_in_bounds(ws, coord: str) -> bool:
    rc = parse_cell(coord)
    if not rc:
        return False
    row, col = rc
    return 1 <= row <= ws.max_row and 1 <= col <= ws.max_column


def build_value_map(ws, max_col: int = 10) -> Dict[str, List[str]]:
    values: Dict[str, List[str]] = {}
    # Limit columns to avoid scanning full 16k columns in templates with formatting
    for row in ws.iter_rows(min_col=1, max_col=max_col):
        for cell in row:
            if cell.value is None:
                continue
            text = normalize_text(cell.value)
            if not text:
                continue
            coord = cell.coordinate
            values.setdefault(text, []).append(coord)
    return values


def find_label_cell(value_map: Dict[str, List[str]], label: str) -> Optional[str]:
    if not label:
        return None
    key = normalize_text(label)
    matches = value_map.get(key, [])
    if len(matches) == 1:
        return matches[0]
    return None


def set_data_cell_right_of(label_cell: str) -> Optional[str]:
    rc = parse_cell(label_cell)
    if not rc:
        return None
    row, col = rc
    return f"{get_column_letter(col + 1)}{row}"


def adjust_data_cell_for_textarea(field: dict, label_cell: str) -> Optional[str]:
    rc = parse_cell(label_cell)
    if not rc:
        return None
    start_row, start_col = rc
    start_row += 1
    rows = int(field.get("rows") or 3)
    end_row = start_row + rows - 1

    # Use existing data_cell to infer columns if possible
    data_cell = field.get("data_cell") or ""
    m = re.match(r"^([A-Za-z]+)(\d+):([A-Za-z]+)(\d+)$", data_cell)
    if m:
        start_col_letter = m.group(1)
        end_col_letter = m.group(3)
    else:
        start_col_letter = get_column_letter(start_col)
        end_col_letter = "G" if field.get("style") == "combined" else get_column_letter(start_col)

    return f"{start_col_letter}{start_row}:{end_col_letter}{end_row}"


def sync_fields(ws, value_map, fields: List[dict]):
    for field in fields:
        # Handle nested group fields
        if "fields" in field and isinstance(field["fields"], list):
            sync_fields(ws, value_map, field["fields"])

        label = field.get("label")
        label_cell = field.get("label_cell")

        # Sync label_cell + label
        if label:
            if label_cell:
                lc = start_cell(label_cell)
                if cell_in_bounds(ws, lc):
                    actual = normalize_text(ws[lc].value)
                    expected = normalize_text(label)
                    if actual != expected:
                        # Try to locate the label elsewhere first
                        found = find_label_cell(value_map, label)
                        if found:
                            field["label_cell"] = found
                        elif actual:
                            # Align label to actual cell text
                            field["label"] = ws[lc].value
                else:
                    found = find_label_cell(value_map, label)
                    if found:
                        field["label_cell"] = found
                    else:
                        # leave as-is, no safe correction
                        pass
            else:
                found = find_label_cell(value_map, label)
                if found:
                    field["label_cell"] = found

        # Adjust data_cell if out of bounds
        data_cell = field.get("data_cell")
        if data_cell:
            dc = start_cell(data_cell)
            if not cell_in_bounds(ws, dc):
                # try to align to label_cell
                lc = field.get("label_cell")
                if lc:
                    if field.get("type") == "textarea":
                        new_range = adjust_data_cell_for_textarea(field, lc)
                        if new_range:
                            field["data_cell"] = new_range
                    else:
                        right = set_data_cell_right_of(lc)
                        if right:
                            field["data_cell"] = right


def sync_schema(schema_path: Path):
    data = json.loads(schema_path.read_text(encoding="utf-8"))
    xlsx_name = data.get("file")
    if not xlsx_name:
        return False
    xlsx_path = ROOT / xlsx_name
    if not xlsx_path.exists():
        return False

    wb = openpyxl.load_workbook(str(xlsx_path))
    ws = wb.active
    value_map = build_value_map(ws, max_col=10)

    for section in data.get("sections", []):
        title = section.get("title")
        title_cell = section.get("title_cell")

        if title_cell:
            tc = start_cell(title_cell)
            if cell_in_bounds(ws, tc):
                actual = normalize_text(ws[tc].value)
                expected = normalize_text(title)
                if title:
                    if actual != expected:
                        # Try to find the title elsewhere first
                        found = find_label_cell(value_map, title)
                        if found:
                            section["title_cell"] = f"{found}"
                        elif actual:
                            section["title"] = ws[tc].value
                else:
                    if actual:
                        section["title"] = ws[tc].value
            else:
                if title:
                    found = find_label_cell(value_map, title)
                    if found:
                        section["title_cell"] = found

        fields = section.get("fields") or []
        if fields:
            sync_fields(ws, value_map, fields)

    schema_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return True


def main():
    schemas = sorted(ROOT.glob("schema_*_FINAL.json"))
    if not schemas:
        print("No schema_*_FINAL.json files found")
        return 1
    for schema_path in schemas:
        ok = sync_schema(schema_path)
        if ok:
            print(f"Synced: {schema_path.name}")
        else:
            print(f"Skipped: {schema_path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
