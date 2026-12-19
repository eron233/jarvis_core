import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier

from main import SystemLoopConfig, bootstrap_runtime


def boot(base):
    paths = {f"{k}_storage_path": base / f"{k}.json" for k in (
        "queue", "semantic", "procedural", "goal", "cognitive_evolution", "audit",
    )}
    iris, _ = bootstrap_runtime(config=SystemLoopConfig(
        **paths, device_registry_path=base / "device.json",
        self_defense_report_path=base / "defense.json",
    ))
    return iris


def child(base, mode):
    iris = boot(base)
    for name in ("runtime", "study"):
        iris.enqueue_task(dict(task_id=name, worker=name, domain=name,
                               goal="Diagnóstico de recuperação", impact=1, urgency=1))
    if mode == "durante_execucao":
        barrier = Barrier(2)
        def interrupt(_):
            barrier.wait(timeout=3)
            os._exit(31)
        for name in ("runtime", "study"):
            iris.workers[name].handle = interrupt
    else:
        def interrupt(_):
            os._exit(32)
        iris.task_queue.replace = interrupt
    iris.run_parallel_read_only_cycle()
    raise AssertionError("interrupção não ocorreu")


def pending(iris):
    return sorted(t["task_id"] for t in iris.task_queue.snapshot_items())


def completed(iris):
    entries = iris.memory["semantic"].entries
    return sorted(e["metadata"]["task_id"] for e in entries
                  if e.get("metadata", {}).get("task_id") in {"runtime", "study"}
                  and e["metadata"].get("dispatch_status") == "executed")


def main():
    for mode, code in (("durante_execucao", 31), ("antes_de_gravar_fila", 32)):
        with TemporaryDirectory() as temp:
            base = Path(temp)
            result = subprocess.run([sys.executable, __file__, str(base), mode], timeout=15)
            assert result.returncode == code, (mode, result.returncode)
            reboot = boot(base)
            pendentes, antes = pending(reboot), completed(reboot)
            assert pendentes == ["runtime", "study"], (mode, pendentes)
            batch = reboot.run_parallel_read_only_cycle()
            if mode == "durante_execucao":
                assert len(batch["results"]) == 2 and not batch["recovered_task_ids"], batch
            else:
                assert batch["results"] == [] and sorted(batch["recovered_task_ids"]) == pendentes, batch
            assert pending(reboot) == []
            depois = completed(boot(base))
            assert depois == ["runtime", "study"], (mode, depois)
            print(json.dumps(dict(caso=mode, pendentes_ao_reabrir=pendentes,
                                  resultados_antes_da_retomada=antes, resultados_depois=depois,
                                  sem_duplicatas=len(set(depois)) == len(depois)),
                             ensure_ascii=False), flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        child(Path(sys.argv[1]), sys.argv[2])
    else:
        main()
