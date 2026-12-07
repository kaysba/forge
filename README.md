# Forge

Framework offensif modulaire en Python, type mini-Metasploit. **Usage lab/CTF uniquement** : cible exclusivement des systèmes dont l'exploitation est explicitement autorisée (appli vulnérable perso, box TryHackMe/HTB).

## Architecture (en construction)

- `forge/core/` — `BaseModule` (ABC), loader de plugins, session, orchestrateur asyncio.
- `forge/console/` — console interactive (REPL) `forge>` : `use` / `set` / `run` / `show`.
- `forge/modules/` — modules `recon` / `exploit` / `post`.

## Dév

    pip install -e ".[dev]"
    ruff check .
    pytest
