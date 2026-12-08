import unittest

from google.genai import types

from agent import CodingAgent


class FakeTools:
    def __init__(self):
        self.calls = []

    def enabled_definitions(self):
        return [{"name": "list_files"}]

    def execute(self, name, arguments):
        self.calls.append((name, arguments))
        return "app.py"


class FakeLLM:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.histories = []

    def generate(self, history, system_prompt, tool_definitions):
        self.histories.append((list(history), system_prompt, tool_definitions))
        return next(self.responses)


class AgentTests(unittest.TestCase):
    def test_function_call_then_final_answer_preserves_history(self):
        tool_call = types.Content(
            role="model",
            parts=[
                types.Part(
                    function_call=types.FunctionCall(
                        name="list_files",
                        args={},
                    )
                )
            ],
        )
        final = types.Content(role="model", parts=[types.Part(text="Found app.py.")])
        llm = FakeLLM([tool_call, final, final])
        tools = FakeTools()
        observed = []
        agent = CodingAgent(llm, tools, "system", 3, lambda name, args: observed.append((name, args)))

        self.assertEqual(agent.respond("Find files"), "Found app.py.")
        self.assertEqual(tools.calls, [("list_files", {})])
        self.assertEqual(observed, [("list_files", {})])
        self.assertEqual(len(agent.history), 4)
        self.assertEqual(len(llm.histories[1][0]), 3)
        self.assertEqual(llm.histories[0][1], "system")

        agent.respond("Another request")
        self.assertEqual(agent.history[4].role, "user")

    def test_iteration_limit_is_reported(self):
        tool_call = types.Content(
            role="model",
            parts=[types.Part(function_call=types.FunctionCall(name="list_files", args={}))],
        )
        agent = CodingAgent(FakeLLM([tool_call]), FakeTools(), "system", 1)
        self.assertIn("reaching the configured limit", agent.respond("Continue"))

    def test_clear_history(self):
        agent = CodingAgent(
            FakeLLM([types.Content(role="model", parts=[types.Part(text="ok")])]),
            FakeTools(),
            "system",
            1,
        )
        agent.respond("Hi")
        agent.clear_history()
        self.assertEqual(agent.history, [])


if __name__ == "__main__":
    unittest.main()
