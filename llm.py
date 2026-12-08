"""Gemini API adapter using native function calling."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from google import genai
from google.genai import types

class GeminiClient:
    def __init__(self, api_key: str, model: str) -> None:
        self._client = genai.Client(api_key=api_key)
        self._model = model

    def generate(
        self,
        history: Sequence[types.Content],
        system_prompt: str,
        tool_definitions: list[dict[str, Any]],
    ) -> types.Content:
        tools = [{"function_declarations": tool_definitions}] if tool_definitions else None
        response = self._client.models.generate_content(
            model=self._model,
            contents=list(history),
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                tools=tools,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            ),
        )
        if not response.candidates or response.candidates[0].content is None:
            raise RuntimeError("Gemini returned no candidate content")
        return response.candidates[0].content
