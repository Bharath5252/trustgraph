"""A listing that fails must not look like a listing that found nothing.

The ``list-*`` and ``show-*`` commands answer a failure with a message and
exit 0, so a script that reads capabilities, schemas or metrics cannot tell a
lookup that failed from one that came back empty. They now write the message
to stderr and exit 1, like the download, remove, upload, get and put commands
do.

The modules parse their arguments at import time, so each one is loaded the
way ``test_remove_commands_exit_code.py`` loads them: everything above the
``__main__`` guard, executed into a fresh module.
"""

import ast
import sys
import types
from pathlib import Path

import pytest
import requests

CLI = Path(__file__).parents[3] / "trustgraph-cli" / "trustgraph" / "cli"

CASES = [
    ("list_capabilities", []),
    ("list_cloze_models", []),
    ("list_collections", []),
    ("list_config_items", ["--type", "prompt"]),
    ("list_models", []),
    ("list_ontologies", []),
    ("list_policy_rules", []),
    ("list_remote_actions", []),
    ("list_schemas", []),
    ("show_config", []),
    ("show_consumer_state", []),
    ("show_flow_blueprints", []),
    ("show_flows", []),
    ("show_graph", []),
    ("show_kg_cores", []),
    ("show_library_documents", []),
    ("show_library_processing", []),
    ("show_mcp_tools", []),
    ("show_parameter_types", []),
    ("show_processor_state", []),
    ("show_prompts", []),
    ("show_token_costs", []),
    ("show_token_rate", []),
    ("show_tools", []),
]


def _load_module(name):
    """Execute a CLI module without running its entry point."""
    source = (CLI / f"{name}.py").read_text()
    tree = ast.parse(source)
    body = [
        node for node in tree.body
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.ClassDef,
                             ast.FunctionDef, ast.AsyncFunctionDef, ast.Assign))
    ]
    module = types.ModuleType(name)
    exec(compile(ast.Module(body=body, type_ignores=[]), name, "exec"),
         module.__dict__)
    return module


def _unreachable(*args, **kwargs):
    raise RuntimeError("connection refused")


class _Unreachable:
    """An API client that cannot be built, standing in for an unreachable server."""

    def __init__(self, *args, **kwargs):
        raise RuntimeError("connection refused")


@pytest.mark.parametrize(("name", "argv"), CASES)
def test_a_failed_listing_exits_non_zero(name, argv, monkeypatch, capsys):
    module = _load_module(name)
    monkeypatch.setattr(module, "Api", _Unreachable, raising=False)
    # Some commands talk to the metrics endpoint over HTTP, and some call a
    # module-level function of their own name. Both fail the same way here.
    monkeypatch.setattr(module, name, _unreachable, raising=False)
    monkeypatch.setattr(requests, "get", _unreachable)
    monkeypatch.setattr(requests, "post", _unreachable)
    monkeypatch.setattr(sys, "argv", [f"tg-{name.replace('_', '-')}", *argv])

    with pytest.raises(SystemExit) as exit_info:
        module.main()

    assert exit_info.value.code == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Exception: connection refused" in captured.err
