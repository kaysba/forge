import pytest

from forge.console.commands import dispatch
from forge.core.orchestrator import Orchestrator
from forge.core.session import Session


@pytest.fixture
def env():
    return Session(), Orchestrator()


def run(env, line):
    return dispatch(env[0], env[1], line)


def test_show_modules(env):
    out, _ = run(env, "show modules")
    assert any(line.startswith("recon/echo") for line in out.splitlines())


def test_use(env):
    out, _ = run(env, "use recon/echo")
    assert env[0].current_key == "recon/echo"
    assert out.startswith("[*]")


def test_use_unknown(env):
    out, exit_ = run(env, "use nope/nope")
    assert out.startswith("[!]")
    assert "'" not in out.split("]", 1)[1][:2]
    assert not exit_


def test_set_option(env):
    out, _ = run(env, "set note coucou")
    assert out.startswith("[!]")
    run(env, "use recon/echo")
    run(env, "set note coucou")
    assert env[0].current.get("note") == "coucou"


def test_set_targets_and_show(env):
    run(env, "set target 127.0.0.1,10.0.0.1:8080")
    assert len(env[0].targets) == 2
    out, _ = run(env, "show targets")
    assert "127.0.0.1" in out and "10.0.0.1:8080" in out


def test_run(env):
    out, _ = run(env, "run")
    assert out.startswith("[!]")
    run(env, "set target 127.0.0.1")
    run(env, "use recon/echo")
    out, _ = run(env, "run")
    assert "[+]" in out and "recon/echo" in out and "127.0.0.1" in out
    assert "1 résultat(s)" in out


def test_unset(env):
    run(env, "use recon/echo")
    run(env, "set note x")
    run(env, "unset note")
    assert env[0].current.get("note") == "hello"


def test_exit(env):
    assert run(env, "exit") == ("[*] bye", True)
    assert run(env, "QUIT")[1] is True


def test_empty_and_unknown(env):
    assert run(env, "   ") == ("", False)
    out, exit_ = run(env, "foo")
    assert out.startswith("[!] commande inconnue")
    assert not exit_


def test_shlex(env):
    run(env, "use recon/echo")
    run(env, 'set note "deux mots"')
    assert env[0].current.get("note") == "deux mots"


def test_show_options_and_info(env):
    assert run(env, "show options")[0].startswith("[!]")
    run(env, "use recon/echo")
    out, _ = run(env, "show options")
    assert "note" in out and "targets:" in out
    assert "recon/echo" in run(env, "show info")[0]
    assert run(env, "show")[0].startswith("[!] usage")
