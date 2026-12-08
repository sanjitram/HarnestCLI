"""Manual Gemini function-calling loop with persistent session history."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol

from google.genai import types


class LLMClient(Protocol):
    def generate(
        self,
        history: list[types.Content],
        system_prompt: str,
        tool_definitions: list[dict[str, Any]],
    ) -> types.Content: ...


class ToolExecutor(Protocol):
    def enabled_definitions(self) -> list[dict[str, Any]]: ...

    def execute(self, name: str, arguments: Any) -> Any: ...


ToolObserver = Callable[[str, dict[str, Any]], None]
ToolResultObserver = Callable[[str, Any], None]


class CodingAgent:
    def __init__(
        self,
        llm: LLMClient,
        tools: ToolExecutor,
        system_prompt: str,
        max_iterations: int,
        on_tool_call: ToolObserver | None = None,
        on_tool_result: ToolResultObserver | None = None,
    ) -> None:
        self.llm = llm
        self.tools = tools
        self.system_prompt = system_prompt
        self.max_iterations = max_iterations
        self.on_tool_call = on_tool_call or (lambda _name, _args: None)
        self.on_tool_result = on_tool_result or (lambda _name, _result: None)
        self.history: list[types.Content] = []

    def clear_history(self) -> None:
        self.history.clear()

    def respond(self, user_message: str) -> str:
        # Retain user, model, and function-result turns for the whole terminal session.
        self.history.append(
            types.Content(role="user", parts=[types.Part(text=user_message)])
        )
        definitions = self.tools.enabled_definitions()

        for _ in range(self.max_iterations):
            response = self.llm.generate(self.history, self.system_prompt, definitions)
            self.history.append(response)
            function_calls = [
                part.function_call
                for part in response.parts or []
                if part.function_call is not None
            ]
            if not function_calls:
                return "\n".join(
                    part.text for part in response.parts or [] if part.text
                ) or "(The model returned an empty response.)"

            # Fulfill every requested function call before asking Gemini for another turn.
            function_responses = []
            for call in function_calls:
                name = call.name or ""
                arguments = dict(call.args or {})
                self.on_tool_call(name, arguments)
                result = self.tools.execute(name, arguments)
                self.on_tool_result(name, result)
                function_responses.append(
                    types.Part.from_function_response(
                        name=name,
                        response={"result": result},
                    )
                )
            self.history.append(
                types.Content(role="user", parts=function_responses)
            )

        return (
            f"Stopped after reaching the configured limit of "
            f"{self.max_iterations} model iterations. Ask me to continue."
        )
