#!/usr/bin/env python3
"""Deterministic AGV route optimizer and HTML map renderer for Act 1.

Reads live berth_schedule and yard_moves tables from Databricks SQL
(or local CSV backups when --offline is passed or CLI fails), computes
priority-first minimum-deadhead AGV routes per fleet, and renders
templates/route_map.html to port_route_map.html.
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import os
import pathlib
import shutil
import subprocess
import sys
import urllib.parse
from typing import Any

PRIORITY_CARGO = {"REEFER", "HAZMAT"}


def load_dotenv(env_path: pathlib.Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not env_path.exists():
        return values
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def query_databricks_table(
    host: str, warehouse_id: str, schema: str, table: str
) -> list[dict[str, Any]]:
    cli = shutil.which("databricks") or str(
        pathlib.Path.home() / ".local" / "bin" / "databricks"
    )
    if not pathlib.Path(cli).exists():
        raise RuntimeError("databricks CLI not found")

    payload = json.dumps(
        {
            "warehouse_id": warehouse_id,
            "statement": f"SELECT * FROM {schema}.{table}",
            "wait_timeout": "30s",
        }
    )
    sub_env = dict(os.environ)
    sub_env["DATABRICKS_HOST"] = host
    proc = subprocess.run(
        [cli, "api", "post", "/api/2.0/sql/statements", "--json", payload],
        capture_output=True,
        text=True,
        timeout=45,
        check=False,
        env=sub_env,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"CLI exited {proc.returncode}")

    raw_out = proc.stdout
    start = raw_out.find("{")
    if start < 0:
        raise RuntimeError(f"Non-JSON CLI output: {raw_out[:200]}")
    body = json.loads(raw_out[start:])
    state = body.get("status", {}).get("state")
    if state != "SUCCEEDED":
        raise RuntimeError(f"SQL state={state}: {body.get('status')}")

    cols = [c["name"] for c in body["manifest"]["schema"]["columns"]]
    rows = body.get("result", {}).get("data_array", [])
    return [dict(zip(cols, row)) for row in rows]


def read_csv_rows(path: pathlib.Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def normalize_berths(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        out.append(
            {
                "berth_id": str(r["berth_id"]),
                "terminal": str(r["terminal"]),
                "vessel_name": str(r["vessel_name"]),
                "vessel_id": str(r["vessel_id"]),
                "priority": str(r["priority"]),
                "teu_volume": int(float(r["teu_volume"])),
                "cranes_assigned": int(float(r["cranes_assigned"])),
                "eta_sgt": str(r["eta_sgt"]),
                "etd_sgt": str(r["etd_sgt"]),
                "berth_x": float(r["berth_x"]),
                "berth_y": float(r["berth_y"]),
                "congestion_index": float(r["congestion_index"]),
                "closed": False,
            }
        )
    out.sort(key=lambda b: (b["berth_id"].startswith("PP"), b["berth_id"]))
    return out


def normalize_moves(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        cargo = str(r["cargo_type"]).upper()
        out.append(
            {
                "job_id": str(r["job_id"]),
                "agv_fleet": str(r["agv_fleet"]),
                "berth_id": str(r["berth_id"]),
                "yard_block": str(r["yard_block"]),
                "cargo_type": cargo,
                "is_priority": cargo in PRIORITY_CARGO,
                "priority_score": int(float(r["priority_score"])),
                "from_x": float(r["from_x"]),
                "from_y": float(r["from_y"]),
                "to_x": float(r["to_x"]),
                "to_y": float(r["to_y"]),
                "baseline_order": int(float(r["baseline_order"])),
                "baseline_travel_min": float(r["baseline_travel_min"]),
                "queue_delay_min": float(r["queue_delay_min"]),
            }
        )
    out.sort(key=lambda m: m["baseline_order"])
    return out


def euclid(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.hypot(x2 - x1, y2 - y1)


def sequence_empty_dist(seq: list[dict[str, Any]]) -> float:
    total = 0.0
    for prev, cur in zip(seq, seq[1:]):
        total += euclid(prev["to_x"], prev["to_y"], cur["from_x"], cur["from_y"])
    return total


def greedy_order(
    jobs: list[dict[str, Any]], start_xy: tuple[float, float] | None
) -> list[dict[str, Any]]:
    remaining = list(jobs)
    ordered: list[dict[str, Any]] = []
    cur_xy = start_xy
    while remaining:
        if cur_xy is None:
            remaining.sort(key=lambda j: (-j["priority_score"], j["baseline_order"]))
            nxt = remaining.pop(0)
        else:
            remaining.sort(
                key=lambda j: (
                    euclid(cur_xy[0], cur_xy[1], j["from_x"], j["from_y"]),
                    -j["priority_score"],
                    j["baseline_order"],
                )
            )
            nxt = remaining.pop(0)
        ordered.append(nxt)
        cur_xy = (nxt["to_x"], nxt["to_y"])
    return ordered


def optimize_fleet_sequence(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    tier1 = [j for j in jobs if j["is_priority"]]
    tier2 = [j for j in jobs if not j["is_priority"]]

    if len(tier1) <= 6 and len(tier2) <= 6:
        t1_perms = list(itertools.permutations(tier1)) if tier1 else [()]
        t2_perms = list(itertools.permutations(tier2)) if tier2 else [()]
        best_seq: list[dict[str, Any]] = []
        best_key: tuple[float, int, tuple[int, ...]] | None = None
        for p1 in t1_perms:
            d1 = sequence_empty_dist(list(p1))
            for p2 in t2_perms:
                bridge = (
                    euclid(p1[-1]["to_x"], p1[-1]["to_y"], p2[0]["from_x"], p2[0]["from_y"])
                    if (p1 and p2)
                    else 0.0
                )
                d_total = d1 + bridge + sequence_empty_dist(list(p2))
                first_prio = -(p1[0]["priority_score"] if p1 else p2[0]["priority_score"])
                tie = tuple(j["baseline_order"] for j in (*p1, *p2))
                key = (round(d_total, 4), first_prio, tie)
                if best_key is None or key < best_key:
                    best_key = key
                    best_seq = list(p1) + list(p2)
        return best_seq

    opt1 = greedy_order(tier1, None)
    last_xy = (opt1[-1]["to_x"], opt1[-1]["to_y"]) if opt1 else None
    opt2 = greedy_order(tier2, last_xy)
    return opt1 + opt2


def build_sequence_records(
    seq: list[dict[str, Any]], min_per_unit: float, is_baseline: bool
) -> list[dict[str, Any]]:
    records = []
    prev_xy: list[float] | None = None
    prev_yard: str | None = None
    for idx, job in enumerate(seq, 1):
        loaded = euclid(job["from_x"], job["from_y"], job["to_x"], job["to_y"])
        empty_in = (
            euclid(prev_xy[0], prev_xy[1], job["from_x"], job["from_y"])
            if prev_xy is not None
            else 0.0
        )
        if is_baseline:
            est_travel = round(job["baseline_travel_min"], 2)
        else:
            est_travel = round((loaded + empty_in) * min_per_unit, 2)
        est_total = round(est_travel + job["queue_delay_min"], 2)

        rec = dict(job)
        rec.update(
            {
                "step": idx,
                "loaded_dist": round(loaded, 1),
                "empty_in_dist": round(empty_in, 1),
                "prev_xy": prev_xy,
                "prev_yard": prev_yard,
                "est_travel_min": est_travel,
                "est_total_min": est_total,
            }
        )
        records.append(rec)
        prev_xy = [job["to_x"], job["to_y"]]
        prev_yard = job["yard_block"]
    return records


def apply_berth_closures(
    berths: list[dict[str, Any]],
    moves: list[dict[str, Any]],
    closed_ids: list[str],
    delay_hours: float,
) -> list[dict[str, str]]:
    closed_set = {b.strip().upper() for b in closed_ids if b.strip()}
    if not closed_set:
        return []

    by_id = {b["berth_id"].upper(): b for b in berths}
    open_berths = [b for b in berths if b["berth_id"].upper() not in closed_set]
    if not open_berths:
        raise ValueError("Cannot close all berths at once.")

    diversions: list[dict[str, str]] = []
    reroute_map: dict[str, dict[str, Any]] = {}

    for cid in sorted(closed_set):
        cb = by_id.get(cid)
        if not cb:
            continue
        cb["closed"] = True
        same_terminal = [b for b in open_berths if b["terminal"] == cb["terminal"]]
        candidates = same_terminal or open_berths
        candidates.sort(
            key=lambda b: (
                euclid(cb["berth_x"], cb["berth_y"], b["berth_x"], b["berth_y"]),
                b["congestion_index"],
            )
        )
        target = candidates[0]
        reroute_map[cid] = target
        diversions.append({"closed": cid, "diverted_to": target["berth_id"]})

    extra_queue = round(3.5 * delay_hours, 1)
    for m in moves:
        src = m["berth_id"].upper()
        if src in reroute_map:
            target = reroute_map[src]
            m["berth_id"] = target["berth_id"]
            m["from_x"] = target["berth_x"]
            m["from_y"] = target["berth_y"]
            m["queue_delay_min"] = round(m["queue_delay_min"] + extra_queue, 1)
    return diversions


def build_port_data(
    berths: list[dict[str, Any]],
    moves: list[dict[str, Any]],
    meta: dict[str, Any],
) -> dict[str, Any]:
    # Build yard_blocks summary
    yb_map: dict[str, dict[str, Any]] = {}
    for m in moves:
        yb = m["yard_block"]
        if yb not in yb_map:
            yb_map[yb] = {
                "yard_block": yb,
                "x": m["to_x"],
                "y": m["to_y"],
                "job_count": 0,
                "cargo_types": set(),
            }
        yb_map[yb]["job_count"] += 1
        yb_map[yb]["cargo_types"].add(m["cargo_type"])

    yard_blocks = [
        {
            "yard_block": v["yard_block"],
            "x": v["x"],
            "y": v["y"],
            "job_count": v["job_count"],
            "cargo_types": sorted(v["cargo_types"]),
        }
        for _, v in sorted(yb_map.items())
    ]

    fleet_names = sorted({m["agv_fleet"] for m in moves})
    fleets_out = []

    tot_loaded = 0.0
    tot_base_empty = 0.0
    tot_opt_empty = 0.0
    tot_base_travel = 0.0
    tot_opt_travel = 0.0
    tot_queue = 0.0
    tot_prio = 0

    for fname in fleet_names:
        f_jobs = sorted(
            [m for m in moves if m["agv_fleet"] == fname],
            key=lambda m: m["baseline_order"],
        )
        loaded_dist = sum(
            euclid(j["from_x"], j["from_y"], j["to_x"], j["to_y"]) for j in f_jobs
        )
        base_empty = sequence_empty_dist(f_jobs)
        base_travel = sum(j["baseline_travel_min"] for j in f_jobs)
        queue_min = sum(j["queue_delay_min"] for j in f_jobs)
        min_per_unit = base_travel / max(loaded_dist + base_empty, 1e-6)

        opt_seq = optimize_fleet_sequence(f_jobs)
        opt_empty = sequence_empty_dist(opt_seq)
        opt_travel = (loaded_dist + opt_empty) * min_per_unit

        base_total = base_travel + queue_min
        opt_total = opt_travel + queue_min
        empty_saved = base_empty - opt_empty
        min_saved = base_total - opt_total

        prio_cnt = sum(1 for j in f_jobs if j["is_priority"])
        std_cnt = len(f_jobs) - prio_cnt

        base_recs = build_sequence_records(f_jobs, min_per_unit, is_baseline=True)
        opt_recs = build_sequence_records(opt_seq, min_per_unit, is_baseline=False)

        fleets_out.append(
            {
                "agv_fleet": fname,
                "job_count": len(f_jobs),
                "priority_count": prio_cnt,
                "standard_count": std_cnt,
                "min_per_unit": round(min_per_unit, 5),
                "loaded_dist": round(loaded_dist, 1),
                "baseline_empty_dist": round(base_empty, 1),
                "optimized_empty_dist": round(opt_empty, 1),
                "empty_dist_saved": round(empty_saved, 1),
                "empty_pct_saved": round((empty_saved / base_empty * 100.0) if base_empty else 0.0, 1),
                "baseline_travel_min": round(base_travel, 1),
                "optimized_travel_min": round(opt_travel, 1),
                "travel_pct_saved": round(((base_travel - opt_travel) / base_travel * 100.0) if base_travel else 0.0, 1),
                "queue_delay_min": round(queue_min, 1),
                "baseline_total_min": round(base_total, 1),
                "optimized_total_min": round(opt_total, 1),
                "minutes_saved": round(min_saved, 1),
                "pct_saved": round((min_saved / base_total * 100.0) if base_total else 0.0, 1),
                "baseline_sequence": base_recs,
                "optimized_sequence": opt_recs,
            }
        )

        tot_loaded += loaded_dist
        tot_base_empty += base_empty
        tot_opt_empty += opt_empty
        tot_base_travel += base_travel
        tot_opt_travel += opt_travel
        tot_queue += queue_min
        tot_prio += prio_cnt

    tot_base_all = tot_base_travel + tot_queue
    tot_opt_all = tot_opt_travel + tot_queue
    tot_empty_saved = tot_base_empty - tot_opt_empty
    tot_min_saved = tot_base_all - tot_opt_all

    summary = {
        "vessel_count": len(berths),
        "total_teus": sum(b["teu_volume"] for b in berths),
        "total_jobs": len(moves),
        "priority_jobs": tot_prio,
        "loaded_dist": round(tot_loaded, 1),
        "baseline_empty_dist": round(tot_base_empty, 1),
        "optimized_empty_dist": round(tot_opt_empty, 1),
        "empty_dist_saved": round(tot_empty_saved, 1),
        "empty_pct_saved": round((tot_empty_saved / tot_base_empty * 100.0) if tot_base_empty else 0.0, 1),
        "baseline_travel_min": round(tot_base_travel, 1),
        "optimized_travel_min": round(tot_opt_travel, 1),
        "travel_pct_saved": round(((tot_base_travel - tot_opt_travel) / tot_base_travel * 100.0) if tot_base_travel else 0.0, 1),
        "queue_delay_min": round(tot_queue, 1),
        "baseline_total_min": round(tot_base_all, 1),
        "optimized_total_min": round(tot_opt_all, 1),
        "minutes_saved": round(tot_min_saved, 1),
        "pct_saved": round((tot_min_saved / tot_base_all * 100.0) if tot_base_all else 0.0, 1),
    }

    return {
        "meta": meta,
        "summary": summary,
        "berths": berths,
        "yard_blocks": yard_blocks,
        "fleets": fleets_out,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Optimize AGV yard routes and render HTML map.")
    parser.add_argument("--offline", action="store_true", help="Read backup CSV files instead of Databricks.")
    parser.add_argument("--close-berth", action="append", default=[], help="Berth ID to close (e.g. T02).")
    parser.add_argument("--delay-hours", type=float, default=2.0, help="Closure duration in hours.")
    parser.add_argument("--out", default="port_route_map.html", help="Output HTML file path.")
    args = parser.parse_args()

    script_dir = pathlib.Path(__file__).resolve().parent
    project_dir = script_dir.parent
    template_path = script_dir / "route_map.html"
    out_path = pathlib.Path(args.out)
    if not out_path.is_absolute():
        out_path = project_dir / out_path

    env = load_dotenv(project_dir / ".env")
    host = env.get("DATABRICKS_HOST") or os.environ.get("DATABRICKS_HOST", "")
    warehouse_id = env.get("DATABRICKS_WAREHOUSE_ID") or os.environ.get("DATABRICKS_WAREHOUSE_ID", "")
    schema = env.get("DATABRICKS_SCHEMA") or os.environ.get("DATABRICKS_SCHEMA", "")

    source = "OFFLINE_CSV"
    if not args.offline and host and warehouse_id and schema:
        try:
            raw_berths = query_databricks_table(host, warehouse_id, schema, "berth_schedule")
            raw_moves = query_databricks_table(host, warehouse_id, schema, "yard_moves")
            source = "LIVE_DATABRICKS"
        except Exception as exc:
            print(f"[fallback] Live Databricks query failed ({exc}); using offline CSV backups.", file=sys.stderr)
            raw_berths = read_csv_rows(project_dir / "backup_berth_schedule.csv")
            raw_moves = read_csv_rows(project_dir / "backup_yard_moves.csv")
    else:
        raw_berths = read_csv_rows(project_dir / "backup_berth_schedule.csv")
        raw_moves = read_csv_rows(project_dir / "backup_yard_moves.csv")

    berths = normalize_berths(raw_berths)
    moves = normalize_moves(raw_moves)
    diversions = apply_berth_closures(berths, moves, args.close_berth, args.delay_hours)

    host_label = urllib.parse.urlparse(host).netloc if host else "local-csv"
    meta: dict[str, Any] = {
        "source": source,
        "warehouse_id": warehouse_id or "offline-csv",
        "schema": schema or "backup_csv",
        "host_label": host_label,
    }
    if args.close_berth:
        meta["closed_berths"] = [b.strip().upper() for b in args.close_berth if b.strip()]
        meta["closure_hours"] = args.delay_hours
        meta["diversions"] = diversions

    port_data = build_port_data(berths, moves, meta)
    template = template_path.read_text(encoding="utf-8")
    payload = json.dumps(port_data, separators=(",", ":"))
    rendered = template.replace("__PORT_DATA_JSON__", payload, 1)
    out_path.write_text(rendered, encoding="utf-8")

    s = port_data["summary"]
    print(f"Source: {source} ({meta['schema']})")
    if diversions:
        div_str = ", ".join(f"{d['closed']} -> {d['diverted_to']}" for d in diversions)
        print(f"Closure applied ({args.delay_hours:g}h): {div_str}")
    print(
        f"Total cycle: {s['baseline_total_min']:.1f} -> {s['optimized_total_min']:.1f} min "
        f"(-{s['minutes_saved']:.1f} min / {s['pct_saved']:.1f}% saved)"
    )
    print(
        f"Empty deadhead: {s['baseline_empty_dist']:.1f} -> {s['optimized_empty_dist']:.1f} units "
        f"(-{s['empty_pct_saved']:.1f}%) | Priority first wave: {s['priority_jobs']}/{s['priority_jobs']}"
    )
    for f in port_data["fleets"]:
        print(
            f"  {f['agv_fleet']}: {f['baseline_total_min']:.1f} -> {f['optimized_total_min']:.1f} min "
            f"(-{f['minutes_saved']:.1f} min / {f['pct_saved']:.1f}%)"
        )
    print(f"Rendered: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
