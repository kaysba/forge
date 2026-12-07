"""Boucle interactive fine autour de dispatch()."""

from __future__ import annotations

from forge.console.commands import dispatch
from forge.core.orchestrator import Orchestrator
from forge.core.session import Session

BANNER = "forge - usage lab/CTF uniquement. Tape 'help'."


def run_repl(session: Session | None = None, orch: Orchestrator | None = None) -> None:
    session = session or Session()
    orch = orch or Orchestrator()
    print(BANNER)
    while True:
        prompt = (
            f"forge ({session.current_key})> " if session.current_key else "forge> "
        )
        try:
            line = input(prompt)
        except (EOFError, KeyboardInterrupt):
            print()
            break
        output, should_exit = dispatch(session, orch, line)
        if output:
            print(output)
        if should_exit:
            break
