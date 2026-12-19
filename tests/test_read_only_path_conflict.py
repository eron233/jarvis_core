from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from main import SystemLoopConfig, bootstrap_runtime


class TaskPathConflictTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory(prefix="iris-path-proof-")
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name)
        self.workspace = root / "project"
        self.workspace.mkdir()
        paths = {f"{k}_storage_path": root / f"{k}.json" for k in (
            "queue", "semantic", "procedural", "goal", "cognitive_evolution", "audit"
        )}
        self.iris, _ = bootstrap_runtime(config=SystemLoopConfig(
            **paths, device_registry_path=root / "device.json",
            self_defense_report_path=root / "defense.json",
        ))

    def enqueue(self, worker, path, impact=1):
        self.iris.enqueue_task(dict(task_id=worker, worker=worker, domain=worker,
                                    goal="Prova de escopo", impact=impact, urgency=1,
                                    resource_paths=[path]))

    def test_same_path_waits_and_then_runs(self):
        self.enqueue("runtime", "arte/modelo.json", impact=3)
        self.enqueue("study", "arte/./modelo.json")
        batch = self.iris.run_parallel_read_only_cycle(workspace_root=self.workspace)
        self.assertEqual([r["worker"] for r in batch["results"]], ["runtime"])
        self.assertEqual(batch["deferred_resources"], {"study": "resource_conflict"})
        self.assertEqual([r["worker"] for r in self.iris.run_parallel_read_only_cycle(
            workspace_root=self.workspace)["results"]], ["study"])

    def test_distinct_paths_reach_work_together(self):
        meet = Barrier(2)
        for worker, path in (("runtime", "arte/a.json"), ("study", "arte/b.json")):
            self.enqueue(worker, path)
            target = self.iris.workers[worker]
            original = target.handle
            def handle(task, original=original):
                meet.wait(timeout=2)
                return original(task)
            target.handle = handle
        batch = self.iris.run_parallel_read_only_cycle(workspace_root=self.workspace)
        self.assertEqual([r["status"] for r in batch["results"]], ["executed", "executed"])
        self.assertEqual(batch["deferred_resources"], {})

    def test_parent_overlap_and_outside_scope_fail_closed(self):
        self.enqueue("runtime", "arte", impact=3)
        self.enqueue("study", "arte/modelo.json")
        batch = self.iris.run_parallel_read_only_cycle(workspace_root=self.workspace)
        self.assertEqual(batch["deferred_resources"], {"study": "resource_conflict"})
        self.iris.task_queue.replace([])
        self.enqueue("runtime", "../externo.json")
        batch = self.iris.run_parallel_read_only_cycle(workspace_root=self.workspace)
        self.assertEqual(batch["results"], [])
        self.assertEqual(batch["deferred_resources"], {"runtime": "invalid_resource_scope"})
        self.assertEqual(batch["pending_count"], 1)
