from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from main import SystemLoopConfig, bootstrap_runtime


class ParallelReadOnlyCycleTests(unittest.TestCase):
    def test_distinct_workers_execute_once_in_the_same_cycle(self):
        with TemporaryDirectory() as folder:
            base = Path(folder)
            paths = {f"{k}_storage_path": base / f"{k}.json" for k in (
                "queue", "semantic", "procedural", "goal",
                "cognitive_evolution", "audit",
            )}
            iris, _ = bootstrap_runtime(config=SystemLoopConfig(
                **paths, device_registry_path=base / "device.json",
                self_defense_report_path=base / "defense.json",
            ))
            rendezvous = Barrier(2)
            calls = []
            for worker_id in ("runtime", "study"):
                worker = iris.workers[worker_id]
                original = worker.handle

                def handle(task, original=original):
                    rendezvous.wait(timeout=2)
                    calls.append(task["task_id"])
                    return original(task)

                worker.handle = handle
                iris.enqueue_task(dict(task_id=worker_id, domain=worker_id,
                                       worker=worker_id, goal="QA da Íris",
                                       impact=1, urgency=1))
            iris.enqueue_task(dict(task_id="bloqueada", domain="study",
                                   worker="study", goal="QA bloqueada",
                                   impact=9, urgency=9, requires_supervision=True,
                                   approved=False))
            self.assertTrue(hasattr(iris, "run_parallel_read_only_cycle"))
            batch = iris.run_parallel_read_only_cycle()
            self.assertCountEqual(calls, ["runtime", "study"])
            self.assertEqual([r["status"] for r in batch["results"]], ["executed", "executed"])
            self.assertEqual([t["task_id"] for t in iris.task_queue.snapshot_items()], ["bloqueada"])
            restarted, _ = bootstrap_runtime(config=SystemLoopConfig(
                **paths, device_registry_path=base / "device.json",
                self_defense_report_path=base / "defense.json",
            ))
            self.assertEqual([t["task_id"] for t in restarted.task_queue.snapshot_items()], ["bloqueada"])
