"""Tests for the ContractGuard interactive command-line interface."""

from types import SimpleNamespace

import anyio

from contractguard import agent_cli


def test_cli_processes_question_and_exits(
    monkeypatch,
    capsys,
) -> None:
    received_questions = []

    class FakeAgent:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return False

        async def run(self, question: str):
            received_questions.append(question)

            return SimpleNamespace(
                output="Total paid revenue: 135762.12 DKK"
            )

    answers = iter([
        "",
        "What is our total paid revenue?",
        "exit",
    ])

    monkeypatch.setattr(
        agent_cli,
        "create_contractguard_agent",
        lambda: FakeAgent(),
    )

    monkeypatch.setattr(
        "builtins.input",
        lambda prompt="": next(answers),
    )

    anyio.run(agent_cli.run_interactive_session)

    output = capsys.readouterr().out

    # Empty input must not be sent to the agent.
    assert received_questions == [
        "What is our total paid revenue?"
    ]

    # The returned answer must be displayed.
    assert "Total paid revenue: 135762.12 DKK" in output

    # The application must exit when requested.
    assert "Exiting ContractGuard." in output

    # Verify correct output formatting.
    assert "\\nContractGuard:" not in output
