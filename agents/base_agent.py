"""
LLM Agent base class and interfaces for semantic extraction from survey documents.

This module provides the foundation for building domain-specific agents
that extract structured data from raw field survey documents using LLMs.
"""

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional


@dataclass
class FieldExtraction:
    """Result of extracting a single field from a survey document."""
    field_id: str
    label: str
    data_cell: Optional[str]
    proposed_value: Optional[Any]
    confidence: str  # "high", "medium", "low", "pending"
    reason: str
    raw_context: Optional[str] = None  # Source text fragment


@dataclass
class TableRowExtraction:
    """Result of extracting a row for a dynamic table."""
    table_id: str
    row_index: int
    columns: Dict[str, Any]  # {column_id: value, ...}
    confidence: str
    reason: str


@dataclass
class AgentResponse:
    """Structured response from an LLM agent."""
    fields: List[FieldExtraction]
    tables: List[TableRowExtraction]
    reasoning: str  # Agent's reasoning process
    warnings: List[str] = None

    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []

    def to_dict(self) -> dict:
        return {
            "fields": [asdict(f) for f in self.fields],
            "tables": [asdict(t) for t in self.tables],
            "reasoning": self.reasoning,
            "warnings": self.warnings,
        }


class LLMAgent(ABC):
    """Abstract base class for domain-specific extraction agents."""

    def __init__(self, agent_id: str, description: str, schema: dict):
        self.agent_id = agent_id
        self.description = description
        self.schema = schema

    @abstractmethod
    def extract(self, text: str, llm_client: Any) -> AgentResponse:
        """
        Extract structured data from survey document text using LLM.

        Args:
            text: Raw text from survey document
            llm_client: Configured LLM client (Ollama, OpenAI, etc.)

        Returns:
            AgentResponse with extracted fields and tables
        """
        pass

    @abstractmethod
    def get_system_prompt(self) -> str:
        """Return the system prompt that defines the agent's role and behavior."""
        pass

    @abstractmethod
    def get_extraction_prompt(self, text: str) -> str:
        """Generate the extraction prompt for the given document text."""
        pass


class PromptBuilder:
    """Helper to build structured prompts for LLM extraction."""

    @staticmethod
    def schema_to_json_spec(schema: dict) -> str:
        """Convert schema to JSON specification for prompt."""
        spec = {
            "fields": []
        }
        for section in schema.get("sections", []):
            for field in section.get("fields", []):
                spec["fields"].append({
                    "id": field.get("id"),
                    "label": field.get("label"),
                    "type": field.get("type"),
                    "required": field.get("required", False),
                })
            if section.get("table"):
                table = section["table"]
                spec["fields"].append({
                    "id": table.get("id"),
                    "type": "table",
                    "columns": [
                        {"id": c.get("id"), "header": c.get("header"), "type": c.get("type")}
                        for c in table.get("columns", [])
                    ]
                })
        return json.dumps(spec, ensure_ascii=False, indent=2)

    @staticmethod
    def confidence_guidance() -> str:
        """Return guidance on confidence levels for LLM."""
        return """
Confidence levels:
- "high": Direct textual match or very clear inference
- "medium": Reasonable inference but some ambiguity
- "low": Weak signal or likely incorrect
- "pending": No information found; leave as null

Always include a clear 'reason' explaining how the value was inferred.
        """
