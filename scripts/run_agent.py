"""Pass a question on the command line or omit it for an interactive session."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

load_dotenv()

from agent.graph import ask


def print_result(result: dict):
    print("\n" + "=" * 60)
    print(f"Question: {result['question']}")
    print("-" * 60)

    if result["success"]:
        print(f"\nSQL Generated:\n{result['sql']}")
        print("-" * 60)
        print(f"\nAnswer:\n{result['answer']}")
    else:
        print(f"\nFailed: {result['answer']}")

    if result["retry_count"] > 0:
        print(f"\n(Retries used: {result['retry_count']})")

    print("=" * 60)


def interactive_mode():
    print("\n" + "=" * 60)
    print("  NovaMart AI Data Analyst Agent")
    print("  Ask business questions about NovaMart's e-commerce data.")
    print("  Type 'quit' or 'exit' to stop.")
    print("=" * 60)

    while True:
        print()
        question = input("Your question: ").strip()

        if not question:
            continue
        if question.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break

        result = ask(question)
        print_result(result)


def single_question(question: str):
    result = ask(question)
    print_result(result)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
        single_question(question)
    else:
        interactive_mode()
