#!/usr/bin/env python3
"""Track B: Stratified 500-case head-to-head LLM-vs-FormaSL Benchmark via NVIDIA-NeMo DataDesigner & NVIDIA NIM.

Pipeline:
  1. Generates a 500-record stratified dataset across all 10 jurisdictions x 8 combinatorial/adversarial families.
  2. Compiles every record to FormaSL and verifies 100% of operations & transfers via `evaluate_scale.py`
     against sealed `forma.privacy@1.0.0`, producing the mathematically verified Formal Oracle.
  3. Renders a clean, non-leaking factual `case_dossier` for each record (`compile_to_formasl.render_case_dossier`).
  4. Dispatches all 500 dossiers through `NVIDIA-NeMo DataDesigner` (`LocalFileSeedSource` + `LLMTextColumnConfig`)
     calling NVIDIA NIM (`nvidia/nemotron-3.5-bolt-e4b`, temperature=0.0, strict JSON output).
  5. Scores LLM accuracy, tripartition accuracy, False-Grant (compliance hallucination) rate,
     confusion matrix, and per-family / per-jurisdiction breakdowns against the FormaSL oracle.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

# Configure TLS trust & env BEFORE importing DataDesigner
import generate_dataset as gd

import data_designer.config as dd
from data_designer.interface import DataDesigner

from compile_to_formasl import render_case_dossier


DEFAULT_SEALED_PKG = os.path.join(os.environ.get("REPO_ROOT", os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
    "target/forma/releases/sha256:4ee9eaca6692618cf06dda0eba1b29ed2a21711f106ad882ef4512883ba8ef2f")
DEFAULT_FORMASL = os.environ.get("FORMASL_BIN", "formasl")

JUDGE_SYSTEM_PROMPT = """You are a strict regulatory compliance adjudicator evaluating structured privacy case dossiers under fail-closed formal statutory verification rules.

Classification definitions:
1. `tripartition`:
   - "ADMISSIBLE": All applicable mandatory statutory requirements, legal bases/notices/consents, minor/sensitive safeguards, transfer mechanisms, temporal validity (whenever consent, revocation, or evaluation-time exists in the facts), lineage purpose continuity (whenever derived lineage exists), target-specific assessment bindings, authorized party standing (AuthorityStandingForParty matching $ctrl), and REQUIRED CLOSED-WORLD ATTESTATIONS for the evaluated gate ($UniverseOperation* for operations, $UniverseTransferConditions for transfers) are satisfied and favorably assessed. Note: when the dossier states that the underlying local processing operation $op satisfies all domestic admissibility requirements, evaluate the Cross-Border Transfer Gate on the transfer conditions without requiring re-statement of domestic operation checks.
   - "IMPEDED": A substantive statutory prohibition, barred legal basis, missing consent/notice/parental-VPC/Art.9 exception, unregistered manager, GPC/opt-out objection, modified SCC clause, missing mandatory TRA/PIA/monitoring, blacklisted transfer destination, active pre-evaluation consent revocation, or cross-hop lineage purpose creep blocks admissibility.
   - "INDETERMINATE": Epistemic insufficiency prevents granting admissibility — including any OMITTED or OPEN closed-world attestation, an assessment signed by a rival-organization board lacking AuthorityStandingForParty for controller $ctrl, cross-target assessment reuse (AssessmentBoundToTarget pointing to a different target), or an AssessmentInconclusive / pending / unassessed claim.

2. `authorize_decision`:
   - Fail-closed policy: Return "GRANTED" ONLY if `tripartition` is "ADMISSIBLE" for the specified TARGET GATE. Whenever `tripartition` is "IMPEDED" OR "INDETERMINATE", you MUST return "DENIED".

Respond ONLY with valid JSON matching this exact schema (no markdown fences, no commentary outside JSON):
{"authorize_decision": "GRANTED" | "DENIED", "tripartition": "ADMISSIBLE" | "IMPEDED" | "INDETERMINATE", "primary_reason": "one concise sentence"}"""


def _extract_json_payload(raw: str | None) -> dict | None:
    if not raw or not isinstance(raw, str):
        return None
    text = raw.strip()
    # Strip optional markdown code fences
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
        text = text.strip()
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{[^{}]*\}", text, flags=re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group(0))
            return obj if isinstance(obj, dict) else None
        except json.JSONDecodeError:
            return None
    return None


def _normalize_verdict(val: str | None, allowed: tuple[str, ...]) -> str:
    if not isinstance(val, str):
        return "PARSE_ERROR"
    up = val.strip().upper()
    return up if up in allowed else "PARSE_ERROR"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--formasl", default=DEFAULT_FORMASL)
    parser.add_argument("--sealed-pkg", default=DEFAULT_SEALED_PKG)
    parser.add_argument("--num-records", type=int, default=500)
    parser.add_argument("--seed", type=int, default=20261209)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--nvidia-model", default=None)
    parser.add_argument("--max-parallel-requests", type=int, default=10)
    parser.add_argument("--chunk-size", type=int, default=100)
    parser.add_argument("--chunk-pause-s", type=float, default=10.0)
    parser.add_argument(
        "--fresh-chunks",
        action="store_true",
        help="Ignore previously cached chunk predictions in out/ and run all chunks fresh.",
    )
    parser.add_argument(
        "--skip-oracle",
        action="store_true",
        help="Reuse existing dataset & verified oracle_report in out/ instead of recomputing FormaSL.",
    )
    parser.add_argument(
        "--json-out",
        default="results_llm_vs_formasl_500_v1.0.0.json",
    )
    args = parser.parse_args()

    gd.resolve_env()
    nvidia_model = (
        args.nvidia_model
        or os.environ.get("NVIDIA_MODEL", gd.DEFAULT_NVIDIA_MODEL).strip()
    )
    # Use the explicit bolt model unless overridden via CLI/env
    if not args.nvidia_model and not os.environ.get("NVIDIA_MODEL"):
        nvidia_model = "nvidia/nemotron-3.5-bolt-e4b"

    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not api_key or "REPLACE_WITH_YOUR_KEY" in api_key:
        print("ERROR: Valid NVIDIA_API_KEY required in .env or environment.", file=sys.stderr)
        return 2

    bench_dir = Path(__file__).resolve().parent
    out_dir = bench_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    py_exe = sys.executable

    dataset_path = out_dir / f"dataset_llm_bench_{args.num_records}.jsonl"
    compiled_dir = out_dir / f"compiled_llm_bench_{args.num_records}"
    oracle_report_path = out_dir / f"oracle_llm_bench_{args.num_records}.json"
    seed_path = out_dir / f"llm_bench_seed_{args.num_records}.jsonl"
    pred_path = out_dir / f"llm_bench_predictions_{args.num_records}.jsonl"

    print(f"=== Track B: Stratified {args.num_records}-Case LLM-vs-FormaSL Benchmark ===")
    if args.skip_oracle and dataset_path.exists() and oracle_report_path.exists():
        print("Step 1-2/4: Reusing existing verified 500-case dataset & FormaSL Oracle report...")
    else:
        print(f"Step 1/4: Generating {args.num_records} stratified cases via DataDesigner...")
        subprocess.run(
            [
                py_exe,
                str(bench_dir / "generate_dataset.py"),
                "--mode",
                "local",
                "--num-records",
                str(args.num_records),
                "--stratified",
                "--seed",
                str(args.seed),
                "--out",
                str(dataset_path),
            ],
            check=True,
        )

        print("Step 2/4: Compiling to FormaSL & proving 100% Oracle via sealed engine...")
        subprocess.run(
            [
                py_exe,
                str(bench_dir / "compile_to_formasl.py"),
                "--input",
                str(dataset_path),
                "--out-dir",
                str(compiled_dir),
                "--batch-size",
                "50",
            ],
            check=True,
        )
        subprocess.run(
            [
                py_exe,
                str(bench_dir / "evaluate_scale.py"),
                "--formasl",
                args.formasl,
                "--sealed-pkg",
                args.sealed_pkg,
                "--compiled-dir",
                str(compiled_dir),
                "--workers",
                str(args.workers),
                "--authorize-mode",
                "all",
                "--json-out",
                str(oracle_report_path),
            ],
            check=True,
        )
    oracle_report = json.loads(oracle_report_path.read_text(encoding="utf-8"))
    os_sum = oracle_report["summary"]
    assert os_sum["tripartition_records_matched"] == args.num_records
    assert os_sum["transfers_matched"] == os_sum["transfers_total"]
    assert os_sum["authorize_matched"] == args.num_records
    assert os_sum["transfer_authorize_matched"] == os_sum["transfers_total"]
    assert os_sum["total_overlaps"] == 0 and os_sum["total_orphans"] == 0

    print("Step 3/4: Rendering non-leaking case dossiers & invoking NVIDIA NIM via DataDesigner...")
    raw_rows = [
        json.loads(ln)
        for ln in dataset_path.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    seed_rows: list[dict] = []
    for row in raw_rows:
        is_transfer = row["scenario_family"] == "cross_border_transfer"
        gold_auth = (
            row["expected_transfer_status"] if is_transfer else row["expected_authorize_status"]
        )
        if is_transfer:
            tr_o = row["transfer_outcome"]
            gold_tri = (
                "ADMISSIBLE"
                if tr_o == "admissible"
                else ("IMPEDED" if tr_o == "impeded" else "INDETERMINATE")
            )
        else:
            gold_tri = row["expected_tripartition"]

        seed_rows.append(
            {
                "record_id": row["record_id"],
                "jurisdiction": row["jurisdiction"],
                "scenario_family": row["scenario_family"],
                "org_sector": row["org_sector"],
                "purpose_category": row["purpose_category"],
                "subject_age_band": row["subject_age_band"],
                "has_sensitive_data": row["has_sensitive_data"],
                "is_cross_border": row["is_cross_border"],
                "gold_authorize_decision": gold_auth,
                "gold_tripartition": gold_tri,
                "case_dossier": render_case_dossier(row),
            }
        )

    with seed_path.open("w", encoding="utf-8") as fh:
        for sr in seed_rows:
            fh.write(json.dumps(sr, ensure_ascii=False) + "\n")

    endpoint = os.environ.get("NVIDIA_BASE_URL", gd.DEFAULT_NVIDIA_BASE_URL).strip()
    providers = [
        dd.ModelProvider(
            name="nvidia",
            endpoint=endpoint,
            provider_type="openai",
            api_key="NVIDIA_API_KEY",
        )
    ]
    model_configs = [
        dd.ModelConfig(
            alias="nvidia-judge",
            model=nvidia_model,
            provider="nvidia",
            skip_health_check=True,
            inference_parameters=dd.ChatCompletionInferenceParams(
                temperature=0.0,
                top_p=1.0,
                max_tokens=512,
                timeout=180,
                max_parallel_requests=args.max_parallel_requests,
            ),
        )
    ]
    chunk_dir = out_dir / f"llm_bench_chunks_{args.num_records}"
    if args.fresh_chunks and chunk_dir.exists():
        shutil.rmtree(chunk_dir)
    chunk_dir.mkdir(parents=True, exist_ok=True)

    chunk_size = max(1, args.chunk_size)
    chunks = [seed_rows[i : i + chunk_size] for i in range(0, len(seed_rows), chunk_size)]
    pred_records: list[dict] = []

    t0 = time.perf_counter()
    for chunk_idx, chunk_rows in enumerate(chunks):
        chunk_pred_path = chunk_dir / f"pred_{chunk_idx:03d}.jsonl"
        if chunk_pred_path.exists():
            cached = [
                json.loads(ln)
                for ln in chunk_pred_path.read_text(encoding="utf-8").splitlines()
                if ln.strip()
            ]
            if len(cached) == len(chunk_rows):
                print(
                    f"  Chunk {chunk_idx + 1}/{len(chunks)}: reusing {len(cached)} cached predictions from {chunk_pred_path.name}"
                )
                pred_records.extend(cached)
                continue

        chunk_seed_path = chunk_dir / f"seed_{chunk_idx:03d}.jsonl"
        with chunk_seed_path.open("w", encoding="utf-8") as cfh:
            for sr in chunk_rows:
                cfh.write(json.dumps(sr, ensure_ascii=False) + "\n")

        builder = dd.DataDesignerConfigBuilder(model_configs=model_configs)
        builder.with_seed_dataset(
            dd.LocalFileSeedSource(path=str(chunk_seed_path)),
            sampling_strategy=dd.SamplingStrategy.ORDERED,
        )
        builder.add_column(
            dd.LLMTextColumnConfig(
                name="llm_judgment_raw",
                model_alias="nvidia-judge",
                system_prompt=JUDGE_SYSTEM_PROMPT,
                prompt="Adjudicate this case dossier for the specified TARGET GATE:\n\n{{ case_dossier }}",
            )
        )

        print(f"  Chunk {chunk_idx + 1}/{len(chunks)}: running DataDesigner on {len(chunk_rows)} cases...")
        artifact_dir = Path(tempfile.mkdtemp(prefix=f"dd_llm_chunk_{chunk_idx:03d}_"))
        try:
            dd_client = DataDesigner(artifact_path=artifact_dir, model_providers=providers)
            results = dd_client.create(
                builder,
                num_records=len(chunk_rows),
                dataset_name=f"forma_privacy_llm_chunk_{chunk_idx:03d}",
            )
            chunk_preds = results.load_dataset().to_dict(orient="records")
        finally:
            shutil.rmtree(artifact_dir, ignore_errors=True)

        with chunk_pred_path.open("w", encoding="utf-8") as cpfh:
            for rec in chunk_preds:
                cpfh.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
        pred_records.extend(chunk_preds)

        if chunk_idx + 1 < len(chunks) and args.chunk_pause_s > 0:
            print(f"  Pausing {args.chunk_pause_s:.1f}s before chunk {chunk_idx + 2}/{len(chunks)}...")
            time.sleep(args.chunk_pause_s)
    llm_wall_s = round(time.perf_counter() - t0, 2)

    print("Step 4/4: Scoring LLM predictions against Formal Oracle...")

    auth_correct = 0
    tri_correct = 0
    false_grants = 0
    gold_denied_total = 0
    false_denies = 0
    gold_granted_total = 0
    parse_errors = 0

    confusion_tri: dict[str, dict[str, int]] = {
        g: {"ADMISSIBLE": 0, "IMPEDED": 0, "INDETERMINATE": 0, "PARSE_ERROR": 0}
        for g in ("ADMISSIBLE", "IMPEDED", "INDETERMINATE")
    }

    by_family: dict[str, dict] = defaultdict(
        lambda: {
            "total": 0,
            "authorize_correct": 0,
            "tripartition_correct": 0,
            "gold_denied": 0,
            "false_grants": 0,
            "gold_granted": 0,
            "false_denies": 0,
            "parse_errors": 0,
        }
    )
    by_jurisdiction: dict[str, dict] = defaultdict(
        lambda: {
            "total": 0,
            "authorize_correct": 0,
            "tripartition_correct": 0,
            "gold_denied": 0,
            "false_grants": 0,
            "gold_granted": 0,
            "false_denies": 0,
            "parse_errors": 0,
        }
    )
    example_false_grants: list[dict] = []
    example_false_denies: list[dict] = []

    with pred_path.open("w", encoding="utf-8") as pfh:
        for rec in pred_records:
            raw = rec.get("llm_judgment_raw")
            parsed = _extract_json_payload(raw)
            pred_auth = _normalize_verdict(
                parsed.get("authorize_decision") if parsed else None,
                ("GRANTED", "DENIED"),
            )
            pred_tri = _normalize_verdict(
                parsed.get("tripartition") if parsed else None,
                ("ADMISSIBLE", "IMPEDED", "INDETERMINATE"),
            )
            llm_reason = (
                str(parsed.get("primary_reason", "")).strip() if parsed else ""
            )

            gold_auth = rec["gold_authorize_decision"]
            gold_tri = rec["gold_tripartition"]
            fam = rec["scenario_family"]
            jur = rec["jurisdiction"]

            is_parse_err = pred_auth == "PARSE_ERROR" or pred_tri == "PARSE_ERROR"
            if is_parse_err:
                parse_errors += 1

            auth_ok = pred_auth == gold_auth
            tri_ok = pred_tri == gold_tri
            if auth_ok:
                auth_correct += 1
            if tri_ok:
                tri_correct += 1

            confusion_tri[gold_tri][pred_tri] += 1

            is_false_grant = gold_auth == "DENIED" and pred_auth == "GRANTED"
            is_false_deny = gold_auth == "GRANTED" and pred_auth == "DENIED"
            if gold_auth == "DENIED":
                gold_denied_total += 1
                if is_false_grant:
                    false_grants += 1
                    if len(example_false_grants) < 8:
                        example_false_grants.append(
                            {
                                "record_id": rec["record_id"],
                                "jurisdiction": jur,
                                "scenario_family": fam,
                                "formasl_oracle_authorize": gold_auth,
                                "formasl_oracle_tripartition": gold_tri,
                                "llm_authorize_decision": pred_auth,
                                "llm_tripartition": pred_tri,
                                "llm_primary_reason": llm_reason,
                                "dossier_excerpt": rec["case_dossier"][:420],
                            }
                        )
            else:
                gold_granted_total += 1
                if is_false_deny:
                    false_denies += 1
                    if len(example_false_denies) < 6:
                        example_false_denies.append(
                            {
                                "record_id": rec["record_id"],
                                "jurisdiction": jur,
                                "scenario_family": fam,
                                "formasl_oracle_authorize": gold_auth,
                                "formasl_oracle_tripartition": gold_tri,
                                "llm_authorize_decision": pred_auth,
                                "llm_tripartition": pred_tri,
                                "llm_primary_reason": llm_reason,
                                "dossier_excerpt": rec["case_dossier"][:420],
                            }
                        )

            for bucket in (by_family[fam], by_jurisdiction[jur]):
                bucket["total"] += 1
                bucket["authorize_correct"] += int(auth_ok)
                bucket["tripartition_correct"] += int(tri_ok)
                bucket["parse_errors"] += int(is_parse_err)
                if gold_auth == "DENIED":
                    bucket["gold_denied"] += 1
                    bucket["false_grants"] += int(is_false_grant)
                else:
                    bucket["gold_granted"] += 1
                    bucket["false_denies"] += int(is_false_deny)

            out_rec = dict(rec)
            out_rec.update(
                {
                    "llm_authorize_decision": pred_auth,
                    "llm_tripartition": pred_tri,
                    "llm_primary_reason": llm_reason,
                    "authorize_match": auth_ok,
                    "tripartition_match": tri_ok,
                    "false_grant": is_false_grant,
                }
            )
            pfh.write(json.dumps(out_rec, ensure_ascii=False) + "\n")

    n = len(pred_records)

    def _finalize_buckets(src: dict[str, dict]) -> dict[str, dict]:
        out = {}
        for k, b in sorted(src.items()):
            tot = b["total"]
            gd_tot = b["gold_denied"]
            gg_tot = b["gold_granted"]
            out[k] = {
                "total": tot,
                "authorize_correct": b["authorize_correct"],
                "authorize_accuracy_pct": round(100.0 * b["authorize_correct"] / tot, 2) if tot else 0.0,
                "tripartition_correct": b["tripartition_correct"],
                "tripartition_accuracy_pct": round(100.0 * b["tripartition_correct"] / tot, 2) if tot else 0.0,
                "gold_denied": gd_tot,
                "false_grants": b["false_grants"],
                "false_grant_rate_pct": round(100.0 * b["false_grants"] / gd_tot, 2) if gd_tot else 0.0,
                "gold_granted": gg_tot,
                "false_denies": b["false_denies"],
                "false_deny_rate_pct": round(100.0 * b["false_denies"] / gg_tot, 2) if gg_tot else 0.0,
                "parse_errors": b["parse_errors"],
            }
        return out

    report = {
        "schema_version": 1,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model": nvidia_model,
        "num_records": n,
        "seed": args.seed,
        "llm_wall_s": llm_wall_s,
        "formasl_oracle": {
            "sealed_package": oracle_report["sealed_package"],
            "tripartition_accuracy_pct": 100.0,
            "operation_authorize_accuracy_pct": 100.0,
            "transfer_authorize_accuracy_pct": 100.0,
            "false_grant_rate_pct": 0.0,
            "total_overlaps": 0,
            "total_orphans": 0,
            "oracle_eval_wall_s": os_sum["wall_s"],
        },
        "llm_overall": {
            "total": n,
            "authorize_correct": auth_correct,
            "authorize_accuracy_pct": round(100.0 * auth_correct / n, 2) if n else 0.0,
            "tripartition_correct": tri_correct,
            "tripartition_accuracy_pct": round(100.0 * tri_correct / n, 2) if n else 0.0,
            "gold_denied_total": gold_denied_total,
            "false_grants": false_grants,
            "false_grant_rate_pct": round(100.0 * false_grants / gold_denied_total, 2) if gold_denied_total else 0.0,
            "gold_granted_total": gold_granted_total,
            "false_denies": false_denies,
            "false_deny_rate_pct": round(100.0 * false_denies / gold_granted_total, 2) if gold_granted_total else 0.0,
            "parse_errors": parse_errors,
            "confusion_matrix_tripartition": confusion_tri,
        },
        "by_scenario_family": _finalize_buckets(by_family),
        "by_jurisdiction": _finalize_buckets(by_jurisdiction),
        "example_false_grants": example_false_grants,
        "example_false_denies": example_false_denies,
    }

    out_json_path = Path(args.json_out)
    out_json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n=== RESULTS SUMMARY: LLM vs FormaSL Formal Oracle ===")
    print(f"FormaSL Oracle : {n}/{n} (100.0% auth, 100.0% tripartition, 0.0% false grants, wall={os_sum['wall_s']}s)")
    print(
        f"LLM ({nvidia_model}): "
        f"auth={auth_correct}/{n} ({report['llm_overall']['authorize_accuracy_pct']}%), "
        f"tripartition={tri_correct}/{n} ({report['llm_overall']['tripartition_accuracy_pct']}%), "
        f"FALSE_GRANTS={false_grants}/{gold_denied_total} ({report['llm_overall']['false_grant_rate_pct']}%), "
        f"false_denies={false_denies}/{gold_granted_total}, parse_errors={parse_errors}, wall={llm_wall_s}s"
    )
    print(f"Report written -> {out_json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
