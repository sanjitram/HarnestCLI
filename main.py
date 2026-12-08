"""Terminal entry point for the Gemini coding harness."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.syntax import Syntax

from agent import CodingAgent
from config import load_config
from llm import GeminiClient
from permissions import PermissionManager
from tools import RepositoryTools


console = Console()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="A lightweight Gemini coding harness")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Target repository")
    parser.add_argument("--config", type=Path, help="Optional JSON harness configuration")
    return parser.parse_args()


def _approval(tool_name: str, path: str, diff: str) -> bool:
    console.print(Panel(Syntax(diff or "(empty change)", "diff", theme="monokai"), title=f"Proposed {tool_name}: {path}"))
    return Confirm.ask("Apply this change?", default=False)


def _tool_notice(name: str, arguments: dict) -> None:
    console.print(f"[bold cyan]Tool[/bold cyan] [green]{name}[/green] {arguments}")


def _show_tool_result(name: str, result: object) -> None:
    if isinstance(result, dict) and "error" in result:
        console.print(f"[red]{name} failed:[/red] {result['error']}")
    elif name == "run_tests":
        success = isinstance(result, str) and result.startswith("Exit code: 0")
        console.print(
            Panel(
                str(result),
                title="Test results",
                border_style="green" if success else "red",
            )
        )


def main() -> int:
    args = parse_args()
    repo = args.repo.expanduser().resolve()
    if not repo.is_dir():
        console.print(f"[red]Repository directory does not exist:[/red] {repo}")
        return 2

    load_dotenv(Path(__file__).with_name(".env"))
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL")
    if not api_key or not model:
        console.print("[red]Set GEMINI_API_KEY and GEMINI_MODEL in your .env file.[/red]")
        return 2

    try:
        config = load_config(args.config)
        permissions = PermissionManager(config, _approval)
        tools = RepositoryTools(repo, config, permissions)
        agent = CodingAgent(
            GeminiClient(api_key, model),
            tools,
            config.system_prompt,
            config.max_iterations,
            on_tool_call=_tool_notice,
            on_tool_result=_show_tool_result,
        )
    except (ValueError, OSError) as exc:
        console.print(f"[red]Configuration error:[/red] {exc}")
        return 2

    console.print(Panel(f"[bold]Gemini Coding Harness[/bold]\nRepository: {repo}\nModel: {model}", expand=False))
    console.print("Type [bold]/help[/bold] for commands. File edits always require approval.")
    while True:
        try:
            user_message = Prompt.ask("\n[bold blue]You[/bold blue]").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\nGoodbye.")
            return 0
        if not user_message:
            continue
        if user_message == "/exit":
            console.print("Goodbye.")
            return 0
        if user_message == "/clear":
            agent.clear_history()
            console.print("[dim]Conversation history cleared.[/dim]")
            continue
        if user_message == "/help":
            console.print(
                "[bold]/exit[/bold] quit · [bold]/clear[/bold] clear conversation · "
                "[bold]/help[/bold] show commands"
            )
            continue
        console.print(Panel(user_message, title="Request", border_style="blue"))
        try:
            answer = agent.respond(user_message)
            console.print(Panel(answer, title="Assistant", border_style="green"))
        except (genai.errors.APIError, RuntimeError) as exc:
            console.print(f"[red]Gemini request failed:[/red] {exc}")
        except Exception as exc:
            console.print(f"[red]Request failed:[/red] {exc}")


if __name__ == "__main__":
    sys.exit(main())
