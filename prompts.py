"""Prompt and function schema definitions."""

from __future__ import annotations


TOOL_DEFINITIONS: dict[str, dict] = {
    "list_files": {
        "name": "list_files",
        "description": "List repository files and directories, excluding sensitive and generated paths.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    "read_file": {
        "name": "read_file",
        "description": "Read a UTF-8 text file within the repository.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"path": {"type": "STRING", "description": "Repository-relative path"}},
            "required": ["path"],
        },
    },
    "search_codebase": {
        "name": "search_codebase",
        "description": "Search repository text files for a literal, case-insensitive query.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"query": {"type": "STRING", "description": "Text to search for"}},
            "required": ["query"],
        },
    },
    "edit_file": {
        "name": "edit_file",
        "description": "Replace one unique exact text section in a file after user approval.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "path": {"type": "STRING", "description": "Repository-relative path"},
                "old_text": {"type": "STRING", "description": "Exact existing text"},
                "new_text": {"type": "STRING", "description": "Replacement text"},
            },
            "required": ["path", "old_text", "new_text"],
        },
    },
    "create_file": {
        "name": "create_file",
        "description": "Create a new repository file after user approval.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "path": {"type": "STRING", "description": "Repository-relative path"},
                "content": {"type": "STRING", "description": "UTF-8 file contents"},
            },
            "required": ["path", "content"],
        },
    },
    "run_tests": {
        "name": "run_tests",
        "description": "Run the configured test command in a resource-limited, network-disabled Docker container.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
}


def enabled_tool_definitions(enabled_names: tuple[str, ...]) -> list[dict]:
    return [
        TOOL_DEFINITIONS[name]
        for name in enabled_names
        if name in TOOL_DEFINITIONS
    ]
