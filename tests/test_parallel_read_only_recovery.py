import json
import os
from pathlib import Path
import subprocess
import sys
import unittest


class ParallelReadOnlyRecoveryTests(unittest.TestCase):
    def test_hard_exit_during_and_after_work(self):
        root = Path(__file__).resolve().parents[1]
        probe = root / "tests" / "fixtures" / "parallel_read_only_crash_probe.py"
        run = subprocess.run(
            [sys.executable, str(probe)], cwd=root, env={**os.environ, "PYTHONPATH": str(root)},
            capture_output=True, text=True, timeout=40, check=True,
        )
        rows = [json.loads(line) for line in run.stdout.splitlines()]
        self.assertEqual([r["caso"] for r in rows], ["durante_execucao", "antes_de_gravar_fila"])
        self.assertTrue(all(r["sem_duplicatas"] for r in rows))
