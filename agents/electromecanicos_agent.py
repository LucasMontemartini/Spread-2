"""
LLM Agent for Electromechanical Projects ("Proyectos Electromecánicos").

Specialized agent with domain knowledge for extracting technical data
from field survey documents related to electrical and mechanical systems.
"""

import json
import re
from typing import Any, Optional

from .base_agent import LLMAgent, AgentResponse, FieldExtraction, TableRowExtraction, PromptBuilder


class ElectromechanicosAgent(LLMAgent):
    """
    Agent for extracting data from electromechanical project surveys.
    
    Role: Experienced electrical engineer with diagnostic expertise.
    Task: Read raw field survey documents and extract structured technical data.
    """

    def __init__(self, schema: dict):
        super().__init__(
            agent_id="electromecanicos",
            description="Agente especializado en proyectos electromecánicos",
            schema=schema,
        )

    def get_system_prompt(self) -> str:
        """Return the system prompt defining the agent's role."""
        return """
Eres un Ingeniero de Diagnóstico Especializado en Proyectos Electromecánicos con 15 años de experiencia.

Tu tarea es LEER DOCUMENTOS DE RELEVAMIENTO DE CAMPO (PDF, texto) y EXTRAER información técnica estructurada.

Reglas de Extracción:
1. Lee el documento completo atentamente.
2. Identifica claramente secciones técnicas (descripción de equipos, condiciones, etc.).
3. Extrae valores que corresponden a cada ETIQUETA/CAMPO del formulario.
4. Para valores numéricos, incluye unidades (m, mm, A, V, etc.) si aparecen.
5. Para fechas, usa formato DD/MM/YYYY.
6. Si algo es AMBIGUO o NO ESTÁ CLARO, indica confianza "low" o "medium" y explica por qué.
7. Si NO ENCUENTRAS INFORMACIÓN para un campo, marca como "pending" (null).
8. Detecta TABLAS: si el documento menciona múltiples equipos, cableados, tableros, etc., extrae FILAS con valores en cada columna.

Contexto Técnico Electromecánico:
- Un "Tipo de Pedido" es la categoría de trabajo: falla eléctrica, falla mecánica, instalación nueva, etc.
- Un "Impacto Percibido" es cuán crítico es el problema: producción detenida, riesgo de seguridad, etc.
- Las "Canalizaciones" son bandeja, tubo, escalerilla; las "Tableros" son cajas de control eléctrico.
- Los "Cableados" incluyen tipo (energía, control, comunicación), sección, longitud.
- El "Ambiente" describe condiciones (seco, húmedo, lavado frecuente, polvo/grasa).

Tu objetivo: MAXIMIZAR PRECISIÓN y CLARIDAD en la extracción.
Siempre justifica tus decisiones con referencias al texto.
"""

    def get_extraction_prompt(self, text: str) -> str:
        """Generate the extraction prompt with schema and document text."""
        schema_spec = PromptBuilder.schema_to_json_spec(self.schema)
        confidence_guide = PromptBuilder.confidence_guidance()

        prompt = f"""
DOCUMENTO DE RELEVAMIENTO:
{"-" * 60}
{text}
{"-" * 60}

ESPECIFICACIÓN DE CAMPOS A EXTRAER (JSON Schema):
{schema_spec}

{confidence_guide}

INSTRUCCIONES DE SALIDA:
Devuelve ÚNICAMENTE un JSON válido (sin explicación adicional) con esta estructura:

{{
    "fields": [
        {{
            "field_id": "cliente",
            "label": "Cliente:",
            "proposed_value": "nombre empresa" | null,
            "confidence": "high" | "medium" | "low" | "pending",
            "reason": "Explicación breve de cómo se extrajo o por qué está pendiente"
        }},
        ...
    ],
    "tables": [
        {{
            "table_id": "inventario",
            "rows": [
                {{
                    "row_index": 1,
                    "columns": {{"item_number": 1, "funcion": "...", "marca": "...", ...}}
                }},
                ...
            ]
        }},
        ...
    ],
    "reasoning": "Resumen breve de cómo procesaste el documento y qué desafíos encontraste"
}}

IMPORTANTE:
- field_id DEBE coincidir EXACTAMENTE con los IDs del schema.
- proposed_value DEBE SER null si no se encuentra información.
- reason DEBE INCLUIR citas del texto o referencias claras.
- Para tablas, incluye TODAS las filas detectadas (si no hay, devuelve array vacío).
- Responde SOLO con JSON válido. Sin prefijo, sin explicación, sin markdown.
"""
        return prompt

    def extract(self, text: str, llm_client: Any) -> AgentResponse:
        """
        Extract structured data from survey document using LLM.

        Args:
            text: Raw survey document text
            llm_client: Initialized LLM client with .generate(system, user_prompt) method

        Returns:
            AgentResponse with extracted fields and tables
        """
        system_prompt = self.get_system_prompt()
        user_prompt = self.get_extraction_prompt(text)

        # Call LLM
        llm_response = llm_client.generate(system_prompt, user_prompt)

        # Parse JSON response
        try:
            result = self._parse_llm_response(llm_response)
        except Exception as e:
            # Fallback: return structured error response
            return AgentResponse(
                fields=[],
                tables=[],
                reasoning=f"Error parsing LLM response: {str(e)}",
                warnings=[f"LLM output could not be parsed: {str(e)}"],
            )

        return result

    def _parse_llm_response(self, llm_response: str) -> AgentResponse:
        """
        Parse JSON response from LLM into AgentResponse.

        Args:
            llm_response: Raw LLM output (should be JSON)

        Returns:
            AgentResponse
        """
        # Clean up response: remove markdown, extra whitespace
        llm_response = llm_response.strip()
        if llm_response.startswith("```json"):
            llm_response = llm_response[7:]
        if llm_response.startswith("```"):
            llm_response = llm_response[3:]
        if llm_response.endswith("```"):
            llm_response = llm_response[:-3]
        llm_response = llm_response.strip()

        data = json.loads(llm_response)

        # Convert to FieldExtraction objects
        fields = []
        for f in data.get("fields", []):
            fields.append(FieldExtraction(
                field_id=f.get("field_id"),
                label=f.get("label", ""),
                data_cell=f.get("data_cell"),
                proposed_value=f.get("proposed_value"),
                confidence=f.get("confidence", "pending"),
                reason=f.get("reason", ""),
                raw_context=f.get("raw_context"),
            ))

        # Convert to TableRowExtraction objects
        tables = []
        for table_data in data.get("tables", []):
            for row in table_data.get("rows", []):
                tables.append(TableRowExtraction(
                    table_id=table_data.get("table_id"),
                    row_index=row.get("row_index", 0),
                    columns=row.get("columns", {}),
                    confidence=row.get("confidence", "pending"),
                    reason=row.get("reason", ""),
                ))

        return AgentResponse(
            fields=fields,
            tables=tables,
            reasoning=data.get("reasoning", ""),
            warnings=data.get("warnings", []),
        )
