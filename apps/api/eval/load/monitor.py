from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from pathlib import Path

import psutil

LT = Path(__file__).parent
out = Path(sys.argv[1])


def groups() -> dict[str, list[psutil.Process]]:
    pids = [int(x) for x in (LT / "pids").read_text().split()] if (LT / "pids").exists() else []
    named = {"fakes": pids[0:1], "api": pids[1:2], "worker": pids[2:3]}
    found: dict[str, list[psutil.Process]] = {k: [] for k in ("api", "worker", "fakes", "postgres", "redis", "loadgen")}
    for name, roots in named.items():
        for pid in roots:
            try:
                root = psutil.Process(pid)
                found[name] += [root, *root.children(recursive=True)]
            except psutil.Error:
                pass
    pg_pid = int((LT / "pgdata" / "postmaster.pid").read_text().split()[0])
    try:
        root = psutil.Process(pg_pid)
        found["postgres"] += [root, *root.children()]
    except psutil.Error:
        pass
    for proc in psutil.process_iter(["cmdline"]):
        line = " ".join(proc.info.get("cmdline") or [])
        if "redis-server" in line and "6390" in line:
            found["redis"].append(proc)
        elif "load.py" in line:
            # multiprocessing children do not carry the script name, so take the whole tree.
            found["loadgen"] += [proc, *proc.children(recursive=True)]
    return found


def scrape() -> dict:
    req = urllib.request.Request("http://127.0.0.1:8800/api/v1/metrics/prometheus",
                                 headers={"Authorization": "Bearer lt-metrics"})
    try:
        # The endpoint caps its own database probe at 2 s; a shorter wait here reads a busy server as silent.
        text = urllib.request.urlopen(req, timeout=4).read().decode()
    except Exception:  # noqa: BLE001 - a missed scrape is recorded as missing
        return {"scrape": "failed"}
    values = {}
    for name in ("event_loop_lag_seconds", "load_shed_share", "db_pool_saturation"):
        match = re.search(rf"^ops_{name}(?:{{[^}}]*}})? ([0-9.eE+-]+)", text, re.M)
        if match:
            values[name] = float(match.group(1))
    return values


cpus = psutil.cpu_count()
seen: dict[int, psutil.Process] = {}
psutil.cpu_percent(None)
with (out / "monitor.jsonl").open("a") as handle:
    while not (out / "stop").exists():
        found = groups()
        for procs in found.values():
            for p in procs:
                if p.pid not in seen:
                    seen[p.pid] = p
                    try:
                        p.cpu_percent(None)
                    except psutil.Error:
                        pass
        time.sleep(2)
        total = psutil.cpu_percent(None) * cpus
        sample = {"t": round(time.time(), 2), "total_cpu": round(total, 1)}
        accounted = 0.0
        for name, procs in found.items():
            cpu = 0.0
            for p in procs:
                try:
                    cpu += seen[p.pid].cpu_percent(None)
                except (psutil.Error, KeyError):
                    pass
            sample[f"{name}_cpu"] = round(cpu, 1)
            accounted += cpu
        sample["other_cpu"] = round(max(0.0, total - accounted), 1)
        vm, sw = psutil.virtual_memory(), psutil.swap_memory()
        sample["mem_available_gb"] = round(vm.available / 2**30, 2)
        sample["swap_used_gb"] = round(sw.used / 2**30, 2)
        sample |= scrape()
        handle.write(json.dumps(sample) + "\n")
        handle.flush()
