"""Interactive command-line interface for the ContractGuard agent."""

import anyio
from pydantic_ai.exceptions import AgentRunError

from contractguard.agent import create_contractguard_agent


async def run_interactive_session() -> None:
    """Run an interactive session with the ContractGuard agent."""

    agent = create_contractguard_agent()

    async with agent:
        print("ContractGuard AI Analyst")
        print("Type your question and press Enter.")
        print("Type 'exit' or 'quit' to close the application.")
        print()

        while True:
            try:
                question = input("You: ").strip()
            except EOFError:
                print("\\nInput closed. Exiting ContractGuard.")
                break

            if question.lower() in {"exit", "quit"}:
                print("Exiting ContractGuard.")
                break

            if not question:
                continue

            try:
                result = await agent.run(question)

                print("\nContractGuard:")
                print(result.output)
                print()

            except AgentRunError as exc:
                print(f"Request failed: {exc}")
                print()


def main() -> None:
    """Start the interactive ContractGuard application."""

    anyio.run(run_interactive_session)


if __name__ == "__main__":
    main()
