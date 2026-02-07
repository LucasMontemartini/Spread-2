Contracts de datos (IA <-> Sistema)

Estos contratos definen el formato esperado de salida de la IA para el autollenado.
Son el puente entre:
- IA -> sistema (estructura de extracción)
- sistema -> Excel (mapeo a data_cell)

Archivos
- ia_response.schema.json: JSON Schema del payload de extracción.

Notas
- La IA debe devolver datos estructurados según este contrato.
- El sistema valida y aplica solo a celdas data_cell, sin tocar layout.
- En esta etapa no se integra la IA, solo se fija el contrato.
