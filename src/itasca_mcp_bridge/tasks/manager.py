"""
Task Manager - Registry, lifecycle, and persistence for long-running tasks.

Provides the TaskManager class that acts as a registry for all tracked tasks,
with disk persistence in a flat layout.

Persistence layout:
    .itasca-mcp-bridge/tasks.json
    .itasca-mcp-bridge/logs/task_{id}.log

Python 3.6 compatible implementation.
"""

import json
import os
import uuid
import logging
from typing import Any, Dict, List, Optional

from .task import ScriptTask
from ..utils import path_utils

# Module logger
logger = logging.getLogger("itasca-mcp-bridge")

# Error reported for a task restored from disk in a non-terminal state.
UNFINISHED_TASK_ERROR = "The bridge stopped before this task finished"


class TaskManager:
    """
    Manage long-running task tracking, status queries, and disk persistence.

    Tasks are represented as ScriptTask objects for Python script execution.
    Task history is persisted to disk for crash recovery.
    """

    def __init__(self, on_task_terminal=None):
        # type: (Any) -> None
        """Initialize task manager, load historical tasks from disk.

        Args:
            on_task_terminal: Optional callback(task_id, status) invoked
                when a task reaches a terminal state (completed/failed/interrupted).
        """
        self.tasks = {}  # type: Dict[str, ScriptTask]
        self.on_task_terminal = on_task_terminal

        # Ensure persistence directories exist (anchored to the frozen bridge
        # root so a later task os.chdir() cannot redirect them).
        for d in (path_utils.data_dir(), path_utils.logs_dir()):
            if not os.path.exists(d):
                os.makedirs(d)

        self._load_historical_tasks()
        logger.info("TaskManager initialized")

    # ── Task lifecycle ──────────────────────────────────────────

    def create_script_task(self, future, script_name, entry_script, output_buffer=None, description=None, task_id=None,
                           submit_time=None):
        # type: (Any, str, str, Any, Optional[str], Optional[str], Optional[float]) -> str
        """Register a new long-running Python script task.

        Returns:
            str: Unique task ID for tracking
        """
        if task_id is None:
            task_id = uuid.uuid4().hex[:8]
        task = ScriptTask(
            task_id, future, script_name, entry_script,
            output_buffer, description, on_status_change=self._on_task_status_change,
            submit_time=submit_time,
        )
        self.tasks[task_id] = task
        # The main thread can pick the script up, and even finish it, before
        # this registration; the runner then found no task to stamp. Such a
        # script started within the instant since it was submitted.
        if future.running() or (future.done() and not future.cancelled()):
            task.mark_running(task.submit_time)
        self._save_tasks()
        return task_id

    def has_running_tasks(self):
        # type: () -> bool
        """Check if any task is currently running."""
        for task in self.tasks.values():
            self._refresh_runtime_status(task)
            if task.status == "running":
                return True
        return False

    def get_task_status(self, task_id, skip_newest=0, limit=64, filter_text=None):
        # type: (str, int, int, Optional[str]) -> Dict[str, Any]
        """Query task status (non-blocking) with paginated output."""
        task = self.tasks.get(task_id)
        if not task:
            return {
                "status": "not_found",
                "message": "Task ID not found: {}".format(task_id),
                "data": None
            }
        self._refresh_runtime_status(task)
        return task.get_status_response(
            skip_newest=skip_newest, limit=limit, filter_text=filter_text
        )

    def list_all_tasks(self, offset=0, limit=None):
        # type: (int, Optional[int]) -> Dict[str, Any]
        """List tracked tasks with pagination."""
        for task in self.tasks.values():
            self._refresh_runtime_status(task)

        # Newest submission first: a queued task has no start_time yet.
        sorted_tasks = sorted(self.tasks.values(), key=lambda t: t.submit_time or 0.0, reverse=True)

        total_count = len(sorted_tasks)
        end_idx = offset + limit if limit else total_count
        paginated_tasks = sorted_tasks[offset:end_idx]
        tasks_info = [task.get_task_info() for task in paginated_tasks]

        message = "Found {} tracked task(s) (showing {} of {})".format(
            total_count, len(tasks_info), total_count
        )

        return {
            "status": "success",
            "message": message,
            "data": tasks_info,
            "pagination": {
                "total_count": total_count,
                "displayed_count": len(tasks_info),
                "offset": offset,
                "limit": limit,
                "has_more": end_idx < total_count
            }
        }

    def _refresh_runtime_status(self, task):
        # type: (ScriptTask) -> None
        """Promote pending task to running when Future already started.

        Race condition scenario:
        - main thread starts executing a submitted future
        - ScriptTask has not yet observed running state
        - status remains pending even though output is already produced
        """
        if task.status != "pending":
            return
        future = getattr(task, "future", None)
        if future is None:
            return
        try:
            if future.running():
                if task.mark_running() and task.on_status_change:
                    task.on_status_change(task)
        except Exception:
            # Best-effort status refresh; ignore transient future state errors.
            return

    def clear_all_tasks(self):
        # type: () -> int
        """Clear all tasks from memory and disk. Returns count cleared."""
        cleared_count = len(self.tasks)

        # Release any open log file handles before removing files; on Windows
        # os.remove() fails if a file is still held open by this process.
        for task in self.tasks.values():
            buf = getattr(task, "output_buffer", None)
            if buf is not None:
                try:
                    buf.close()
                except Exception:
                    pass

        self.tasks.clear()

        # Remove tasks.json
        tasks_filename = path_utils.tasks_file()
        if os.path.exists(tasks_filename):
            try:
                os.remove(tasks_filename)
            except Exception as e:
                logger.error("Failed to remove tasks file: {}".format(e))

        # Remove all log files
        logs_dir = path_utils.logs_dir()
        if os.path.exists(logs_dir):
            for name in os.listdir(logs_dir):
                path = os.path.join(logs_dir, name)
                try:
                    os.remove(path)
                except Exception:
                    pass

        logger.info("Cleared all %d task(s)", cleared_count)
        return cleared_count

    # ── Persistence ─────────────────────────────────────────────

    def _on_task_status_change(self, task):
        # type: (ScriptTask) -> None
        """Callback invoked when a task's status changes."""
        logger.debug("Task {} status changed to: {}".format(task.task_id, task.status))
        self._save_tasks()

        # Notify server to broadcast terminal state to connected clients
        if task.status in ("completed", "failed", "interrupted") and self.on_task_terminal:
            try:
                self.on_task_terminal(task.task_id, task.status)
            except Exception as e:
                logger.warning("Failed to broadcast task status: {}".format(e))

    def _save_tasks(self):
        # type: () -> None
        """Save all tasks to disk."""
        try:
            tasks_data = [self._serialize_task(task) for task in self.tasks.values()]
            self._save_file(tasks_data)
        except Exception as e:
            logger.error("Failed to save tasks: {}".format(e))

    def _load_historical_tasks(self):
        # type: () -> None
        """Load historical tasks from disk on startup."""
        try:
            all_data = self._load_file()
            for task_data in all_data:
                task = self._restore_task(task_data)
                if task:
                    self.tasks[task.task_id] = task
            logger.info("Loaded %d historical task(s)", len(all_data))
        except Exception as e:
            logger.error("Failed to load historical tasks: {}".format(e))

    @staticmethod
    def _serialize_task(task):
        # type: (ScriptTask) -> Dict[str, Any]
        """Serialize a ScriptTask to JSON-compatible dict."""
        return {
            "task_id": task.task_id,
            "task_type": "script",
            "description": task.description,
            "status": task.status,
            "submit_time": task.submit_time,
            "start_time": task.start_time,
            "end_time": task.end_time,
            "script_name": task.script_name,
            "entry_script": task.entry_script,
            "log_path": task.log_path,
            "error": task.error,
        }

    @staticmethod
    def _restore_task(task_data):
        # type: (Dict[str, Any]) -> Optional[ScriptTask]
        """Restore a ScriptTask from persisted data.

        A task the previous process left unfinished is marked as failed: it
        has no Future here, so nothing would ever move it to a terminal
        state. That covers "pending" as well as "running", because a task
        that started running is still recorded as "pending" on disk until
        the next save.
        """
        try:
            if task_data.get("status") in ("pending", "running"):
                task_data["status"] = "failed"
                if not task_data.get("error"):
                    task_data["error"] = UNFINISHED_TASK_ERROR
                logger.warning(
                    "Marked unfinished task {} as failed (cannot resume)".format(
                        task_data.get("task_id")
                    )
                )
            return ScriptTask.from_persisted(task_data)
        except Exception as e:
            logger.error("Failed to restore task {}: {}".format(
                task_data.get("task_id"), e
            ))
            return None

    # ── Disk I/O helpers ────────────────────────────────────────

    @staticmethod
    def _save_file(tasks_data):
        # type: (List[Dict[str, Any]]) -> None
        """Atomically save tasks to .itasca-mcp-bridge/tasks.json."""
        tasks_filename = path_utils.tasks_file()
        temp = tasks_filename + ".tmp"
        try:
            with open(temp, 'w') as f:
                json.dump(tasks_data, f, indent=2)
            os.replace(temp, tasks_filename)
        except Exception as e:
            logger.error("Failed to save tasks file: {}".format(e))

    @staticmethod
    def _load_file():
        # type: () -> List[Dict[str, Any]]
        """Load tasks from .itasca-mcp-bridge/tasks.json."""
        tasks_filename = path_utils.tasks_file()
        if not os.path.exists(tasks_filename):
            return []
        try:
            with open(tasks_filename, 'r') as f:
                return json.load(f)
        except Exception as e:
            logger.error("Failed to load tasks file: {}".format(e))
            return []

