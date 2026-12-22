#!/usr/bin/env python3
"""Parallel evaluator for DataDesigner v2 batches against the sealed forma.privacy@1.0.0 package."""

from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time


def extract_goal_matches(app_out: dict, index: int) -> list[dict]:
    g = app_out["goals"][index]
    return g.get("matches", g.get("results", g.get("bindings", [])))


def extract_role_set(app_out: dict, index: int, role_name: str) -> set[str]:
    out: set[str] = set()
    for match in extract_goal_matches(app_out, index):
        for r in match.get("roles", []):
            if r.get("role") == role_name:
                val = r.get("value", {})
                text = val.get("text")
                if text:
                    out.add(f"${text}" if not text.startswith("$") else text)
    return out


def extract_goal_count(app_out: dict, index: int) -> int:
    g = app_out["goals"][index]
    if "count" in g:
        return int(g["count"])
    return len(extract_goal_matches(app_out, index))


def run_timed(
    formasl_bin: str,
    manifest: str,
    app: str,
    gas: int,
    arg: str | None = None,
    *,
    measure_rss: bool = True,
) -> tuple[float, float, dict]:
    if measure_rss:
        cmd = [
            "/usr/bin/time",
            "-f",
            "RSS_KB=%M",
            formasl_bin,
            "run",
            "--manifest-path",
            manifest,
            "--app",
            app,
        ]
    else:
        cmd = [formasl_bin, "run", "--manifest-path", manifest, "--app", app]

    if arg is not None:
        cmd.extend(["--arg", arg])
    cmd.extend(["--gas", str(gas), "--format", "json", "--schema-revision", "1"])

    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    dt_ms = (time.perf_counter() - t0) * 1000.0
    rss_kb = 0
    if measure_rss:
        for ln in proc.stderr.splitlines():
            if ln.startswith("RSS_KB="):
                rss_kb = int(ln.split("=", 1)[1])
    data = json.loads(proc.stdout)
    return round(dt_ms, 2), round(rss_kb / 1024.0, 2), data["outcome"]["applications"][0]


def read_release_info(sealed_pkg: str) -> tuple[str, str]:
    rel = Path(sealed_pkg) / "forma.release.json"
    data = json.loads(rel.read_text(encoding="utf-8"))
    release_id = data.get("release_id") or Path(sealed_pkg).name
    version = data.get("core", {}).get("version", "1.0.0")
    return release_id, version


def resolve_shared_lockfile(formasl_bin: str, sealed_pkg: str, pkg_version: str, lock_out: Path) -> None:
    """Resolve `forma.lock` once against the sealed package so workers can copy it without invoking `deps`."""
    with tempfile.TemporaryDirectory(prefix="fp_lock_boot_") as tmpdir:
        tmp = Path(tmpdir)
        (tmp / "sources/bench/scale").mkdir(parents=True)
        (tmp / "sources/bench/scale/boot.fsl").write_text(
            """module bench::scale::boot {
    import forma::privacy::core::foundation
    infer Ping() using forma::privacy::core::foundation::PrivacyCoreBasis {
        goal forma::privacy::core::foundation::RoleDesignatesController(privacy_role: ?r)
    }
}
""",
            encoding="utf-8",
        )
        toml_path = tmp / "forma.toml"
        toml_path.write_text(
            f'''format = 1
[package]
reference = "bench.scale.synthetic"
version = "0.1.0"
source-roots = ["sources"]
test-source-roots = []
default-target = "all"

[dependencies.privacy]
package = "forma.privacy"
path = "{sealed_pkg}"
exact = "{pkg_version}"

[targets.all]
roots = ["bench::scale::boot"]
''',
            encoding="utf-8",
        )
        subprocess.run(
            [formasl_bin, "deps", "--manifest-path", str(toml_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        shutil.copy2(tmp / "forma.lock", lock_out)


def _evaluate_one_batch(task: dict) -> dict:
    formasl_bin: str = task["formasl_bin"]
    sealed_pkg: str = task["sealed_pkg"]
    pkg_version: str = task["pkg_version"]
    compiled_dir = Path(task["compiled_dir"])
    batch: dict = task["batch"]
    gas: int = task["gas"]
    shared_lock_path = Path(task["shared_lock_path"])
    auth_ids: set[str] | None = task["auth_ids"]

    records = batch["records"]
    with tempfile.TemporaryDirectory(prefix="fp_synth_") as tmpdir:
        tmp_path = Path(tmpdir)
        src_dest = tmp_path / "sources" / batch["fsl_rel"]
        src_dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(compiled_dir / batch["fsl_rel"], src_dest)
        shutil.copy2(shared_lock_path, tmp_path / "forma.lock")

        pkg_toml = tmp_path / "forma.toml"
        pkg_toml.write_text(
            f'''format = 1
[package]
reference = "bench.scale.synthetic"
version = "0.1.0"
source-roots = ["sources"]
test-source-roots = []
default-target = "all"

[dependencies.privacy]
package = "forma.privacy"
path = "{sealed_pkg}"
exact = "{pkg_version}"

[targets.all]
roots = ["{batch['module']}"]
''',
            encoding="utf-8",
        )

        b_ms, b_rss, b_out = run_timed(
            formasl_bin, str(pkg_toml), "BatchTripartition", gas, measure_rss=True
        )
        if b_out["status"] != "FIXPOINT_REACHED":
            raise RuntimeError(f"Batch {batch['batch_id']} did not reach fixpoint: {b_out}")

        adm_ops = extract_role_set(b_out, 0, "operation")
        imp_ops = extract_role_set(b_out, 1, "operation")
        ind_ops = extract_role_set(b_out, 2, "operation")
        ovl_ops = extract_role_set(b_out, 3, "operation")
        orp_ops = extract_role_set(b_out, 4, "operation")
        adm_trs = extract_role_set(b_out, 5, "transfer")

        act_adm = len(adm_ops)
        act_imp = len(imp_ops)
        act_ind = len(ind_ops)
        ovl = len(ovl_ops)
        orp = len(orp_ops)
        act_tr_adm = len(adm_trs)
        gas_consumed = int(b_out["gas_consumed"])

        # Per-record exact verification from BatchTripartition match bindings
        record_mismatches = []
        tripartition_matched = 0
        transfers_total = 0
        transfers_matched = 0
        family_stats: dict[str, dict[str, int]] = defaultdict(
            lambda: {
                "records": 0,
                "tri_matched": 0,
                "transfers_total": 0,
                "transfers_matched": 0,
                "auth_checked": 0,
                "auth_matched": 0,
                "tr_auth_checked": 0,
                "tr_auth_matched": 0,
            }
        )

        for rec in records:
            fam = rec["scenario_family"]
            fstat = family_stats[fam]
            fstat["records"] += 1

            op_id = rec["op_id"]
            in_adm = op_id in adm_ops
            in_imp = op_id in imp_ops
            in_ind = op_id in ind_ops
            hits = int(in_adm) + int(in_imp) + int(in_ind)
            actual_tri = (
                "ADMISSIBLE"
                if in_adm and hits == 1
                else ("IMPEDED" if in_imp and hits == 1 else ("INDETERMINATE" if in_ind and hits == 1 else f"MULTI_OR_NONE({in_adm},{in_imp},{in_ind})"))
            )
            if actual_tri == rec["expected_tripartition"] and hits == 1:
                tripartition_matched += 1
                fstat["tri_matched"] += 1
            else:
                record_mismatches.append(
                    {
                        "kind": "tripartition",
                        "record_id": rec["record_id"],
                        "op_id": op_id,
                        "jurisdiction": rec["jurisdiction"],
                        "scenario_family": fam,
                        "expected": rec["expected_tripartition"],
                        "actual": actual_tri,
                    }
                )

            tr_id = rec.get("transfer_id")
            if tr_id is not None:
                transfers_total += 1
                fstat["transfers_total"] += 1
                tr_actual = "GRANTED" if tr_id in adm_trs else "DENIED"
                if tr_actual == rec["expected_transfer_status"]:
                    transfers_matched += 1
                    fstat["transfers_matched"] += 1
                else:
                    record_mismatches.append(
                        {
                            "kind": "transfer_tripartition",
                            "record_id": rec["record_id"],
                            "transfer_id": tr_id,
                            "jurisdiction": rec["jurisdiction"],
                            "scenario_family": fam,
                            "expected": rec["expected_transfer_status"],
                            "actual": tr_actual,
                        }
                    )

        # Authorize checks
        if auth_ids is None:
            to_check = []
        elif "*" in auth_ids:
            to_check = records
        else:
            to_check = [r for r in records if r["record_id"] in auth_ids]

        auth_checked = 0
        auth_matched = 0
        tr_auth_checked = 0
        tr_auth_matched = 0
        auth_latencies = []
        auth_mismatches = []

        for rec in to_check:
            fam = rec["scenario_family"]
            fstat = family_stats[fam]
            a_ms, _, a_out = run_timed(
                formasl_bin,
                str(pkg_toml),
                rec["authorize_app"],
                gas,
                arg=f"op={rec['op_id']}",
                measure_rss=False,
            )
            auth_latencies.append(a_ms)
            auth_checked += 1
            fstat["auth_checked"] += 1
            if a_out["status"] == rec["expected_authorize_status"]:
                auth_matched += 1
                fstat["auth_matched"] += 1
            else:
                auth_mismatches.append(
                    {
                        "kind": "authorize_op",
                        "record_id": rec["record_id"],
                        "op_id": rec["op_id"],
                        "scenario_family": fam,
                        "expected": rec["expected_authorize_status"],
                        "actual": a_out["status"],
                    }
                )

            if rec.get("transfer_id") is not None:
                t_ms, _, t_out = run_timed(
                    formasl_bin,
                    str(pkg_toml),
                    rec["transfer_authorize_app"],
                    gas,
                    arg=f"transfer={rec['transfer_id']}",
                    measure_rss=False,
                )
                auth_latencies.append(t_ms)
                tr_auth_checked += 1
                fstat["tr_auth_checked"] += 1
                if t_out["status"] == rec["expected_transfer_status"]:
                    tr_auth_matched += 1
                    fstat["tr_auth_matched"] += 1
                else:
                    auth_mismatches.append(
                        {
                            "kind": "authorize_transfer",
                            "record_id": rec["record_id"],
                            "transfer_id": rec["transfer_id"],
                            "scenario_family": fam,
                            "expected": rec["expected_transfer_status"],
                            "actual": t_out["status"],
                        }
                    )

    return {
        "batch_id": batch["batch_id"],
        "jurisdiction": batch["jurisdiction"],
        "ops": len(records),
        "expected": {
            "admissible": batch["expected_admissible"],
            "impeded": batch["expected_impeded"],
            "indeterminate": batch["expected_indeterminate"],
            "transfers_total": batch.get("expected_transfers_total", 0),
            "transfers_admissible": batch.get("expected_transfers_admissible", 0),
        },
        "actual": {
            "admissible": act_adm,
            "impeded": act_imp,
            "indeterminate": act_ind,
            "transfers_admissible": act_tr_adm,
        },
        "overlaps": ovl,
        "orphans": orp,
        "tripartition_matched": tripartition_matched,
        "transfers_total": transfers_total,
        "transfers_matched": transfers_matched,
        "diag_ms": b_ms,
        "rss_mb": b_rss,
        "gas_consumed": gas_consumed,
        "authorize_checked": auth_checked,
        "authorize_matched": auth_matched,
        "transfer_authorize_checked": tr_auth_checked,
        "transfer_authorize_matched": tr_auth_matched,
        "auth_ms": auth_latencies,
        "family_stats": {k: dict(v) for k, v in family_stats.items()},
        "mismatches": record_mismatches + auth_mismatches,
    }


def _select_authorize_ids(batches: list[dict], mode: str) -> dict[str, set[str] | None]:
    if mode == "none":
        return {b["batch_id"]: None for b in batches}
    if mode == "all":
        return {b["batch_id"]: {"*"} for b in batches}
    if mode == "sample":
        out: dict[str, set[str] | None] = {}
        for b in batches:
            seen = set()
            chosen: set[str] = set()
            for rec in b["records"]:
                key = (rec["scenario_family"], rec["effective_outcome"], rec.get("expected_transfer_status", "NONE"))
                if key not in seen:
                    seen.add(key)
                    chosen.add(rec["record_id"])
            out[b["batch_id"]] = chosen
        return out

    # mode == "stratified": ensure >= 1 representative for EVERY unique
    # (jurisdiction, scenario_family, effective_outcome, expected_transfer_status) bucket across the whole dataset
    seen_global: set[tuple[str, str, str, str]] = set()
    chosen_by_batch: dict[str, set[str]] = defaultdict(set)
    for b in batches:
        for rec in b["records"]:
            key = (
                rec["jurisdiction"],
                rec["scenario_family"],
                rec["effective_outcome"],
                rec.get("expected_transfer_status", "NONE"),
            )
            if key not in seen_global:
                seen_global.add(key)
                chosen_by_batch[b["batch_id"]].add(rec["record_id"])
    return {b["batch_id"]: chosen_by_batch.get(b["batch_id"], set()) for b in batches}


def _percentile(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, math.ceil(p * len(s)) - 1))
    return round(s[idx], 2)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--formasl", required=True)
    parser.add_argument("--sealed-pkg", required=True)
    parser.add_argument("--compiled-dir", default="out/compiled_v2")
    parser.add_argument("--gas", type=int, default=25_000_000)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument(
        "--authorize-mode",
        choices=("all", "stratified", "sample", "none"),
        default="stratified",
    )
    parser.add_argument("--json-out", default="results_scale_v2.json")
    args = parser.parse_args()

    compiled_dir = Path(args.compiled_dir)
    manifest_data = json.loads((compiled_dir / "batches_manifest.json").read_text(encoding="utf-8"))
    release_id, pkg_version = read_release_info(args.sealed_pkg)
    batches = manifest_data["batches"]
    auth_map = _select_authorize_ids(batches, args.authorize_mode)

    print("=== FormaPrivacy v1.0.0 Combinatorial Synthetic Scale Evaluation (v2) ===")
    print(f"Sealed package: forma.privacy@{pkg_version} ({release_id})")
    print(
        f"Batches: {len(batches)}, Total records: {manifest_data['total_records']}, "
        f"Workers: {args.workers}, Authorize mode: {args.authorize_mode}\n"
    )

    with tempfile.TemporaryDirectory(prefix="fp_shared_lock_") as lock_dir:
        shared_lock = Path(lock_dir) / "forma.lock"
        resolve_shared_lockfile(args.formasl, args.sealed_pkg, pkg_version, shared_lock)

        tasks = [
            {
                "formasl_bin": args.formasl,
                "sealed_pkg": args.sealed_pkg,
                "pkg_version": pkg_version,
                "compiled_dir": str(compiled_dir),
                "batch": b,
                "gas": args.gas,
                "shared_lock_path": str(shared_lock),
                "auth_ids": auth_map[b["batch_id"]],
            }
            for b in batches
        ]

        t_wall_start = time.perf_counter()
        results_by_id: dict[str, dict] = {}
        verbose_each = len(batches) <= 40
        if verbose_each:
            print(
                f"{'Batch':<18} | {'Ops':>3} | {'A/I/U':>11} | {'TrMatch':>7} | "
                f"{'Ovl/Orp':>7} | {'OpAuth':>9} | {'TrAuth':>9} | {'ms':>7} | {'Gas':>10}"
            )

        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            futs = {ex.submit(_evaluate_one_batch, t): t["batch"]["batch_id"] for t in tasks}
            done = 0
            for fut in as_completed(futs):
                res = fut.result()
                results_by_id[res["batch_id"]] = res
                done += 1
                if verbose_each:
                    act = res["actual"]
                    print(
                        f"{res['batch_id']:<18} | {res['ops']:>3} | "
                        f"{act['admissible']:>3}/{act['impeded']:<3}/{act['indeterminate']:<3} | "
                        f"{res['transfers_matched']:>3}/{res['transfers_total']:<3} | "
                        f"{res['overlaps']:>3}/{res['orphans']:<3} | "
                        f"{res['authorize_matched']:>4}/{res['authorize_checked']:<4} | "
                        f"{res['transfer_authorize_matched']:>4}/{res['transfer_authorize_checked']:<4} | "
                        f"{res['diag_ms']:>7.1f} | {res['gas_consumed']:>10}"
                    )
                elif done % 100 == 0 or done == len(tasks):
                    elapsed = time.perf_counter() - t_wall_start
                    print(f"Progress: {done}/{len(tasks)} batches evaluated ({elapsed:.1f}s)...")
                if res["mismatches"]:
                    print(
                        f"  [MISMATCH in {res['batch_id']}]: {res['mismatches'][:3]}",
                        file=sys.stderr,
                    )

        wall_s = round(time.perf_counter() - t_wall_start, 3)

    ordered_results = [results_by_id[b["batch_id"]] for b in batches]

    total_records = 0
    total_tripartition_matched = 0
    total_transfers = 0
    total_transfers_matched = 0
    total_authorize_checked = 0
    total_authorize_matched = 0
    total_tr_auth_checked = 0
    total_tr_auth_matched = 0
    total_overlaps = 0
    total_orphans = 0
    total_gas = 0
    all_batch_ms: list[float] = []
    all_rss_mb: list[float] = []
    all_mismatches: list[dict] = []

    by_jurisdiction: dict[str, dict] = defaultdict(
        lambda: {
            "records": 0,
            "batches": 0,
            "tri_matched": 0,
            "transfers_total": 0,
            "transfers_matched": 0,
            "overlaps": 0,
            "orphans": 0,
            "authorize_checked": 0,
            "authorize_matched": 0,
            "transfer_authorize_checked": 0,
            "transfer_authorize_matched": 0,
            "batch_ms": [],
            "auth_ms": [],
            "rss_mb": [],
            "gas": 0,
            "expected_tripartition": {"admissible": 0, "impeded": 0, "indeterminate": 0},
            "actual_tripartition": {"admissible": 0, "impeded": 0, "indeterminate": 0},
        }
    )

    by_family: dict[str, dict] = defaultdict(
        lambda: {
            "records": 0,
            "tripartition_matched": 0,
            "transfers_total": 0,
            "transfers_matched": 0,
            "authorize_checked": 0,
            "authorize_matched": 0,
            "transfer_authorize_checked": 0,
            "transfer_authorize_matched": 0,
        }
    )

    for res in ordered_results:
        reg = res["jurisdiction"]
        total_records += res["ops"]
        total_tripartition_matched += res["tripartition_matched"]
        total_transfers += res["transfers_total"]
        total_transfers_matched += res["transfers_matched"]
        total_authorize_checked += res["authorize_checked"]
        total_authorize_matched += res["authorize_matched"]
        total_tr_auth_checked += res["transfer_authorize_checked"]
        total_tr_auth_matched += res["transfer_authorize_matched"]
        total_overlaps += res["overlaps"]
        total_orphans += res["orphans"]
        total_gas += res["gas_consumed"]
        all_batch_ms.append(res["diag_ms"])
        all_rss_mb.append(res["rss_mb"])
        all_mismatches.extend(res["mismatches"])

        js = by_jurisdiction[reg]
        js["records"] += res["ops"]
        js["batches"] += 1
        js["tri_matched"] += res["tripartition_matched"]
        js["transfers_total"] += res["transfers_total"]
        js["transfers_matched"] += res["transfers_matched"]
        js["overlaps"] += res["overlaps"]
        js["orphans"] += res["orphans"]
        js["authorize_checked"] += res["authorize_checked"]
        js["authorize_matched"] += res["authorize_matched"]
        js["transfer_authorize_checked"] += res["transfer_authorize_checked"]
        js["transfer_authorize_matched"] += res["transfer_authorize_matched"]
        js["batch_ms"].append(res["diag_ms"])
        js["auth_ms"].extend(res["auth_ms"])
        js["rss_mb"].append(res["rss_mb"])
        js["gas"] += res["gas_consumed"]
        for k in ("admissible", "impeded", "indeterminate"):
            js["expected_tripartition"][k] += res["expected"][k]
            js["actual_tripartition"][k] += res["actual"][k]

        for fam, fstat in res["family_stats"].items():
            gf = by_family[fam]
            gf["records"] += fstat["records"]
            gf["tripartition_matched"] += fstat["tri_matched"]
            gf["transfers_total"] += fstat["transfers_total"]
            gf["transfers_matched"] += fstat["transfers_matched"]
            gf["authorize_checked"] += fstat["auth_checked"]
            gf["authorize_matched"] += fstat["auth_matched"]
            gf["transfer_authorize_checked"] += fstat["tr_auth_checked"]
            gf["transfer_authorize_matched"] += fstat["tr_auth_matched"]

    jurisdiction_summary = {}
    for reg, js in sorted(by_jurisdiction.items()):
        jurisdiction_summary[reg] = {
            "records": js["records"],
            "batches": js["batches"],
            "tripartition_matched": js["tri_matched"],
            "transfers_total": js["transfers_total"],
            "transfers_matched": js["transfers_matched"],
            "overlaps": js["overlaps"],
            "orphans": js["orphans"],
            "authorize_checked": js["authorize_checked"],
            "authorize_matched": js["authorize_matched"],
            "transfer_authorize_checked": js["transfer_authorize_checked"],
            "transfer_authorize_matched": js["transfer_authorize_matched"],
            "batch_ms_median": round(statistics.median(js["batch_ms"]), 2),
            "batch_ms_p95": _percentile(js["batch_ms"], 0.95),
            "auth_ms_median": round(statistics.median(js["auth_ms"]), 2) if js["auth_ms"] else 0.0,
            "max_rss_mb": max(js["rss_mb"]),
            "total_gas": js["gas"],
            "expected_tripartition": js["expected_tripartition"],
            "actual_tripartition": js["actual_tripartition"],
        }

    report = {
        "schema_version": 2,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "host": {
            "platform": platform.platform(),
            "python_version": platform.python_version(),
            "workers": args.workers,
        },
        "sealed_package": {"version": pkg_version, "release_id": release_id},
        "summary": {
            "total_records": total_records,
            "total_batches": len(batches),
            "wall_s": wall_s,
            "ops_per_sec": round(total_records / wall_s, 2) if wall_s > 0 else 0.0,
            "tripartition_records_matched": total_tripartition_matched,
            "transfers_total": total_transfers,
            "transfers_matched": total_transfers_matched,
            "total_overlaps": total_overlaps,
            "total_orphans": total_orphans,
            "authorize_checked": total_authorize_checked,
            "authorize_matched": total_authorize_matched,
            "transfer_authorize_checked": total_tr_auth_checked,
            "transfer_authorize_matched": total_tr_auth_matched,
            "total_gas": total_gas,
            "batch_ms_median": round(statistics.median(all_batch_ms), 2) if all_batch_ms else 0.0,
            "batch_ms_p95": _percentile(all_batch_ms, 0.95),
            "max_rss_mb": max(all_rss_mb) if all_rss_mb else 0.0,
        },
        "by_jurisdiction": jurisdiction_summary,
        "by_scenario_family": dict(sorted(by_family.items())),
        "mismatches": all_mismatches[:50],
    }
    Path(args.json_out).write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(
        f"\nSUMMARY ({wall_s}s, {report['summary']['ops_per_sec']} ops/s): "
        f"tripartition={total_tripartition_matched}/{total_records}, "
        f"transfers={total_transfers_matched}/{total_transfers}, "
        f"auth_op={total_authorize_matched}/{total_authorize_checked}, "
        f"auth_tr={total_tr_auth_matched}/{total_tr_auth_checked}, "
        f"overlaps={total_overlaps}, orphans={total_orphans}, "
        f"gas={total_gas:,}, max_rss={report['summary']['max_rss_mb']} MB -> {args.json_out}"
    )

    ok = (
        total_tripartition_matched == total_records
        and total_transfers_matched == total_transfers
        and total_authorize_matched == total_authorize_checked
        and total_tr_auth_matched == total_tr_auth_checked
        and total_overlaps == 0
        and total_orphans == 0
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
