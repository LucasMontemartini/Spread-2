"""
LLM Client abstraction supporting multiple backends (Ollama, OpenAI, etc.).
"""

import os
from abc import ABC, abstractmethod
from typing import Optional


class LLMClient(ABC):
    """Abstract base class for LLM backends."""

    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """
        Generate text response from LLM.

        Args:
            system_prompt: System role/instruction
            user_prompt: User query/task

        Returns:
            Generated text response
        """
        pass


class OllamaClient(LLMClient):
    """Client for local Ollama service."""

    def __init__(self, model: str = "mistral", base_url: str = "http://localhost:11434"):
        """
        Initialize Ollama client.

        Args:
            model: Model name (e.g., "mistral", "llama2", "neural-chat")
            base_url: Ollama service URL
        """
        self.model = model
        self.base_url = base_url

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Generate response using Ollama."""
        try:
            import requests
        except ImportError:
            raise ImportError("requests library required for Ollama client. Install: pip install requests")

        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": user_prompt,
                    "system": system_prompt,
                    "stream": False,
                    "temperature": 0.3,  # Lower for consistency
                },
                timeout=120,
            )
            response.raise_for_status()
            return response.json()["response"]
        except Exception as e:
            raise RuntimeError(f"Ollama generation failed: {str(e)}")


class OpenAIClient(LLMClient):
    """Client for OpenAI API."""

    def __init__(self, model: str = "gpt-3.5-turbo", api_key: Optional[str] = None):
        """
        Initialize OpenAI client.

        Args:
            model: Model name (e.g., "gpt-3.5-turbo", "gpt-4")
            api_key: API key (uses OPENAI_API_KEY env var if not provided)
        """
        self.model = model
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OpenAI API key not provided and OPENAI_API_KEY not set")

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Generate response using OpenAI API."""
        try:
            import openai
        except ImportError:
            raise ImportError("openai library required. Install: pip install openai")

        try:
            client = openai.OpenAI(api_key=self.api_key)
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
            )
            return response.choices[0].message.content
        except Exception as e:
            raise RuntimeError(f"OpenAI generation failed: {str(e)}")


def create_llm_client(backend: str = "ollama", **kwargs) -> LLMClient:
    """
    Factory function to create LLM client.

    Args:
        backend: "ollama" or "openai"
        **kwargs: Backend-specific parameters

    Returns:
        Initialized LLM client

    Example:
        client = create_llm_client("ollama", model="mistral")
        response = client.generate("You are helpful.", "Hello!")
    """
    if backend.lower() == "ollama":
        return OllamaClient(**kwargs)
    elif backend.lower() == "openai":
        return OpenAIClient(**kwargs)
    else:
        raise ValueError(f"Unknown LLM backend: {backend}")
