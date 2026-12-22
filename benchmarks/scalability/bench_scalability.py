#!/usr/bin/env python3
"""Reproducible exploratory scalability benchmark for sealed forma.privacy packages."""

import argparse
from datetime import datetime, timezone
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time


def build_ops_fsl(n_ops: int, subjects_per_op: int = 2) -> tuple[str, int]:
    """Generate a synthetic n-operation LGPD world (50% admissible, 50% creep-blocked)."""
    lines = [
        "module bench::scale::ops {",
        "    import std::world::party",
        "    import std::world::observation",
        "    import std::world::time",
        "    import forma::privacy::core::foundation",
        "    import forma::privacy::core::roles",
        "    import forma::privacy::core::data",
        "    import forma::privacy::core::processing",
        "    import forma::privacy::core::basis",
        "    import forma::privacy::rules::lineage_continuity",
        "    import forma::privacy::rules::basis_evaluation",
        "    import forma::privacy::br::lgpd::sources",
        "    import forma::privacy::br::lgpd::legal_bases",
        "",
        "    assert claim role_c : forma::privacy::core::foundation::RoleDesignatesController(privacy_role: $role_controller) { by : $reg }",
        "    assert claim auth_b : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_1, scope: $ScopeBasisAssessment) { by : $reg }",
        "    assert claim auth_c : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_1, scope: $ScopeWorldClosure) { by : $reg }",
        "    assert claim st_1 : forma::privacy::core::foundation::AuthorityStandingForParty(authority: $board_1, governed_party: $ctrl_1) { by : $reg }",
    ]
    expected_admissible = 0
    for i in range(n_ops):
        op = f"$op_{i}"
        d = f"$d_{i}"
        b = f"$b_{i}"
        pm = f"$pm_{i}"
        ass = f"$ass_{i}"
        is_adm = (i % 2 == 0)
        if is_adm:
            expected_admissible += 1
        purp_op = "$p_service" if is_adm else "$p_incompatible_ads"
        lines.append(
            f"    assert claim d_pb_{i} : forma::privacy::core::processing::DatumBoundToPurpose(datum: {d}, purpose: $p_service) {{ by : $reg }}"
        )
        lines.append(
            f"    assert claim d_cl_{i} : forma::privacy::core::foundation::WorldClosureAttestation(target: {d}, universe: $UniverseDatumSubjects, authority: $board_1, closure_basis: $cb) {{ by : $board_1 }}"
        )
        for s_idx in range(subjects_per_op):
            lines.append(
                f"    assert claim d_sb_{i}_{s_idx} : forma::privacy::core::data::RelatesToDataSubject(datum: {d}, subject: $s_{i}_{s_idx}) {{ by : $reg }}"
            )
        lines.append(
            f"    assert claim op_r_{i} : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl_1, privacy_role: $role_controller, operation: {op}) {{ by : $reg }}"
        )
        lines.append(
            f"    assert claim op_d_{i} : forma::privacy::core::processing::OperationProcessesDatum(operation: {op}, datum: {d}) {{ by : $reg }}"
        )
        lines.append(
            f"    assert claim op_p_{i} : forma::privacy::core::processing::OperationHasPurpose(operation: {op}, purpose: {purp_op}) {{ by : $reg }}"
        )
        lines.append(
            f"    assert claim op_cd_{i} : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationData, authority: $board_1, closure_basis: $cb) {{ by : $board_1 }}"
        )
        lines.append(
            f"    assert claim op_cs_{i} : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationSubjects, authority: $board_1, closure_basis: $cb) {{ by : $board_1 }}"
        )
        lines.append(
            f"    assert claim op_cp_{i} : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationPurposes, authority: $board_1, closure_basis: $cb) {{ by : $board_1 }}"
        )
        lines.append(
            f"    assert claim op_b_{i} : forma::privacy::core::foundation::BasisClaimedForOperation(operation: {op}, basis: {b}, permission: {pm}) {{ by : $reg }}"
        )
        lines.append(
            f"    assert claim op_k_{i} : forma::privacy::core::basis::BasisHasKind(basis: {b}, kind: $LgpdArt7LegalObligation) {{ by : $reg }}"
        )
        lines.append(
            f"    assert claim op_s_{i} : forma::privacy::core::basis::BasisSupportedByAssessment(basis: {b}, operation: {op}, assessment: {ass}) {{ by : $board_1 }}"
        )
        lines.append(
            f"    assert claim op_by_{i} : std::world::observation::AssessedBy(assessment: {ass}, assessor: $board_1) {{ by : $board_1 }}"
        )
        lines.append(
            f"    assert claim op_v_{i} : std::world::observation::AssessmentValue(assessment: {ass}, assessment_value: $AssessmentFavorable) {{ by : $board_1 }}"
        )

    lines += [
        "    infer BatchAdmissible() using forma::privacy::core::foundation::PrivacyCoreBasis {",
        "        goal forma::privacy::br::lgpd::legal_bases::LgpdOperationAdmissible(operation: ?op, controller: ?c, basis: ?b)",
        "    }",
        "}",
    ]
    return "\n".join(lines), expected_admissible


def build_lineage_fsl(hops: int) -> str:
    """Generate a linear derivation chain of `hops` unmasked DerivedFromDatum edges."""
    lines = [
        "module bench::scale::lineage {",
        "    import std::world::party",
        "    import std::world::observation",
        "    import forma::privacy::core::foundation",
        "    import forma::privacy::core::data",
        "    import forma::privacy::core::processing",
        "    import forma::privacy::core::basis",
        "    import forma::privacy::rules::lineage_continuity",
        "    import forma::privacy::rules::basis_evaluation",
        "    import forma::privacy::br::lgpd::sources",
        "    import forma::privacy::br::lgpd::legal_bases",
        "",
        "    assert claim role_c : forma::privacy::core::foundation::RoleDesignatesController(privacy_role: $role_controller) { by : $reg }",
        "    assert claim auth_b : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_1, scope: $ScopeBasisAssessment) { by : $reg }",
        "    assert claim auth_c : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_1, scope: $ScopeWorldClosure) { by : $reg }",
        "    assert claim st_1 : forma::privacy::core::foundation::AuthorityStandingForParty(authority: $board_1, governed_party: $ctrl_1) { by : $reg }",
        "    assert claim root_sb : forma::privacy::core::data::RelatesToDataSubject(datum: $d_hop_0, subject: $s_root) { by : $reg }",
        "    assert claim root_pb : forma::privacy::core::processing::DatumBoundToPurpose(datum: $d_hop_0, purpose: $p_care) { by : $reg }",
        "    assert claim root_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_hop_0, universe: $UniverseDatumSubjects, authority: $board_1, closure_basis: $cb) { by : $board_1 }",
    ]
    for h in range(1, hops + 1):
        lines.append(
            f"    assert claim hop_{h} : forma::privacy::core::data::DerivedFromDatum(derived_datum: $d_hop_{h}, source_datum: $d_hop_{h - 1}) {{ by : $pipe }}"
        )

    leaf = f"$d_hop_{hops}"
    lines += [
        f"    assert claim op_ok_r : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl_1, privacy_role: $role_controller, operation: $op_ok) {{ by : $reg }}",
        f"    assert claim op_ok_d : forma::privacy::core::processing::OperationProcessesDatum(operation: $op_ok, datum: {leaf}) {{ by : $reg }}",
        "    assert claim op_ok_p : forma::privacy::core::processing::OperationHasPurpose(operation: $op_ok, purpose: $p_care) { by : $reg }",
        "    assert claim op_ok_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_ok, universe: $UniverseOperationData, authority: $board_1, closure_basis: $cb) { by : $board_1 }",
        "    assert claim op_ok_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_ok, universe: $UniverseOperationSubjects, authority: $board_1, closure_basis: $cb) { by : $board_1 }",
        "    assert claim op_ok_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_ok, universe: $UniverseOperationPurposes, authority: $board_1, closure_basis: $cb) { by : $board_1 }",
        "    assert claim op_ok_b : forma::privacy::core::foundation::BasisClaimedForOperation(operation: $op_ok, basis: $b_ok, permission: $pm_ok) { by : $reg }",
        "    assert claim op_ok_k : forma::privacy::core::basis::BasisHasKind(basis: $b_ok, kind: $LgpdArt7LegalObligation) { by : $reg }",
        "    assert claim op_ok_s : forma::privacy::core::basis::BasisSupportedByAssessment(basis: $b_ok, operation: $op_ok, assessment: $ass_ok) { by : $board_1 }",
        "    assert claim op_ok_by : std::world::observation::AssessedBy(assessment: $ass_ok, assessor: $board_1) { by : $board_1 }",
        "    assert claim op_ok_v : std::world::observation::AssessmentValue(assessment: $ass_ok, assessment_value: $AssessmentFavorable) { by : $board_1 }",
        "",
        "    infer LeafAdmissible() using forma::privacy::core::foundation::PrivacyCoreBasis {",
        '        goal forma::privacy::br::lgpd::legal_bases::LgpdOperationAdmissible(operation: "op_ok", controller: ?c, basis: ?b)',
        "    }",
        "}",
    ]
    return "\n".join(lines)


def build_diagnostics_fsl(n_ops: int, subjects_per_op: int = 2) -> tuple[str, tuple[int, int, int]]:
    """Generate a synthetic n-operation mixed LGPD portfolio across the 3 tripartition states."""
    lines = [
        "module bench::scale::diagnostics {",
        "    import std::world::party",
        "    import std::world::observation",
        "    import std::world::time",
        "    import forma::privacy::core::foundation",
        "    import forma::privacy::core::roles",
        "    import forma::privacy::core::data",
        "    import forma::privacy::core::processing",
        "    import forma::privacy::core::basis",
        "    import forma::privacy::rules::lineage_continuity",
        "    import forma::privacy::rules::basis_evaluation",
        "    import forma::privacy::diagnostics::admissibility",
        "    import forma::privacy::br::lgpd::sources",
        "    import forma::privacy::br::lgpd::legal_bases",
        "    import forma::privacy::br::lgpd::diagnostics",
        "",
        "    assert claim role_c : forma::privacy::core::foundation::RoleDesignatesController(privacy_role: $role_controller) { by : $reg }",
        "    assert claim auth_b : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_1, scope: $ScopeBasisAssessment) { by : $reg }",
        "    assert claim auth_c : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_1, scope: $ScopeWorldClosure) { by : $reg }",
        "    assert claim st_1 : forma::privacy::core::foundation::AuthorityStandingForParty(authority: $board_1, governed_party: $ctrl_1) { by : $reg }",
    ]
    exp_adm = 0
    exp_imp = 0
    exp_ind = 0
    for i in range(n_ops):
        op = f"$op_{i}"
        d = f"$d_{i}"
        b = f"$b_{i}"
        pm = f"$pm_{i}"
        ass = f"$ass_{i}"
        bucket = i % 3
        if bucket == 0:
            exp_adm += 1
            purp_op = "$p_service"
            close_purp = True
        elif bucket == 1:
            exp_imp += 1
            purp_op = "$p_incompatible_ads"
            close_purp = True
        else:
            exp_ind += 1
            purp_op = "$p_service"
            close_purp = False

        lines.append(
            f"    assert claim d_pb_{i} : forma::privacy::core::processing::DatumBoundToPurpose(datum: {d}, purpose: $p_service) {{ by : $reg }}"
        )
        lines.append(
            f"    assert claim d_cl_{i} : forma::privacy::core::foundation::WorldClosureAttestation(target: {d}, universe: $UniverseDatumSubjects, authority: $board_1, closure_basis: $cb) {{ by : $board_1 }}"
        )
        for s_idx in range(subjects_per_op):
            lines.append(
                f"    assert claim d_sb_{i}_{s_idx} : forma::privacy::core::data::RelatesToDataSubject(datum: {d}, subject: $s_{i}_{s_idx}) {{ by : $reg }}"
            )
        lines.append(
            f"    assert claim op_r_{i} : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl_1, privacy_role: $role_controller, operation: {op}) {{ by : $reg }}"
        )
        lines.append(
            f"    assert claim op_d_{i} : forma::privacy::core::processing::OperationProcessesDatum(operation: {op}, datum: {d}) {{ by : $reg }}"
        )
        lines.append(
            f"    assert claim op_p_{i} : forma::privacy::core::processing::OperationHasPurpose(operation: {op}, purpose: {purp_op}) {{ by : $reg }}"
        )
        lines.append(
            f"    assert claim op_cd_{i} : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationData, authority: $board_1, closure_basis: $cb) {{ by : $board_1 }}"
        )
        lines.append(
            f"    assert claim op_cs_{i} : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationSubjects, authority: $board_1, closure_basis: $cb) {{ by : $board_1 }}"
        )
        if close_purp:
            lines.append(
                f"    assert claim op_cp_{i} : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationPurposes, authority: $board_1, closure_basis: $cb) {{ by : $board_1 }}"
            )
        lines.append(
            f"    assert claim op_b_{i} : forma::privacy::core::foundation::BasisClaimedForOperation(operation: {op}, basis: {b}, permission: {pm}) {{ by : $reg }}"
        )
        lines.append(
            f"    assert claim op_k_{i} : forma::privacy::core::basis::BasisHasKind(basis: {b}, kind: $LgpdArt7LegalObligation) {{ by : $reg }}"
        )
        lines.append(
            f"    assert claim op_s_{i} : forma::privacy::core::basis::BasisSupportedByAssessment(basis: {b}, operation: {op}, assessment: {ass}) {{ by : $board_1 }}"
        )
        lines.append(
            f"    assert claim op_by_{i} : std::world::observation::AssessedBy(assessment: {ass}, assessor: $board_1) {{ by : $board_1 }}"
        )
        lines.append(
            f"    assert claim op_v_{i} : std::world::observation::AssessmentValue(assessment: {ass}, assessment_value: $AssessmentFavorable) {{ by : $board_1 }}"
        )

    lines += [
        "    infer BatchDiagnosticsTripartition() using forma::privacy::core::foundation::PrivacyCoreBasis {",
        "        goal forma::privacy::br::lgpd::diagnostics::LgpdOperationDiagnosedAdmissible(operation: ?op)",
        "        goal forma::privacy::br::lgpd::diagnostics::LgpdOperationSubstantivelyImpeded(operation: ?op)",
        "        goal forma::privacy::br::lgpd::diagnostics::LgpdOperationEpistemicallyIndeterminate(operation: ?op)",
        "    }",
        "}",
    ]
    return "\n".join(lines), (exp_adm, exp_imp, exp_ind)


def extract_goal_count(app_out: dict, index: int = 0) -> int:
    """Read match count from rev1 goal output uniformly across CLI schema variants."""
    g = app_out["goals"][index]
    if "count" in g:
        return int(g["count"])
    return len(g.get("matches", g.get("results", g.get("bindings", []))))


def run_timed(
    formasl_bin: str,
    manifest: str,
    app: str,
    gas: int,
    arg: str | None = None,
) -> tuple[float, float, dict]:
    """Run one application under `/usr/bin/time` and return (elapsed_ms, max_rss_mb, app_outcome)."""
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
    if arg is not None:
        cmd.extend(["--arg", arg])
    cmd.extend(["--gas", str(gas), "--format", "json", "--schema-revision", "1"])

    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    dt_ms = (time.perf_counter() - t0) * 1000.0
    rss_kb = 0
    for ln in proc.stderr.splitlines():
        if ln.startswith("RSS_KB="):
            rss_kb = int(ln.split("=", 1)[1])
    data = json.loads(proc.stdout)
    app_out = data["outcome"]["applications"][0]
    return round(dt_ms, 2), round(rss_kb / 1024.0, 2), app_out


def read_cpu_model() -> str:
    """Read host CPU model name on Linux without failing on non-x86 or containers."""
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for ln in f:
                if ln.startswith("model name"):
                    return ln.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def read_release_info(sealed_privacy_path: str) -> tuple[str, str, str | None]:
    """Extract (release_id, package_version, stdlib_provider_digest) from forma.release.json."""
    rel_file = os.path.join(sealed_privacy_path, "forma.release.json")
    if os.path.isfile(rel_file):
        with open(rel_file, encoding="utf-8") as f:
            data = json.load(f)
        release_id = data.get("release_id") or os.path.basename(os.path.abspath(sealed_privacy_path))
        core = data.get("core", {})
        version = core.get("version") or "0.2.1"
        stdlib_digest = core.get("stdlib_provider_digest")
        return release_id, version, stdlib_digest
    return os.path.basename(os.path.abspath(sealed_privacy_path)), "0.3.0", None


def collect_metadata(formasl_bin: str, sealed_privacy_path: str, runs: int) -> dict:
    """Collect host, CLI, and sealed-package metadata for reproducibility."""
    ver_proc = subprocess.run([formasl_bin, "--version"], capture_output=True, text=True, check=True)
    formasl_version = ver_proc.stdout.strip() or ver_proc.stderr.strip()
    release_id, pkg_version, stdlib_digest = read_release_info(sealed_privacy_path)
    return {
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "platform": platform.platform(),
        "kernel": platform.release(),
        "cpu_model": read_cpu_model(),
        "cpu_count": os.cpu_count(),
        "python_version": platform.python_version(),
        "formasl_version": formasl_version,
        "sealed_package_version": pkg_version,
        "sealed_package_digest": release_id,
        "stdlib_provider_digest": stdlib_digest,
        "runs_per_point": runs,
    }


def summarize_metric(values: list[float | int]) -> dict:
    """Return median/min/max summary preserving int for integer metrics."""
    med = statistics.median(values)
    if all(isinstance(v, int) for v in values) and float(med).is_integer():
        med_val: float | int = int(med)
    else:
        med_val = round(float(med), 2)
    return {"median": med_val, "min": min(values), "max": max(values)}


def parse_int_list(raw: str) -> list[int]:
    return [int(x.strip()) for x in raw.split(",") if x.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reproducible multi-run scalability benchmark for sealed forma.privacy."
    )
    parser.add_argument("formasl_bin", help="Path to the formasl CLI binary")
    parser.add_argument("sealed_privacy_path", help="Path to the sealed forma.privacy release directory")
    parser.add_argument("--runs", type=int, default=3, help="Number of repetitions per point (default: 3)")
    parser.add_argument("--json-out", help="Optional path to write full JSON metadata, raw runs, and summaries")
    parser.add_argument("--ops", default="1,10,25,50,100", help="Comma-separated operation counts")
    parser.add_argument("--hops", default="1,3,5,8,10", help="Comma-separated lineage hop depths")
    parser.add_argument("--diag-ops", default="10,50,100", help="Comma-separated operation counts for diagnostics Part C")
    args = parser.parse_args()

    if args.runs < 1:
        raise SystemExit("--runs must be >= 1")

    ops_list = parse_int_list(args.ops)
    hops_list = parse_int_list(args.hops)
    diag_ops_list = parse_int_list(args.diag_ops)
    meta = collect_metadata(args.formasl_bin, args.sealed_privacy_path, args.runs)
    pkg_version = meta["sealed_package_version"]

    part_a_results = []
    print("=== Part A: Operation Scaling (2 subjects/op, 50% admissible / 50% creep-blocked) ===")
    print(
        f"{'Ops':>5} | {'Batch med ms':>12} | {'Auth med ms':>11} | {'RSS med MB':>10} | {'Gas Consumed':>13} | {'Exp/Act':>9} | {'AuthOp0':>8}"
    )

    for n_ops in ops_list:
        raw_runs = []
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "sources"))
            fsl, exp = build_ops_fsl(n_ops)
            open(os.path.join(d, "sources", "ops.fsl"), "w", encoding="utf-8").write(fsl)
            open(os.path.join(d, "forma.toml"), "w", encoding="utf-8").write(
                f'''format = 1
[package]
reference = "bench.scale.ops"
version = "0.1.0"
source-roots = ["sources"]
test-source-roots = []
default-target = "all"
[dependencies.privacy]
package = "forma.privacy"
path = "{args.sealed_privacy_path}"
exact = "{pkg_version}"
[targets.all]
roots = ["bench::scale::ops"]
'''
            )
            manifest = os.path.join(d, "forma.toml")
            subprocess.run([args.formasl_bin, "deps", "--manifest-path", manifest], check=True, stdout=subprocess.DEVNULL)
            gas_limit = 50_000_000

            for r in range(1, args.runs + 1):
                b_ms, b_rss, b_out = run_timed(args.formasl_bin, manifest, "BatchAdmissible", gas_limit)
                a_ms, a_rss, a_out = run_timed(
                    args.formasl_bin,
                    manifest,
                    "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation",
                    gas_limit,
                    arg="op=$op_0",
                )
                actual = extract_goal_count(b_out)
                status = a_out["status"]
                if actual != exp:
                    raise RuntimeError(f"Precision mismatch at n_ops={n_ops}, run={r}: expected {exp}, got {actual}")
                if status != "GRANTED":
                    raise RuntimeError(f"Unexpected AuthorizeLgpdOperation status at n_ops={n_ops}, run={r}: {status}")
                if a_out.get("candidate_version") != "v2":
                    raise RuntimeError(
                        f"Expected v2 candidate at n_ops={n_ops}, run={r}, got {a_out.get('candidate_version')}"
                    )
                raw_runs.append(
                    {
                        "run": r,
                        "batch_ms": b_ms,
                        "auth_ms": a_ms,
                        "batch_rss_mb": b_rss,
                        "auth_rss_mb": a_rss,
                        "gas_consumed": int(b_out["gas_consumed"]),
                        "expected": exp,
                        "actual": actual,
                        "status": status,
                    }
                )

        summary = {
            "ops": n_ops,
            "expected": exp,
            "actual": exp,
            "status": "GRANTED",
            "batch_ms": summarize_metric([x["batch_ms"] for x in raw_runs]),
            "auth_ms": summarize_metric([x["auth_ms"] for x in raw_runs]),
            "batch_rss_mb": summarize_metric([x["batch_rss_mb"] for x in raw_runs]),
            "auth_rss_mb": summarize_metric([x["auth_rss_mb"] for x in raw_runs]),
            "gas_consumed": summarize_metric([x["gas_consumed"] for x in raw_runs]),
            "runs": raw_runs,
        }
        part_a_results.append(summary)
        print(
            f"{n_ops:5d} | {summary['batch_ms']['median']:12.2f} | {summary['auth_ms']['median']:11.2f} | "
            f"{summary['batch_rss_mb']['median']:10.2f} | {summary['gas_consumed']['median']:13d} | "
            f"{exp:4d}/{exp:<4d} | {'GRANTED':>8}"
        )

    part_b_results = []
    print("\n=== Part B: Lineage Depth Scaling (1..10 hops, closed root propagation) ===")
    print(
        f"{'Hops':>5} | {'Infer med ms':>12} | {'Auth med ms':>11} | {'Infer RSS MB':>12} | {'Auth RSS MB':>11} | {'Infer Gas':>11} | {'AuthLeaf':>8}"
    )

    for hops in hops_list:
        raw_runs = []
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "sources"))
            fsl = build_lineage_fsl(hops)
            open(os.path.join(d, "sources", "lin.fsl"), "w", encoding="utf-8").write(fsl)
            open(os.path.join(d, "forma.toml"), "w", encoding="utf-8").write(
                f'''format = 1
[package]
reference = "bench.scale.lin"
version = "0.1.0"
source-roots = ["sources"]
test-source-roots = []
default-target = "all"
[dependencies.privacy]
package = "forma.privacy"
path = "{args.sealed_privacy_path}"
exact = "{pkg_version}"
[targets.all]
roots = ["bench::scale::lineage"]
'''
            )
            manifest = os.path.join(d, "forma.toml")
            subprocess.run([args.formasl_bin, "deps", "--manifest-path", manifest], check=True, stdout=subprocess.DEVNULL)
            gas_limit = 10_000_000

            for r in range(1, args.runs + 1):
                i_ms, i_rss, i_out = run_timed(args.formasl_bin, manifest, "LeafAdmissible", gas_limit)
                a_ms, a_rss, a_out = run_timed(
                    args.formasl_bin,
                    manifest,
                    "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation",
                    gas_limit,
                    arg="op=$op_ok",
                )
                actual = extract_goal_count(i_out)
                status = a_out["status"]
                if actual != 1:
                    raise RuntimeError(f"Precision mismatch at hops={hops}, run={r}: expected 1, got {actual}")
                if status != "GRANTED":
                    raise RuntimeError(f"Unexpected AuthorizeLgpdOperation status at hops={hops}, run={r}: {status}")
                if a_out.get("candidate_version") != "v2":
                    raise RuntimeError(
                        f"Expected v2 candidate at hops={hops}, run={r}, got {a_out.get('candidate_version')}"
                    )
                raw_runs.append(
                    {
                        "run": r,
                        "infer_ms": i_ms,
                        "auth_ms": a_ms,
                        "infer_rss_mb": i_rss,
                        "auth_rss_mb": a_rss,
                        "infer_gas": int(i_out["gas_consumed"]),
                        "expected": 1,
                        "actual": actual,
                        "status": status,
                    }
                )

        summary = {
            "hops": hops,
            "expected": 1,
            "actual": 1,
            "status": "GRANTED",
            "infer_ms": summarize_metric([x["infer_ms"] for x in raw_runs]),
            "auth_ms": summarize_metric([x["auth_ms"] for x in raw_runs]),
            "infer_rss_mb": summarize_metric([x["infer_rss_mb"] for x in raw_runs]),
            "auth_rss_mb": summarize_metric([x["auth_rss_mb"] for x in raw_runs]),
            "infer_gas": summarize_metric([x["infer_gas"] for x in raw_runs]),
            "runs": raw_runs,
        }
        part_b_results.append(summary)
        print(
            f"{hops:5d} | {summary['infer_ms']['median']:12.2f} | {summary['auth_ms']['median']:11.2f} | "
            f"{summary['infer_rss_mb']['median']:12.2f} | {summary['auth_rss_mb']['median']:11.2f} | "
            f"{summary['infer_gas']['median']:11d} | {'GRANTED':>8}"
        )

    part_c_results = []
    print("\n=== Part C: Situated Diagnostics Tripartition Scaling (admissible / impeded / indeterminate) ===")
    print(
        f"{'Ops':>5} | {'Diag med ms':>12} | {'RSS med MB':>10} | {'Gas Consumed':>13} | {'Adm/Imp/Ind':>13}"
    )

    for n_ops in diag_ops_list:
        raw_runs = []
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "sources"))
            fsl, (exp_adm, exp_imp, exp_ind) = build_diagnostics_fsl(n_ops)
            open(os.path.join(d, "sources", "diag.fsl"), "w", encoding="utf-8").write(fsl)
            open(os.path.join(d, "forma.toml"), "w", encoding="utf-8").write(
                f'''format = 1
[package]
reference = "bench.scale.diag"
version = "0.1.0"
source-roots = ["sources"]
test-source-roots = []
default-target = "all"
[dependencies.privacy]
package = "forma.privacy"
path = "{args.sealed_privacy_path}"
exact = "{pkg_version}"
[targets.all]
roots = ["bench::scale::diagnostics"]
'''
            )
            manifest = os.path.join(d, "forma.toml")
            subprocess.run([args.formasl_bin, "deps", "--manifest-path", manifest], check=True, stdout=subprocess.DEVNULL)
            gas_limit = 50_000_000

            for r in range(1, args.runs + 1):
                d_ms, d_rss, d_out = run_timed(args.formasl_bin, manifest, "BatchDiagnosticsTripartition", gas_limit)
                if d_out["status"] != "FIXPOINT_REACHED":
                    raise RuntimeError(f"Diagnostics failed at n_ops={n_ops}, run={r}: {d_out['status']}")
                act_adm = extract_goal_count(d_out, 0)
                act_imp = extract_goal_count(d_out, 1)
                act_ind = extract_goal_count(d_out, 2)
                if (act_adm, act_imp, act_ind) != (exp_adm, exp_imp, exp_ind) or (act_adm + act_imp + act_ind) != n_ops:
                    raise RuntimeError(
                        f"Diagnostics tripartition mismatch at n_ops={n_ops}, run={r}: expected {(exp_adm, exp_imp, exp_ind)}, got {(act_adm, act_imp, act_ind)}"
                    )
                raw_runs.append(
                    {
                        "run": r,
                        "diag_ms": d_ms,
                        "diag_rss_mb": d_rss,
                        "gas_consumed": int(d_out["gas_consumed"]),
                        "expected": {"admissible": exp_adm, "impeded": exp_imp, "indeterminate": exp_ind},
                        "actual": {"admissible": act_adm, "impeded": act_imp, "indeterminate": act_ind},
                    }
                )

        summary = {
            "ops": n_ops,
            "expected": {"admissible": exp_adm, "impeded": exp_imp, "indeterminate": exp_ind},
            "actual": {"admissible": exp_adm, "impeded": exp_imp, "indeterminate": exp_ind},
            "diag_ms": summarize_metric([x["diag_ms"] for x in raw_runs]),
            "diag_rss_mb": summarize_metric([x["diag_rss_mb"] for x in raw_runs]),
            "gas_consumed": summarize_metric([x["gas_consumed"] for x in raw_runs]),
            "runs": raw_runs,
        }
        part_c_results.append(summary)
        tri_label = f"{exp_adm}/{exp_imp}/{exp_ind}"
        print(
            f"{n_ops:5d} | {summary['diag_ms']['median']:12.2f} | {summary['diag_rss_mb']['median']:10.2f} | "
            f"{summary['gas_consumed']['median']:13d} | {tri_label:>13}"
        )

    if args.json_out:
        out_dir = os.path.dirname(os.path.abspath(args.json_out))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        payload = {
            "schema_version": 1,
            "metadata": meta,
            "part_a_operation_scaling": part_a_results,
            "part_b_lineage_depth_scaling": part_b_results,
            "part_c_diagnostics": part_c_results,
        }
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
            f.write("\n")
        print(f"\nWrote JSON results to {args.json_out}")


if __name__ == "__main__":
    main()
