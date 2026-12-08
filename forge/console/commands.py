"""Dispatch des commandes de la console (pur, sans I/O interactive)."""

from __future__ import annotations

import shlex
from collections.abc import Callable

from forge.core.orchestrator import Orchestrator
from forge.core.session import Session
from forge.core.types import Result, Status, Target

Handler = Callable[[Session, Orchestrator, list[str]], str]

_NO_MODULE = "[!] aucun module sélectionné"


def _fmt_target(t: Target) -> str:
    return f"{t.host}:{t.port}" if t.port is not None else t.host


def _cmd_help(session: Session, orch: Orchestrator, args: list[str]) -> str:
    width = max(len(name) for name in HELP)
    lines = ["Commandes :"]
    lines += [f"  {name.ljust(width)}  {desc}" for name, desc in HELP.items()]
    lines += [
        "",
        "Pour démarrer :",
        "  show modules           voir les modules disponibles",
        "  use recon/tcp_scan     en choisir un",
        "  show options           voir ses options",
        "  set target 127.0.0.1   définir la ou les cibles",
        "  run                    lancer",
    ]
    return "\n".join(lines)


def _cmd_use(session: Session, orch: Orchestrator, args: list[str]) -> str:
    if not args:
        return "[!] usage: use <category/name>"
    session.use(args[0])
    return f"[*] module sélectionné: {args[0]}"


def _cmd_back(session: Session, orch: Orchestrator, args: list[str]) -> str:
    session.back()
    return "[*] module désélectionné"


def _cmd_set(session: Session, orch: Orchestrator, args: list[str]) -> str:
    if len(args) < 2:
        return "[!] usage: set <nom> <valeur>"
    name, value = args[0], " ".join(args[1:])
    session.set(name, value)
    return f"[*] {name} => {value}"


def _cmd_unset(session: Session, orch: Orchestrator, args: list[str]) -> str:
    if not args:
        return "[!] usage: unset <nom>"
    session.unset(args[0])
    return f"[*] {args[0]} réinitialisé"


def _show_modules(session: Session) -> str:
    registry = session.loader.registry
    keys = sorted(registry)
    if keys:
        width = max(len(k) for k in keys)
        lines = [f"{k.ljust(width)}  {registry[k].info.description}" for k in keys]
    else:
        lines = ["(aucun module)"]
    errors = session.loader.errors
    if errors:
        lines.append("[!] erreurs de chargement:")
        lines.extend(f"  {name}" for name, _ in errors)
    return "\n".join(lines)


def _show_options(session: Session) -> str:
    if session.current is None:
        return _NO_MODULE
    rows = [("name", "valeur", "required", "description")]
    for name, val, required, desc in session.current.options_view():
        rows.append((name, str(val), "yes" if required else "no", desc))
    widths = [max(len(r[i]) for r in rows) for i in range(3)]
    lines = [
        "  ".join(r[i].ljust(widths[i]) for i in range(3)) + "  " + r[3] for r in rows
    ]
    targets = ", ".join(_fmt_target(t) for t in session.targets) or "(aucune)"
    lines.append(f"targets: {targets}")
    return "\n".join(lines)


def _show_info(session: Session) -> str:
    if session.current is None:
        return _NO_MODULE
    info = session.current.info
    return "\n".join(
        [
            f"nom: {info.name}",
            f"catégorie: {info.category}",
            f"description: {info.description}",
            f"auteurs: {', '.join(info.authors)}",
            f"clé: {session.current.key}",
        ]
    )


def _show_targets(session: Session) -> str:
    if not session.targets:
        return "(aucune cible)"
    return "\n".join(_fmt_target(t) for t in session.targets)


def _cmd_show(session: Session, orch: Orchestrator, args: list[str]) -> str:
    what = args[0].lower() if args else ""
    if what == "modules":
        return _show_modules(session)
    if what == "options":
        return _show_options(session)
    if what == "info":
        return _show_info(session)
    if what == "targets":
        return _show_targets(session)
    return "[!] usage: show modules|options|info|targets"


def _fmt_result(r: Result) -> str:
    if r.ok:
        prefix = "[+]"
    elif r.status is Status.FAILURE:
        prefix = "[-]"
    else:
        prefix = "[!]"
    return f"{prefix} {r.module}  {_fmt_target(r.target)}  {r.status.name}  {r.message}"


def _cmd_run(session: Session, orch: Orchestrator, args: list[str]) -> str:
    module, targets = session.prepare()
    results = orch.run_sync(module, targets)
    lines = [_fmt_result(r) for r in results]
    lines.append(f"[*] {len(results)} résultat(s)")
    return "\n".join(lines)


def _cmd_exit(session: Session, orch: Orchestrator, args: list[str]) -> str:
    return "[*] bye"


HELP: dict[str, str] = {
    "use": "sélectionne un module : use <category/name>",
    "show": "affiche : show modules|options|info|targets",
    "set": "règle une option ou les cibles : set <nom> <valeur>",
    "unset": "remet une option par défaut / vide les cibles : unset <nom>",
    "run": "exécute le module courant sur les cibles",
    "back": "désélectionne le module courant",
    "help": "affiche cette aide",
    "exit": "quitte la console (alias: quit)",
}

HANDLERS: dict[str, Handler] = {
    "help": _cmd_help,
    "use": _cmd_use,
    "back": _cmd_back,
    "set": _cmd_set,
    "unset": _cmd_unset,
    "show": _cmd_show,
    "run": _cmd_run,
    "exit": _cmd_exit,
    "quit": _cmd_exit,
}


def dispatch(session: Session, orch: Orchestrator, line: str) -> tuple[str, bool]:
    """Exécute une ligne de commande ; renvoie (sortie, should_exit)."""
    try:
        tokens = shlex.split(line)
    except ValueError as exc:
        return f"[!] {exc}", False
    if not tokens:
        return "", False
    cmd, args = tokens[0].lower(), tokens[1:]
    handler = HANDLERS.get(cmd)
    if handler is None:
        return f"[!] commande inconnue: {cmd} (tape 'help')", False
    try:
        output = handler(session, orch, args)
    except KeyError as exc:
        msg = exc.args[0] if exc.args else exc
        return f"[!] {msg}", False
    except (ValueError, RuntimeError) as exc:
        return f"[!] {exc}", False
    return output, cmd in ("exit", "quit")
