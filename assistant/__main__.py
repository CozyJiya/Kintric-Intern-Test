"""Command line.

  python -m assistant "When do I get my certificate?"   one question
  python -m assistant                                   interactive chat
  python -m assistant deadline --enrolled 2026-10-01    access & pace check

Add --offline to ignore any API key, --debug to see why it declined.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date

from .answer import CourseAssistant
from .deadline import plan
from .llm import describe, provider_from_env

DEADLINE_TIP = (
    "Tip: for your own dates run  python -m assistant deadline --enrolled YYYY-MM-DD"
)


def _print_answer(assistant: CourseAssistant, question: str, debug: bool) -> None:
    result = assistant.ask(question)
    print(result.text)
    if 5 in result.sections:
        print(DEADLINE_TIP)
    if debug:
        print(f"  [status={result.status} mode={result.mode} notes={result.notes}]")


def _ask_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m assistant", description="Course guide assistant")
    parser.add_argument("question", nargs="*", help="your question (omit for interactive mode)")
    parser.add_argument("--offline", action="store_true", help="ignore API keys, quote the guide")
    parser.add_argument("--debug", action="store_true", help="show status, mode and decline reasons")
    args = parser.parse_args(argv)

    provider = None if args.offline else provider_from_env()
    assistant = CourseAssistant(provider=provider)

    if args.question:
        _print_answer(assistant, " ".join(args.question), args.debug)
        return 0

    print(f"Data Literacy for Managers: course assistant  [{describe(provider)}]")
    print("Ask about deadlines, quizzes, certificates... Empty line or 'quit' to exit.\n")
    while True:
        try:
            question = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if question.lower() in {"", "quit", "exit", "q"}:
            return 0
        _print_answer(assistant, question, args.debug)
        print()


def _deadline_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m assistant deadline", description="Access deadline and pace check (§5)"
    )
    parser.add_argument("--enrolled", required=True, type=date.fromisoformat, help="YYYY-MM-DD")
    parser.add_argument("--today", type=date.fromisoformat, help="YYYY-MM-DD (default: today)")
    parser.add_argument("--modules-passed", type=int, default=0, help="quizzes passed so far (0-6)")
    parser.add_argument("--project-passed", action="store_true")
    parser.add_argument("--extension-used", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = plan(args.enrolled, args.today, args.modules_passed, args.project_passed, args.extension_used)
    except ValueError as exc:
        parser.error(str(exc))
    print(result.render())
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # so "§" prints on Windows consoles
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "deadline":
        return _deadline_main(argv[1:])
    return _ask_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
