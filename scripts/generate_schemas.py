#!/usr/bin/env python3
"""
Generar schemas JSON para todos los cuestionarios analizando templates XLSX.
"""

import json
import openpyxl
from pathlib import Path
from typing import Dict, List, Any, Optional


def extract_schema_from_template(template_path: Path, project_type: str) -> dict:
    """
    Analizar template XLSX y generar schema JSON.
    
    Args:
        template_path: Ruta del XLSX
        project_type: Nombre del tipo de proyecto (para descripción)
    
    Returns:
        Dict con estructura de schema
    """
    wb = openpyxl.load_workbook(str(template_path))
    ws = wb.active
    
    sections = []
    
    # Detectar secciones leyendo la estructura
    # Patrón: título de sección (merged, en negrita) + campos debajo
    
    current_section = None
    fields_buffer = []
    
    for row in range(6, ws.max_row + 1):  # Empezar después del header
        cell_a = ws.cell(row, 1)
        cell_b = ws.cell(row, 2)
        
        # Detectar título de sección (texto en A, sin valor en B, generalmente merged)
        if cell_a.value and isinstance(cell_a.value, str) and (not cell_b.value or cell_b.value == ""):
            # Posible título de sección
            text = cell_a.value.strip()
            if len(text) > 5 and not text.endswith(":"):
                # Es probablemente un título de sección
                if current_section and fields_buffer:
                    current_section["fields"] = fields_buffer
                    sections.append(current_section)
                    fields_buffer = []
                
                current_section = {
                    "id": text.lower().replace(" ", "_")[:30],
                    "title": text,
                    "description": "",
                    "row_start": row,
                    "row_end": row,
                    "fields": []
                }
        
        # Detectar campos (label en A, valor esperado en B)
        elif cell_a.value and isinstance(cell_a.value, str) and cell_a.value.strip().endswith(":"):
            label = cell_a.value.strip()
            field_id = label.rstrip(":").lower().replace(" ", "_").replace("/", "_")[:30]
            
            field = {
                "id": field_id,
                "label": label,
                "label_cell": f"A{row}",
                "data_cell": f"B{row}",
                "type": "text",
                "required": False,
                "description": ""
            }
            
            # Inferir tipo por keywords en el label
            if "fecha" in label.lower():
                field["type"] = "date"
            elif "telefono" in label.lower() or "whatsapp" in label.lower():
                field["type"] = "phone"
            elif "observ" in label.lower() or "descripción" in label.lower() or "comentario" in label.lower():
                field["type"] = "textarea"
            
            fields_buffer.append(field)
            
            if current_section:
                current_section["row_end"] = row
    
    # Agregar última sección si existe
    if current_section and fields_buffer:
        current_section["fields"] = fields_buffer
        sections.append(current_section)
    
    return {
        "file": template_path.name,
        "description": f"Schema de variables para el cuestionario de {project_type}",
        "created": "2026-02-06",
        "note": "Generado automáticamente del template XLSX. Revisar y completar/corregir.",
        "sections": sections
    }


def main():
    templates = {
        "IT-OT": ("CUESTIONARIO PROYECTOS IT–OT (1).xlsx", "Proyectos IT–OT"),
        "SPOT": ("CUESTIONARIO TRABAJOS SPOT (1).xlsx", "Trabajos SPOT"),
        "MANTENIMIENTO": ("CUESTIONARIO SERVICIOS DE MANTENIMIENTO INTEGRAL (1).xlsx", "Servicios de Mantenimiento Integral"),
    }
    
    for key, (file_name, project_type) in templates.items():
        path = Path(file_name)
        if not path.exists():
            print(f"⚠️  {key}: {file_name} no encontrado")
            continue
        
        try:
            schema = extract_schema_from_template(path, project_type)
            
            # Guardar schema
            output_file = f"schema_{key}_DRAFT.json"
            output_path = Path(output_file)
            output_path.write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")
            
            print(f"✅ {key}:")
            print(f"   Template: {file_name}")
            print(f"   Schema guardado: {output_file}")
            print(f"   Secciones detectadas: {len(schema['sections'])}")
            print(f"   Campos totales: {sum(len(s.get('fields', [])) for s in schema['sections'])}")
        
        except Exception as e:
            print(f"❌ {key}: Error - {e}")


if __name__ == "__main__":
    main()
