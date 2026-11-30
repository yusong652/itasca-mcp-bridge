"""The itasca.command wrapper refuses a FISH definition block left open.

Such a command leaves the engine at its interactive FISH prompt inside
the call, holding the GIL: every bridge thread stops until a person
completes the block in the console. The wrapper is the one place every
path crosses (execute_code, execute_task, an expanded `program call`, a
client posting to the HTTP API directly), so the check lives there and
the engine never sees the command.
"""

from __future__ import annotations

import pytest

from itasca_mcp_bridge.signals.interrupt import (
    register_interrupt_callback,
    unregister_interrupt_callback,
)


class FakeItasca:
    def __init__(self):
        self.commands = []

    def set_callback(self, name, position):
        pass

    def remove_callback(self, name, position):
        pass

    def command(self, cmd):
        self.commands.append(cmd)


@pytest.fixture
def engine():
    fake = FakeItasca()
    assert register_interrupt_callback(fake) is True
    try:
        yield fake
    finally:
        unregister_interrupt_callback(fake)


@pytest.mark.parametrize(
    "command, opening",
    [
        ("fish define foo", "fish define foo"),
        ("FISH DEF foo", "FISH DEF foo"),
        ("fish operator par_op(a)", "fish operator par_op(a)"),
        ("define legacy_fn", "define legacy_fn"),
        # Closed control blocks inside the body do not close the definition.
        ("fish define foo\n    loop i (1, 3)\n    endloop\n", "fish define foo"),
        # Reached through a multi-line string nothing split beforehand.
        ("model new\nfish define foo\n    foo = 1\n", "fish define foo"),
    ],
)
def test_open_definition_block_raises_before_the_engine(engine, command, opening):
    with pytest.raises(ValueError) as excinfo:
        engine.command(command)
    assert f"'{opening}' opens a FISH definition block" in str(excinfo.value)
    assert engine.commands == []


@pytest.mark.parametrize(
    "command",
    [
        "fish define foo\n    foo = 1\nend",
        "define legacy_fn\n    legacy_fn = 1\nEnd ; done",
        "model new\nfish define foo\n    foo = 1\nend\nmodel cycle 10",
        # Keywords of other commands that begin like `define`.
        "contact cmat default model linear method ...\n    deformability emod 1e8 kratio 2.0",
        "default 1 2",
        "def-fac 2",
    ],
)
def test_other_commands_reach_the_engine_unchanged(engine, command):
    engine.command(command)
    assert engine.commands == [command]


def test_open_block_in_a_called_data_file_names_the_file(engine, tmp_path, monkeypatch):
    (tmp_path / "broken.p3dat").write_text("model new\nfish define foo\n    foo = 1\n")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError) as excinfo:
        engine.command("program call 'broken.p3dat'")
    assert engine.commands == ["model new"]
    assert "broken.p3dat" in str(excinfo.value)
