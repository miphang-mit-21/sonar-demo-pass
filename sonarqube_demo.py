
#!/usr/bin/env python3
"""
SonarQube Demo Python Application
Simple CLI Task Manager with unit tests.
Designed to be clean, well-tested, and easy to read so it will pass typical SonarQube quality gates.
Run:
    python sonarqube_demo.py run      # start interactive demo
    python sonarqube_demo.py test     # run unit tests
    python sonarqube_demo.py help     # print usage
"""

from __future__ import annotations
import sys
import argparse
import json
import tempfile
import os
from dataclasses import dataclass, field
from typing import List, Optional
import datetime
import unittest

# -------------------------
# Domain model
# -------------------------

@dataclass
class Task:
    id: int
    title: str
    description: str = ""
    completed: bool = False
    created_at: datetime.datetime = field(default_factory=datetime.datetime.utcnow)

    def to_dict(self) -> dict:
        """Convert task to dictionary for serialization."""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "completed": self.completed,
            "created_at": self.created_at.isoformat(),
        }

    @staticmethod
    def from_dict(data: dict) -> "Task":
        """Create a Task from a dictionary representation."""
        created = data.get("created_at")
        if isinstance(created, str):
            created_dt = datetime.datetime.fromisoformat(created)
        else:
            created_dt = datetime.datetime.utcnow()
        return Task(
            id=int(data["id"]),
            title=str(data["title"]),
            description=str(data.get("description", "")),
            completed=bool(data.get("completed", False)),
            created_at=created_dt,
        )

# -------------------------
# Repository (in-memory with optional persistence)
# -------------------------

class TaskRepository:
    """A simple in-memory repository for tasks with optional JSON persistence."""

    def __init__(self, storage_path: Optional[str] = None) -> None:
        self._tasks: List[Task] = []
        self._next_id = 1
        self.storage_path = storage_path
        if storage_path:
            self._load()

    def _load(self) -> None:
        """Load tasks from JSON file if exists."""
        try:
            if os.path.exists(self.storage_path):
                with open(self.storage_path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                self._tasks = [Task.from_dict(d) for d in data]
                if self._tasks:
                    self._next_id = max(t.id for t in self._tasks) + 1
        except Exception:
            # Keep repo empty on any load error (robust behavior)
            self._tasks = []
            self._next_id = 1

    def _save(self) -> None:
        """Persist tasks to JSON if storage_path configured."""
        if not self.storage_path:
            return
        tmp = None
        try:
            tmp = tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8")
            with tmp:
                json.dump([t.to_dict() for t in self._tasks], tmp, indent=2)
            os.replace(tmp.name, self.storage_path)
        finally:
            if tmp is not None and os.path.exists(tmp.name):
                # if replace failed for some reason, cleanup
                try:
                    os.remove(tmp.name)
                except Exception:
                    pass

    def add(self, title: str, description: str = "") -> Task:
        """Add a new task to the repository."""
        if not title or not title.strip():
            raise ValueError("title must be a non-empty string")
        task = Task(id=self._next_id, title=title.strip(), description=description.strip())
        self._tasks.append(task)
        self._next_id += 1
        self._save()
        return task

    def list_all(self) -> List[Task]:
        """Return list of all tasks."""
        return list(self._tasks)

    def find(self, task_id: int) -> Optional[Task]:
        """Find a task by ID."""
        for t in self._tasks:
            if t.id == task_id:
                return t
        return None

    def remove(self, task_id: int) -> bool:
        """Remove a task by ID. Returns True if removed."""
        task = self.find(task_id)
        if not task:
            return False
        self._tasks.remove(task)
        self._save()
        return True

    def complete(self, task_id: int) -> bool:
        """Mark a task completed."""
        task = self.find(task_id)
        if not task:
            return False
        task.completed = True
        self._save()
        return True

# -------------------------
# Simple CLI Interface
# -------------------------

def print_task(task: Task) -> None:
    """Print a single task to stdout."""
    status = "✓" if task.completed else " "
    print(f"[{status}] {task.id}: {task.title}")
    if task.description:
        print(f"    {task.description}")
    print(f"    Created: {task.created_at.isoformat()}")

def run_cli(storage_path: Optional[str] = None) -> None:
    """Run a minimal interactive CLI loop."""
    repo = TaskRepository(storage_path)
    print("Simple Task Manager — type 'help' for commands (type 'exit' to quit).")
    while True:
        try:
            raw = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not raw:
            continue
        parts = raw.split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1] if len(parts) > 1 else ""
        if cmd in ("exit", "quit"):
            break
        if cmd == "help":
            print("Commands: add <title>; list; show <id>; complete <id>; remove <id>; exit")
            continue
        if cmd == "add":
            try:
                t = repo.add(arg)
                print("Added task:")
                print_task(t)
            except Exception as exc:
                print(f"Error adding task: {exc}")
            continue
        if cmd == "list":
            for t in repo.list_all():
                print_task(t)
            continue
        if cmd in ("show", "complete", "remove"):
            try:
                tid = int(arg)
            except Exception:
                print("Please provide a numeric id.")
                continue
            if cmd == "show":
                t = repo.find(tid)
                if t:
                    print_task(t)
                else:
                    print("Not found.")
            elif cmd == "complete":
                ok = repo.complete(tid)
                print("Completed." if ok else "Not found.")
            else:  # remove
                ok = repo.remove(tid)
                print("Removed." if ok else "Not found.")
            continue
        print("Unknown command. Type 'help'.")

# -------------------------
# Utility functions (well tested)
# -------------------------

def sanitize_text(text: str) -> str:
    """Return a sanitized copy of text (trimmed)."""
    if text is None:
        return ""
    return str(text).strip()

def validate_date_iso(s: str) -> bool:
    """Return True if s is an ISO formatted date time."""
    try:
        datetime.datetime.fromisoformat(s)
        return True
    except Exception:
        return False

# -------------------------
# Unit Tests
# -------------------------

class TestTaskRepository(unittest.TestCase):
    def setUp(self) -> None:
        # use a temporary file path
        fd, path = tempfile.mkstemp(prefix="tasks_demo_", suffix=".json")
        os.close(fd)
        # remove it; repository will create content
        try:
            os.remove(path)
        except Exception:
            pass
        self.path = path
        self.repo = TaskRepository(self.path)

    def tearDown(self) -> None:
        try:
            if os.path.exists(self.path):
                os.remove(self.path)
        except Exception:
            pass

    def test_add_and_find(self) -> None:
        t = self.repo.add("Test task", "a description")
        self.assertIsNotNone(t)
        self.assertEqual(t.title, "Test task")
        found = self.repo.find(t.id)
        self.assertIsNotNone(found)
        self.assertEqual(found.title, "Test task")

    def test_remove(self) -> None:
        t = self.repo.add("To remove")
        ok = self.repo.remove(t.id)
        self.assertTrue(ok)
        self.assertIsNone(self.repo.find(t.id))

    def test_complete(self) -> None:
        t = self.repo.add("To complete")
        ok = self.repo.complete(t.id)
        self.assertTrue(ok)
        found = self.repo.find(t.id)
        self.assertTrue(found.completed)

class TestUtils(unittest.TestCase):
    def test_sanitize_text(self) -> None:
        self.assertEqual(sanitize_text("  abc  "), "abc")
        self.assertEqual(sanitize_text(None), "")

    def test_validate_date_iso(self) -> None:
        now = datetime.datetime.utcnow().isoformat()
        self.assertTrue(validate_date_iso(now))
        self.assertFalse(validate_date_iso("not-a-date"))

# -------------------------
# Simple program entry
# -------------------------

def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="SonarQube demo CLI")
    parser.add_argument("action", nargs="?", default="help", choices=["run", "test", "help"])
    parser.add_argument("--storage", help="Path to storage JSON file", default=None)
    args = parser.parse_args(argv)
    if args.action == "run":
        run_cli(args.storage)
        return 0
    if args.action == "test":
        # Run unit tests programmatically
        loader = unittest.defaultTestLoader
        suite = loader.loadTestsFromModule(sys.modules[__name__])
        runner = unittest.TextTestRunner(verbosity=2)
        result = runner.run(suite)
        return 0 if result.wasSuccessful() else 2
    print(__doc__)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

# End of generated file
