"""Scan de ports TCP connect (asyncio.open_connection, stdlib pure)."""

from __future__ import annotations

import asyncio

from forge.core.module import BaseModule, ModuleInfo, Option
from forge.core.types import Result, Status, Target


def parse_ports(spec: str) -> list[int]:
    """Parse "22,80,1000-1010" en liste triee et dedoublonnee de ports."""
    fragments = [f for f in spec.replace(",", " ").split() if f]
    if not fragments:
        raise ValueError("spec de ports vide")

    def _port(text: str, fragment: str) -> int:
        try:
            value = int(text)
        except ValueError:
            raise ValueError(f"port invalide: {fragment!r}") from None
        if not 1 <= value <= 65535:
            raise ValueError(f"port hors limites (1-65535): {fragment!r}")
        return value

    ports: set[int] = set()
    for fragment in fragments:
        if "-" in fragment:
            left, _, right = fragment.partition("-")
            start, end = _port(left, fragment), _port(right, fragment)
            if end < start:
                raise ValueError(f"plage inversee: {fragment!r}")
            ports.update(range(start, end + 1))
        else:
            ports.add(_port(fragment, fragment))
    return sorted(ports)


class TcpScanModule(BaseModule):
    info = ModuleInfo(
        name="tcp_scan",
        category="recon",
        description="Scan de ports TCP (connect) sur une cible.",
        authors=["forge"],
    )
    options = [
        Option(
            name="ports",
            required=False,
            default="22,80,443,8080",
            type=str,
            description="Ports : liste et/ou plages, ex 1-1024,8080",
        ),
        Option(
            name="timeout",
            required=False,
            default="1.0",
            type=str,
            description="Timeout de connexion par port (secondes)",
        ),
        Option(
            name="concurrency",
            required=False,
            default=100,
            type=int,
            description="Connexions simultanées max par cible",
        ),
    ]

    async def run(self, target: Target) -> Result:
        try:
            if target.port is not None:
                ports = [target.port]
            else:
                ports = parse_ports(str(self.get("ports")))
            timeout = float(self.get("timeout"))
            concurrency = max(1, int(self.get("concurrency")))
        except (ValueError, TypeError) as exc:
            return Result(
                target=target,
                status=Status.ERROR,
                module=self.key,
                data={},
                message=f"options invalides: {exc}",
            )

        sem = asyncio.Semaphore(concurrency)

        async def probe(port: int) -> str:
            async with sem:
                try:
                    _, writer = await asyncio.wait_for(
                        asyncio.open_connection(target.host, port), timeout
                    )
                except ConnectionRefusedError:
                    return "closed"
                except TimeoutError:
                    return "filtered"
                except OSError:
                    return "closed"
                except Exception:
                    return "closed"
                try:
                    writer.close()
                    await writer.wait_closed()
                except Exception:
                    pass
                return "open"

        states = await asyncio.gather(*(probe(p) for p in ports))
        open_ports = sorted(p for p, s in zip(ports, states, strict=True) if s == "open")
        message = (
            f"{len(open_ports)} port(s) ouvert(s): {open_ports}"
            if open_ports
            else "aucun port ouvert"
        )
        return Result(
            target=target,
            status=Status.SUCCESS,
            module=self.key,
            data={
                "open": open_ports,
                "ports_scanned": len(ports),
                "closed": states.count("closed"),
                "filtered": states.count("filtered"),
            },
            message=message,
        )
