Autollenado (versión heurística)

Descripción breve
- Script: `scripts/autofill.py`
- Objetivo: Proponer valores para los campos definidos en el `schema` y escribir solo en las celdas `data_cell` del `template`.
- Salida: un archivo XLSX resultado y un JSON de trazabilidad `trace_<timestamp>.json`.

Contexto y contratos
- Contexto general: `PROJECT_CONTEXT.md`
- Contrato IA -> sistema: `contracts/ia_response.schema.json`
- Validación de schemas vs XLSX: `scripts/validate_schemas.py`

Dependencias recomendadas
- Python 3.10+
- openpyxl
- python-docx (opcional, para .docx)
- pdfplumber (opcional, para .pdf)

Instalación rápida (si usa venv):

```bash
python -m venv .venv
source .venv/bin/activate
pip install openpyxl python-docx pdfplumber
```

Uso mínimo

```bash
python scripts/autofill.py \
  --schema schema_PROYECTOS_ELECTROMECANICOS_DRAFT.json \
  --template "CUESTIONARIO PROYECTOS ELECTROMECÁNICOS (1).xlsx" \
  --input ejemplo_relevamiento.txt \
  --output salida_llenada.xlsx
```

Notas importantes
- Esta versión usa heurísticas (búsqueda por etiqueta, regex) para autollenar; siempre validar manualmente con el editor de mapeos antes de entregar.
- No inserta filas en tablas dinámicas; las tablas se marcan en el `trace` para revisión.
- El `trace` contiene la razón y la confianza (`deduced`, `estimated`, `pending`).

Siguientes pasos sugeridos
- Integrar un LLM local o servicio para mejorar la extracción semántica.
- Añadir inserción controlada de filas en tablas dinámicas respetando estilos del template.
- Conectar los outputs del editor de mapeos para aplicar validaciones y excepciones por campo.
