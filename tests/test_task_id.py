"""Tests for who names a task: the bridge assigns the task ID.

A client used to have to send one with execute_task. It still may, so
that clients written for that contract keep working, but an ID already in
use is refused: registering it again would replace the earlier task's
record and truncate its log.
"""

from __future__ import annotations

import re
from concurrent.futures import Future
from types import SimpleNamespace

import pytest

from itasca_mcp_bridge.execution.script import ScriptRunner
from itasca_mcp_bridge.handlers.tasks import handle_execute_task
from itasca_mcp_bridge.tasks.manager import TaskManager
from itasca_mcp_bridge.utils import path_utils


class _QueueOnly:
    """A main-thread executor that queues and never runs."""

    def submit(self, func, *args, **kwargs):
        return Future()


@pytest.fixture
def ctx(tmp_path):
    saved_root = path_utils._bridge_root
    path_utils.set_bridge_root(str(tmp_path))
    try:
        manager = TaskManager()
        runner = ScriptRunner(main_executor=_QueueOnly(), task_manager=manager)
        yield SimpleNamespace(script_runner=runner, task_manager=manager)
    finally:
        path_utils._bridge_root = saved_root


@pytest.fixture
def script(tmp_path):
    path = tmp_path / "s.py"
    path.write_text("print('hi')\n")
    return str(path)


def test_bridge_assigns_the_id_when_the_request_has_none(ctx, script):
    first = handle_execute_task(ctx, {"script_path": script, "description": "probe"})
    second = handle_execute_task(ctx, {"script_path": script, "description": "probe"})

    assert first["status"] == "pending"
    task_id = first["data"]["task_id"]
    assert re.fullmatch(r"[0-9a-f]{6}", task_id)
    assert task_id != second["data"]["task_id"]
    assert set(ctx.task_manager.tasks) == {task_id, second["data"]["task_id"]}


def test_id_sent_by_the_client_is_kept(ctx, script):
    response = handle_execute_task(ctx, {"script_path": script, "task_id": "abc123"})

    assert response["status"] == "pending"
    assert response["data"]["task_id"] == "abc123"
    assert "abc123" in ctx.task_manager.tasks


def test_id_already_in_use_is_refused_and_its_task_left_alone(ctx, script):
    handle_execute_task(ctx, {"script_path": script, "task_id": "abc123"})
    task = ctx.task_manager.tasks["abc123"]
    task.output_buffer.write("cycle 1000\n")
    task.output_buffer.flush()

    response = handle_execute_task(ctx, {"script_path": script, "task_id": "abc123"})

    assert response["status"] == "error"
    assert "abc123" in response["message"]
    assert ctx.task_manager.tasks["abc123"] is task
    assert ctx.task_manager.get_task_status("abc123")["data"]["output"] == "cycle 1000"
