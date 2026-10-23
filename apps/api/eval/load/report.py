from __future__ import annotations

import json
import sys
from pathlib import Path


def pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    values = sorted(values)
    return round(values[min(len(values) - 1, int(q * len(values)))], 2)


def summarise(folder: Path) -> dict:
    window = json.loads((folder / "window.json").read_text())
    lo, hi = window["hold_start"], window["stop"]
    span = hi - lo
    events = []
    for path in sorted(folder.glob("events_*.jsonl")):
        events += [json.loads(line) for line in path.open()]
    held = [e for e in events if lo <= e["t"] <= hi]

    chats = [e for e in held if e["kind"] == "chat"]
    first = [e for e in chats if e.get("attempt") == 1]
    ok = [e for e in chats if e.get("status") == 200 and e.get("end") == "done"]
    ok_first = [e for e in ok if e.get("attempt") == 1]
    ok_retry = [e for e in ok if e.get("attempt") == 2]
    shed_first = [e for e in first if e.get("status") == 503]
    busy_final = [e for e in chats if e.get("attempt") == 2 and e.get("status") == 503]
    limited = [e for e in chats if e.get("status") == 429]
    errors = [e for e in chats if e.get("status") not in (200, 503, 429) or (e.get("status") == 200 and e.get("end") != "done")]
    turns = len(first)  # every turn starts with an attempt 1
    answered = [e for e in ok if e.get("response_type") == "answer"]
    handed = [e for e in ok if e.get("response_type") == "escalate"]

    sessions = [e for e in held if e["kind"] == "session"]
    # A quick 503 is the overload answer the widget handles; a slow failure leaves a visitor hanging. Counted apart.
    session_busy = [s for s in sessions if s.get("status") == 503 and s.get("ms", 0) < 5000]
    # Per visitor, as widget-core behaves: the first try plus one retry after Retry-After, then an error.
    first_tries = [s for s in sessions if s.get("attempt") == 1]
    in_within_retry = [s for s in sessions if s.get("status") == 200 and s.get("attempt", 99) <= 2]
    slow_failures = [e for e in held if e["kind"] in ("session", "chat")
                     and e.get("status") not in (200, 429) and e.get("ms", 0) >= 10000]
    channels = [e for e in held if e["kind"] == "channel"]
    polls = [e for e in held if e["kind"] == "poll"]
    error_kinds: dict[str, int] = {}
    for e in errors + [s for s in sessions if s.get("status") != 200]:
        key = f"{e['kind']}:{e.get('status')}:{e.get('error') or e.get('end') or ''}"
        error_kinds[key] = error_kinds.get(key, 0) + 1

    samples = []
    if (folder / "monitor.jsonl").exists():
        samples = [json.loads(line) for line in (folder / "monitor.jsonl").open()]
        samples = [s for s in samples if lo <= s["t"] <= hi]

    def avg(key: str) -> float | None:
        vals = [s[key] for s in samples if isinstance(s.get(key), (int, float))]
        return round(sum(vals) / len(vals), 1) if vals else None

    def peak(key: str) -> float | None:
        vals = [s[key] for s in samples if isinstance(s.get(key), (int, float))]
        return round(max(vals), 3) if vals else None

    return {
        "stage": folder.name, "visitors": window["vus"], "channels": window["channels"], "hold_s": round(span),
        "turns_per_s": round(turns / span, 1),
        "answered_per_s": round(len(ok) / span, 1),
        "first_try_ok_pct": round(100 * len(ok_first) / turns, 1) if turns else None,
        "ok_after_retry_pct": round(100 * len(ok_retry) / turns, 1) if turns else None,
        "shed_first_pct": round(100 * len(shed_first) / turns, 1) if turns else None,
        "busy_final_pct": round(100 * len(busy_final) / turns, 1) if turns else None,
        "rate_limited_pct": round(100 * len(limited) / turns, 1) if turns else None,
        "error_pct": round(100 * len(errors) / turns, 1) if turns else None,
        "handed_over_pct": round(100 * len(handed) / len(ok), 1) if ok else None,
        "first_text_p50": pct([e["first_text"] for e in ok if e.get("first_text")], 0.5),
        "first_text_p95": pct([e["first_text"] for e in ok if e.get("first_text")], 0.95),
        "ttft_p50": pct([e["ttft"] for e in ok if e.get("ttft")], 0.5),
        "ttft_p95": pct([e["ttft"] for e in ok if e.get("ttft")], 0.95),
        "total_p50": pct([e["total"] for e in ok], 0.5),
        "total_p95": pct([e["total"] for e in ok], 0.95),
        "total_p99": pct([e["total"] for e in ok], 0.99),
        "answered_only_total_p95": pct([e["total"] for e in answered], 0.95),
        "sessions": len(sessions),
        "session_ok_pct": round(100 * sum(1 for s in sessions if s["status"] == 200) / len(sessions), 1) if sessions else None,
        "session_p95_ms": pct([s["ms"] for s in sessions if s["status"] == 200], 0.95),
        "session_busy_pct": round(100 * len(session_busy) / len(sessions), 1) if sessions else None,
        "visitors_in_within_retry_pct": round(100 * len(in_within_retry) / len(first_tries), 1) if first_tries else None,
        "session_any_answer_p95_ms": pct([s["ms"] for s in sessions if "ms" in s], 0.95),
        "slow_failures": len(slow_failures),
        "channels_opened": sum(1 for c in channels if c["status"] == 200),
        "channels_refused": sum(1 for c in channels if c["status"] != 200),
        "polls": len(polls),
        "errors_by_kind": error_kinds,
        "cpu_api": avg("api_cpu"), "cpu_api_peak": peak("api_cpu"),
        "cpu_postgres": avg("postgres_cpu"), "cpu_worker": avg("worker_cpu"), "cpu_fakes": avg("fakes_cpu"),
        "cpu_redis": avg("redis_cpu"), "cpu_loadgen": avg("loadgen_cpu"), "cpu_other": avg("other_cpu"),
        "cpu_total": avg("total_cpu"),
        "loop_lag_avg_s": avg("event_loop_lag_seconds"), "loop_lag_peak_s": peak("event_loop_lag_seconds"),
        "db_pool_peak": peak("db_pool_saturation"),
        "shed_share_avg": avg("load_shed_share"), "swap_peak_gb": peak("swap_used_gb"),
        "mem_available_min_gb": min((s["mem_available_gb"] for s in samples), default=None),
        "monitor_samples": len(samples),
    }


if __name__ == "__main__":
    rows = []
    for arg in sys.argv[1:]:
        folder = Path(arg)
        summary = summarise(folder)
        (folder / "summary.json").write_text(json.dumps(summary, indent=1))
        rows.append(summary)
    keys = ["visitors", "turns_per_s", "answered_per_s", "first_try_ok_pct", "ok_after_retry_pct",
            "busy_final_pct", "rate_limited_pct", "error_pct", "first_text_p50", "first_text_p95",
            "ttft_p50", "ttft_p95", "total_p50", "total_p95",
            "total_p99", "session_ok_pct", "session_busy_pct", "visitors_in_within_retry_pct",
            "session_any_answer_p95_ms", "slow_failures",
            "channels_opened", "channels_refused", "cpu_api", "cpu_postgres",
            "cpu_loadgen", "cpu_other", "loop_lag_avg_s", "loop_lag_peak_s", "shed_share_avg", "db_pool_peak",
            "swap_peak_gb"]
    for row in rows:
        print(f"== {row['stage']}")
        print("  " + "  ".join(f"{k}={row.get(k)}" for k in keys))
        if row["errors_by_kind"]:
            print("  errors:", row["errors_by_kind"])
