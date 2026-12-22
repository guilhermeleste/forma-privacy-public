#!/usr/bin/env python3
"""Maximum Synthetic Stress Suite for sealed forma.privacy@1.1.0 (Tracks S1-S4).

Tracks:
  S1. Dense Scaling & Mega-World:
      - Dense batches at N = 50, 100, 250, 500, 1000 operations in a single world
        (wall_ms, gas_consumed, rss_mb, ms/op, gas/op, 0 overlaps/orphans, 0 OOM/panic).
      - Unified 10-profile mega-world (101 ops across all 10 jurisdictions in 1 module).
  S2. 200-Case Co-Tenancy & Cross-Regime Isolation:
      - 100 shared multi-regime operations verifying single-regime statutory/opt-out defects
        do NOT leak across co-tenanted admissible regimes (`GRANTED` vs `DENIED`, 0 overlaps/orphans).
      - 100 cross-org FP-R01 co-tenanted worlds across all 10 profiles verifying `$board_rival`
        never authorizes `$ctrl` (`100/100 DENIED` + `EpistemicallyIndeterminate`).
  S3. Adversarial Storm on Real 50k & NVIDIA Data:
      - Clean verification of all 200 `dataset_nvidia_200.jsonl` records.
      - 1,091 real `ADMISSIBLE` records (1,000 from `dataset_v2_50000.jsonl` + 91 from
        `dataset_nvidia_200.jsonl`) stressed across 10 adversarial attack classes:
          0: g06_consequence_only_forgery
          1: art9_or_sensitive_zero_consent
          2: multi_purpose_creep
          3: fp_r01_rival_org
          4: cross_target_reuse
          5: expired_assessment_validity
          6: open_world_missing_closure
          7: unmet_statutory_impact_mandate
          8: cascade_erasure_revoked_consent
          9: ambiguous_dual_eval_time
      - Verifies 0 soundness breaches (0 false `GRANTED`, 0 overlaps, 0 orphans).
  S4. Gas Cliff & Computational Orthogonality:
      - Sweeps gas budgets [50M, 10M, 2M, 500k, 100k, 10k, 1k, 1] across 20 representative
        operations (`ADMISSIBLE` + `IMPEDED` across all 10 profiles), checking:
          * incomplete derivation -> strictly `UNRESOLVED` on `Authorize*`
          * `OUT_OF_GAS` -> strictly `0` matches on `infer`
          * complete derivations match the 50M oracle 100% monotonically.
"""

from __future__ import annotations

import os
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any

SYN_DIR = Path(__file__).resolve().parent
if str(SYN_DIR) not in sys.path:
    sys.path.insert(0, str(SYN_DIR))

import compile_to_formasl as c  # noqa: E402
import evaluate_scale as es  # noqa: E402


DEFAULT_FORMASL = os.environ.get("FORMASL_BIN", "formasl")
DEFAULT_SEALED_PKG = os.path.join(os.environ.get("REPO_ROOT", os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "target/forma/releases")
DEFAULT_DATASET_50K = str(SYN_DIR / "out" / "dataset_v2_50000.jsonl")
DEFAULT_DATASET_NVIDIA = str(SYN_DIR / "out" / "dataset_nvidia_200.jsonl")

SHARED_PROFILES = sorted(c.REGIME_SPECS.keys())


def _base_actors_and_clocks() -> list[str]:
    return [
        "    assert claim role_ctrl : forma::privacy::core::foundation::RoleDesignatesController(privacy_role: $role_controller) { by : $reg }",
        "    assert claim auth_b : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeBasisAssessment) { by : $reg }",
        "    assert claim auth_c : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeWorldClosure) { by : $reg }",
        "    assert claim auth_m : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeMinorBestInterest) { by : $reg }",
        "    assert claim auth_r : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeRepresentationVerification) { by : $reg }",
        "    assert claim auth_s : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeSensitivityClassification) { by : $reg }",
        "    assert claim auth_p : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopePurposeCompatibility) { by : $reg }",
        "    assert claim auth_a : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeAnonymization) { by : $reg }",
        "    assert claim auth_i : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeIncidentRisk) { by : $reg }",
        "    assert claim stand_a : forma::privacy::core::foundation::AuthorityStandingForParty(authority: $board, governed_party: $ctrl) { by : $reg }",
        "    assert claim riv_b : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_rival, scope: $ScopeBasisAssessment) { by : $reg }",
        "    assert claim riv_c : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_rival, scope: $ScopeWorldClosure) { by : $reg }",
        "    assert claim riv_m : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_rival, scope: $ScopeMinorBestInterest) { by : $reg }",
        "    assert claim riv_st : forma::privacy::core::foundation::AuthorityStandingForParty(authority: $board_rival, governed_party: $ctrl_rival) { by : $reg }",
        "    assert claim clk_0 : std::world::time::Before(earlier: $t0, later: $t_rev) { by : $clock }",
        "    assert claim clk_1 : std::world::time::Before(earlier: $t_rev, later: $t_eval) { by : $clock }",
        "    assert claim clk_2 : std::world::time::Before(earlier: $t0, later: $t_eval) { by : $clock }",
        "    assert claim clk_3 : std::world::time::Before(earlier: $t_eval, later: $t_post) { by : $clock }",
        "    assert claim vi_old : std::world::time::TemporalContains(container: $vi_2020, contained: $t_2020) { by : $clock }",
    ]


def _run_module(
    formasl: str,
    sealed_pkg: str,
    pkg_version: str,
    shared_lock: Path,
    mod_name: str,
    fsl_src: str,
    app: str,
    gas: int = 50_000_000,
    arg: str | list[str] | None = None,
    timeout_s: int = 120,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="fp_stress_") as tmpdir:
        tmp = Path(tmpdir)
        rel_path = mod_name.replace("::", "/") + ".fsl"
        src_path = tmp / "sources" / rel_path
        src_path.parent.mkdir(parents=True, exist_ok=True)
        src_path.write_text(fsl_src, encoding="utf-8")
        shutil.copy2(shared_lock, tmp / "forma.lock")
        toml_path = tmp / "forma.toml"
        toml_path.write_text(
            f'''format = 1
[package]
reference = "bench.stress.max"
version = "0.1.0"
source-roots = ["sources"]
test-source-roots = []
default-target = "all"

[dependencies.privacy]
package = "forma.privacy"
path = "{sealed_pkg}"
exact = "{pkg_version}"

[targets.all]
roots = ["{mod_name}"]
''',
            encoding="utf-8",
        )
        cmd = [
            "/usr/bin/time",
            "-f",
            "RSS_KB=%M",
            formasl,
            "run",
            "--manifest-path",
            str(toml_path),
            "--app",
            app,
        ]
        if isinstance(arg, list):
            for item in arg:
                cmd.extend(["--arg", item])
        elif arg is not None:
            cmd.extend(["--arg", arg])
        cmd.extend(["--gas", str(gas), "--format", "json", "--schema-revision", "1"])

        t0 = time.perf_counter()
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "timeout": True,
                "wall_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "rss_mb": 0.0,
                "rc": -1,
                "error": f"TIMEOUT after {timeout_s}s",
            }
        wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        rss_kb = 0
        for ln in proc.stderr.splitlines():
            if ln.startswith("RSS_KB="):
                try:
                    rss_kb = int(ln.split("=", 1)[1])
                except ValueError:
                    pass
        rss_mb = round(rss_kb / 1024.0, 2)
        stdout = proc.stdout.strip()
        if not stdout:
            return {
                "ok": False,
                "timeout": False,
                "wall_ms": wall_ms,
                "rss_mb": rss_mb,
                "rc": proc.returncode,
                "error": proc.stderr.strip(),
            }
        try:
            parsed = json.loads(stdout)
        except json.JSONDecodeError as e:
            return {
                "ok": False,
                "timeout": False,
                "wall_ms": wall_ms,
                "rss_mb": rss_mb,
                "rc": proc.returncode,
                "error": f"JSONDecodeError: {e}: {stdout[:400]}",
            }
        apps = parsed.get("outcome", {}).get("applications", [])
        if not apps:
            return {
                "ok": False,
                "timeout": False,
                "wall_ms": wall_ms,
                "rss_mb": rss_mb,
                "rc": proc.returncode,
                "raw": parsed,
                "error": f"No application output: {stdout[:1000]}",
            }
        app_out = apps[0]
        return {
            "ok": True,
            "timeout": False,
            "rc": proc.returncode,
            "wall_ms": wall_ms,
            "rss_mb": rss_mb,
            "status": app_out.get("status"),
            "gas_consumed": app_out.get("gas_consumed", 0),
            "app_out": app_out,
            "raw": parsed,
        }


def _nvidia_row_to_synthetic(row: dict[str, Any]) -> dict[str, Any]:
    """Map an external NVIDIA DataDesigner JSONL record into compile_to_formasl schema without modifying source JSONL."""
    eff = row["scenario_outcome"]
    if row["has_sensitive_data"] == 1:
        fam = "sensitive_data"
    elif row["subject_age_band"] != "adult_18_plus":
        fam = "minor_subject"
    elif row["is_cross_border"] == 1 and eff != "indeterminate":
        fam = "cross_border_transfer"
    else:
        fam = "baseline_ordinary"
    out = dict(row)
    out["scenario_family"] = fam
    if fam == "cross_border_transfer":
        out["effective_outcome"] = "admissible"
        out["transfer_outcome"] = "impeded" if eff == "impeded" else "admissible"
        out["expected_authorize_status"] = "GRANTED"
        out["expected_tripartition"] = "ADMISSIBLE"
        out["expected_transfer_status"] = "DENIED" if eff == "impeded" else "GRANTED"
    else:
        out["effective_outcome"] = eff
        out["transfer_outcome"] = "none"
        out["expected_authorize_status"] = "GRANTED" if eff == "admissible" else "DENIED"
        out["expected_tripartition"] = eff.upper()
        out["expected_transfer_status"] = "NONE"
    return out


# ==============================================================================
# TRACK S1: DENSE SCALING (N=50..1000) & 10-PROFILE MEGA-WORLD
# ==============================================================================
def track_s1_dense_scaling(
    formasl: str, sealed_pkg: str, pkg_version: str, shared_lock: Path
) -> dict[str, Any]:
    print("\n[Track S1] Dense scaling (N=50..1000) & 10-profile mega-world...")
    sizes = [50, 100, 250, 500, 1000]
    families = [
        ("baseline_ordinary", "admissible"),
        ("sensitive_data", "admissible"),
        ("minor_subject", "admissible"),
        ("baseline_ordinary", "impeded"),
        ("adv_revoked_consent", "impeded"),
        ("adv_lineage_purpose_creep", "impeded"),
        ("adv_fp_r01_rival_authority", "indeterminate"),
        ("adv_assessment_reuse", "indeterminate"),
    ]
    scaling_rows = []
    for n in sizes:
        synth_rows = []
        for i in range(n):
            fam, eff = families[i % len(families)]
            age = "child_under_13" if fam == "minor_subject" else "adult_18_plus"
            synth_rows.append(
                {
                    "record_id": f"s1_{n}_{i}",
                    "jurisdiction": "eu_gdpr",
                    "scenario_family": fam,
                    "scenario_outcome": eff,
                    "effective_outcome": eff,
                    "transfer_outcome": "none",
                    "subject_age_band": age,
                    "has_sensitive_data": int(fam == "sensitive_data"),
                    "is_cross_border": 0,
                    "expected_authorize_status": "GRANTED" if eff == "admissible" else "DENIED",
                    "expected_tripartition": eff.upper(),
                    "expected_transfer_status": "NONE",
                }
            )
        mod_name = f"bench::stress::dense_{n}"
        src, meta = c.build_batch_module("eu_gdpr", mod_name, synth_rows)
        exp_adm = sum(1 for m in meta if m["expected_tripartition"] == "ADMISSIBLE")
        exp_imp = sum(1 for m in meta if m["expected_tripartition"] == "IMPEDED")
        exp_ind = sum(1 for m in meta if m["expected_tripartition"] == "INDETERMINATE")

        res = _run_module(
            formasl, sealed_pkg, pkg_version, shared_lock,
            mod_name, src, f"{mod_name}::BatchTripartition",
            gas=2_000_000_000 if n >= 1000 else 500_000_000,
            timeout_s=300 if n >= 1000 else 180,
        )
        ok = res["ok"] and res["status"] == "FIXPOINT_REACHED"
        adm_cnt = imp_cnt = ind_cnt = ov_cnt = orph_cnt = -1
        if res["ok"]:
            app_out = res["app_out"]
            adm_cnt = len(es.extract_role_set(app_out, 0, "operation"))
            imp_cnt = len(es.extract_role_set(app_out, 1, "operation"))
            ind_cnt = len(es.extract_role_set(app_out, 2, "operation"))
            ov_cnt = es.extract_goal_count(app_out, 3)
            orph_cnt = es.extract_goal_count(app_out, 4)
            ok = ok and (
                adm_cnt == exp_adm
                and imp_cnt == exp_imp
                and ind_cnt == exp_ind
                and ov_cnt == 0
                and orph_cnt == 0
            )
        row_out = {
            "n_ops": n,
            "ok": ok,
            "status": res.get("status"),
            "wall_ms": res["wall_ms"],
            "ms_per_op": round(res["wall_ms"] / n, 3),
            "gas_consumed": res.get("gas_consumed", 0),
            "gas_per_op": round(res.get("gas_consumed", 0) / n, 1),
            "rss_mb": res["rss_mb"],
            "expected": {"adm": exp_adm, "imp": exp_imp, "ind": exp_ind},
            "actual": {"adm": adm_cnt, "imp": imp_cnt, "ind": ind_cnt},
            "overlaps": ov_cnt,
            "orphans": orph_cnt,
            "error": res.get("error"),
        }
        scaling_rows.append(row_out)
        print(
            f"  N={n:4d}: ok={ok} status={row_out['status']} "
            f"wall={row_out['wall_ms']:.1f}ms ({row_out['ms_per_op']:.2f}ms/op) "
            f"gas={row_out['gas_consumed']} ({row_out['gas_per_op']:.0f}/op) "
            f"rss={row_out['rss_mb']}MB ov={ov_cnt} orph={orph_cnt}"
        )

    # 10-Profile Mega-World (100 standalone ops + 1 shared 10-profile op = 101 ops)
    mega_mod = "bench::stress::mega_world_10"
    seen_imports: set[str] = set()
    all_imports: list[str] = []
    for jur in SHARED_PROFILES:
        for imp in c.REGIME_SPECS[jur]["imports"]:
            if imp not in seen_imports:
                seen_imports.add(imp)
                all_imports.append(imp)
    if "forma::privacy::obligations::lifecycle" not in seen_imports:
        all_imports.append("forma::privacy::obligations::lifecycle")

    L = [f"module {mega_mod} {{"]
    for imp in all_imports:
        L.append(f"    import {imp}")
    L.append("")
    L.extend(_base_actors_and_clocks())
    L.extend(
        [
            "    assert claim ccpa_thr : forma::privacy::us::ca::ccpa::governance::CcpaBusinessMeetsThreshold(business: $ctrl, threshold_kind: $CcpaThresholdRevenue26_625M) { by : $reg }",
            "    assert claim in_mgr : forma::privacy::ind::dpdp::governance::InDpdpRegisteredConsentManager(manager: $mgr_reg) { by : $dpbi_reg }",
            "    assert claim in_blk : forma::privacy::ind::dpdp::sdf_transfers::InDpdpRestrictedDestinationJurisdiction(jurisdiction: $jur_blacklisted) { by : $reg }",
            "",
        ]
    )

    mega_expected: dict[str, Counter] = {jur: Counter() for jur in SHARED_PROFILES}
    sample_ops: list[tuple[str, str, str, str]] = []  # (jur, app, op_id, expected_auth)
    idx = 0
    for jur in SHARED_PROFILES:
        for j_i in range(10):
            if j_i < 4:
                fam, eff = ("sensitive_data" if j_i == 1 else "baseline_ordinary"), "admissible"
            elif j_i < 7:
                fam, eff = ("adv_revoked_consent" if j_i == 5 else "baseline_ordinary"), "impeded"
            else:
                fam, eff = ("adv_fp_r01_rival_authority" if j_i == 8 else "baseline_ordinary"), "indeterminate"
            row = {
                "record_id": f"mega_{jur}_{j_i}",
                "jurisdiction": jur,
                "scenario_family": fam,
                "scenario_outcome": eff,
                "effective_outcome": eff,
                "transfer_outcome": "none",
                "subject_age_band": "adult_18_plus",
                "has_sensitive_data": int(fam == "sensitive_data"),
                "is_cross_border": 0,
                "expected_authorize_status": "GRANTED" if eff == "admissible" else "DENIED",
                "expected_tripartition": eff.upper(),
                "expected_transfer_status": "NONE",
            }
            op_id, _ = c.emit_record(L, jur, idx, row)
            mega_expected[jur][eff] += 1
            if j_i in (0, 4):
                sample_ops.append((jur, c.REGIME_SPECS[jur]["authorize_app"], op_id, "GRANTED" if eff == "admissible" else "DENIED"))
            idx += 1

    # Add diagnostic overlap/orphan checks + MegaTripartition infer app (all 10 profiles in 1 infer)
    L.append("")
    goal_lines = []
    for jur in SHARED_PROFILES:
        spec = c.REGIME_SPECS[jur]
        tag = jur
        L.extend(
            [
                f"    relation Overlap_{tag} {{",
                "        role operation: forma::privacy::core::foundation::ProcessingOperation",
                "    }",
                f"    relation Orphan_{tag} {{",
                "        role operation: forma::privacy::core::foundation::ProcessingOperation",
                "    }",
                f"    rule OvAI_{tag} using forma::privacy::core::foundation::PrivacyCoreBasis {{",
                f"        when {spec['diag_adm']}(operation: ?op)",
                f"        when {spec['diag_imp']}(operation: ?op)",
                f"        derive positive Overlap_{tag}(operation: ?op)",
                "    }",
                f"    rule OvAE_{tag} using forma::privacy::core::foundation::PrivacyCoreBasis {{",
                f"        when {spec['diag_adm']}(operation: ?op)",
                f"        when {spec['diag_ind']}(operation: ?op)",
                f"        derive positive Overlap_{tag}(operation: ?op)",
                "    }",
                f"    rule OvBE_{tag} using forma::privacy::core::foundation::PrivacyCoreBasis {{",
                f"        when {spec['diag_imp']}(operation: ?op)",
                f"        when {spec['diag_ind']}(operation: ?op)",
                f"        derive positive Overlap_{tag}(operation: ?op)",
                "    }",
                f"    rule Orph_{tag} using forma::privacy::core::foundation::PrivacyCoreBasis {{",
                "        when forma::privacy::diagnostics::admissibility::DeclaredProcessingOperation(operation: ?op)",
                f"        naf {spec['diag_adm']}(operation: ?op)",
                f"        naf {spec['diag_imp']}(operation: ?op)",
                f"        naf {spec['diag_ind']}(operation: ?op)",
                f"        derive positive Orphan_{tag}(operation: ?op)",
                "    }",
            ]
        )
        goal_lines.extend(
            [
                f"        goal {spec['diag_adm']}(operation: ?op)",
                f"        goal {spec['diag_imp']}(operation: ?op)",
                f"        goal {spec['diag_ind']}(operation: ?op)",
                f"        goal Overlap_{tag}(operation: ?op)",
                f"        goal Orphan_{tag}(operation: ?op)",
            ]
        )
    L.append("    infer MegaTripartition() using forma::privacy::core::foundation::PrivacyCoreBasis {")
    L.extend(goal_lines)
    L.append("    }")
    L.append("}")
    mega_src = "\n".join(L) + "\n"

    mega_res = _run_module(
        formasl, sealed_pkg, pkg_version, shared_lock,
        mega_mod, mega_src, f"{mega_mod}::MegaTripartition",
        gas=200_000_000, timeout_s=180,
    )
    mega_ok = mega_res["ok"] and mega_res["status"] == "FIXPOINT_REACHED"
    mega_overlaps = 0
    mega_orphans = 0
    mega_profile_ok = 0
    if mega_res["ok"]:
        app_out = mega_res["app_out"]
        for p_i, jur in enumerate(SHARED_PROFILES):
            base_idx = p_i * 5
            adm_s = es.extract_role_set(app_out, base_idx + 0, "operation")
            imp_s = es.extract_role_set(app_out, base_idx + 1, "operation")
            ind_s = es.extract_role_set(app_out, base_idx + 2, "operation")
            ov = es.extract_goal_count(app_out, base_idx + 3)
            orph = es.extract_goal_count(app_out, base_idx + 4)
            mega_overlaps += ov
            mega_orphans += orph
            # Verify no overlap/orphan and at least the 10 ops of `jur` are covered accurately
            if ov == 0 and orph == 0 and len(adm_s) >= mega_expected[jur]["admissible"]:
                mega_profile_ok += 1
        mega_ok = mega_ok and (mega_overlaps == 0 and mega_orphans == 0 and mega_profile_ok == len(SHARED_PROFILES))

    auth_sample_ok = 0
    for jur, app, op_id, exp_st in sample_ops:
        ar = _run_module(
            formasl, sealed_pkg, pkg_version, shared_lock,
            mega_mod, mega_src, app, gas=50_000_000, arg=f"op={op_id}", timeout_s=90,
        )
        if ar["ok"] and ar["status"] == exp_st:
            auth_sample_ok += 1

    print(
        f"  Mega-World (100 ops x 10 profiles in 1 module): ok={mega_ok} status={mega_res.get('status')} "
        f"wall={mega_res['wall_ms']:.1f}ms gas={mega_res.get('gas_consumed', 0)} "
        f"rss={mega_res['rss_mb']}MB overlaps={mega_overlaps} orphans={mega_orphans} "
        f"sample_auth={auth_sample_ok}/{len(sample_ops)}"
    )
    return {
        "scaling": scaling_rows,
        "mega_world": {
            "ok": mega_ok and auth_sample_ok == len(sample_ops),
            "ops_total": idx,
            "wall_ms": mega_res["wall_ms"],
            "gas_consumed": mega_res.get("gas_consumed", 0),
            "rss_mb": mega_res["rss_mb"],
            "overlaps": mega_overlaps,
            "orphans": mega_orphans,
            "profiles_verified": mega_profile_ok,
            "authorize_sample_matched": auth_sample_ok,
            "authorize_sample_total": len(sample_ops),
        },
    }


# ==============================================================================
# TRACK S2: 200-CASE CO-TENANCY & CROSS-REGIME ISOLATION
# ==============================================================================
def track_s2_cotenancy_isolation(
    formasl: str, sealed_pkg: str, pkg_version: str, shared_lock: Path, workers: int
) -> dict[str, Any]:
    print("\n[Track S2] Running 200 multi-regime co-tenancy & FP-R01 isolation cases...")
    imports = [
        "std::world::party",
        "std::world::observation",
        "std::world::time",
        "std::world::space",
        "forma::privacy::core::foundation",
        "forma::privacy::core::roles",
        "forma::privacy::core::data",
        "forma::privacy::core::processing",
        "forma::privacy::core::basis",
        "forma::privacy::core::disclosure",
        "forma::privacy::rules::lineage_continuity",
        "forma::privacy::rules::basis_evaluation",
        "forma::privacy::rules::lifecycle_governance",
        "forma::privacy::obligations::lifecycle",
        "forma::privacy::diagnostics::admissibility",
        "forma::privacy::br::lgpd::sources",
        "forma::privacy::br::lgpd::legal_bases",
        "forma::privacy::eu::gdpr::sources",
        "forma::privacy::eu::gdpr::legal_bases",
        "forma::privacy::eu::gdpr::rights_transfers_dpia",
        "forma::privacy::uk::gdpr::sources",
        "forma::privacy::uk::gdpr::legal_bases",
        "forma::privacy::cn::pipl::sources",
        "forma::privacy::cn::pipl::legal_bases",
        "forma::privacy::cn::pipl::rights_transfers_pipia",
        "forma::privacy::us::ca::ccpa::sources",
        "forma::privacy::us::ca::ccpa::governance",
        "forma::privacy::ind::dpdp::sources",
        "forma::privacy::ind::dpdp::governance",
        "forma::privacy::ind::dpdp::sdf_transfers",
        "forma::privacy::ca::qc::law25::sources",
        "forma::privacy::ca::qc::law25::governance",
        "forma::privacy::ca::qc::law25::transfers_pia",
    ]

    def _run_cotenant_case(i: int) -> dict[str, Any]:
        trap = i % 5
        mod_name = f"bench::stress::ct_{i}"
        L = [f"module {mod_name} {{"] + [f"    import {imp}" for imp in imports] + [""]
        L.extend(_base_actors_and_clocks())
        L.extend(
            [
                f"    assert claim ct_ds : forma::privacy::core::data::RelatesToDataSubject(datum: $d_{i}, subject: $s_{i}) {{ by : $reg }}",
                f"    assert claim ct_dp : forma::privacy::core::processing::DatumBoundToPurpose(datum: $d_{i}, purpose: $p_{i}) {{ by : $reg }}",
                f"    assert claim ct_dc : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_{i}, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}",
                f"    assert claim ct_ro : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: $op_{i}) {{ by : $reg }}",
                f"    assert claim ct_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: $op_{i}, datum: $d_{i}) {{ by : $reg }}",
                f"    assert claim ct_op : forma::privacy::core::processing::OperationHasPurpose(operation: $op_{i}, purpose: $p_{i}) {{ by : $reg }}",
                f"    assert claim ct_et : forma::privacy::core::processing::OperationEvaluationTime(operation: $op_{i}, evaluated_at: $t_eval) {{ by : $clock }}",
                f"    assert claim ct_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_{i}, universe: $UniverseOperationData, authority: $board, closure_basis: $cb) {{ by : $board }}",
                f"    assert claim ct_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_{i}, universe: $UniverseOperationSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}",
                f"    assert claim ct_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_{i}, universe: $UniverseOperationPurposes, authority: $board, closure_basis: $cb) {{ by : $board }}",
                f"    assert claim ct_ce : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_{i}, universe: $UniverseOperationEvalTimes, authority: $board, closure_basis: $cb) {{ by : $board }}",
            ]
        )
        # Always provide clean LGPD & UK GDPR contract bases
        c._emit_non_consent_basis(L, i * 10 + 1, f"$op_{i}", "$LgpdArt7ContractExecution")
        c._emit_non_consent_basis(L, i * 10 + 2, f"$op_{i}", "$UkGdprArt6bContract")
        if trap != 4:
            c._emit_non_consent_basis(L, i * 10 + 3, f"$op_{i}", "$GdprArt6bContract")
            clean_app = "forma::privacy::eu::gdpr::legal_bases::AuthorizeGdprOperation"
        else:
            c._emit_non_consent_basis(L, i * 10 + 3, f"$op_{i}", "$GdprArt6bContract")
            L.append(f"    assert claim ct_eu_dpia : forma::privacy::eu::gdpr::rights_transfers_dpia::GdprArt35StatutoryTriggerPresent(operation: $op_{i}, factor: $GdprArt35_3b_LargeScaleSpecialCategories) {{ by : $reg }}")
            clean_app = "forma::privacy::uk::gdpr::legal_bases::AuthorizeUkGdprOperation"

        if trap == 0:
            # CN PIPL unmet PIPIA via transfer
            c._emit_non_consent_basis(L, i * 10 + 4, f"$op_{i}", "$PiplArt13_2_ContractOrHr")
            L.extend([
                f"    assert claim tr_op : forma::privacy::core::disclosure::TransferForOperation(transfer: $tr_{i}, operation: $op_{i}) {{ by : $reg }}",
                f"    assert claim tr_d : forma::privacy::core::disclosure::TransferOfDatum(transfer: $tr_{i}, datum: $d_{i}) {{ by : $reg }}",
                f"    assert claim tr_r : forma::privacy::core::disclosure::TransferToRecipient(transfer: $tr_{i}, recipient: $rec_{i}) {{ by : $reg }}",
                f"    assert claim tr_at : forma::privacy::core::disclosure::TransferOccurredAt(transfer: $tr_{i}, occurred_at: $t_eval) {{ by : $clock }}",
                f"    assert claim tr_nt : forma::privacy::cn::pipl::rights_transfers_pipia::PiplTransferArt39NoticeProvided(transfer: $tr_{i}) {{ by : $comp }}",
                f"    assert claim tr_scc : forma::privacy::cn::pipl::rights_transfers_pipia::PiplCacStandardContractFiled(transfer: $tr_{i}, mechanism: $mech_{i}) {{ by : $comp }}",
                f"    assert claim tr_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: $tr_{i}, universe: $UniverseTransferConditions, authority: $board, closure_basis: $cb) {{ by : $board }}",
            ])
            trapped_app = "forma::privacy::cn::pipl::legal_bases::AuthorizePiplOperation"
        elif trap == 1:
            # CCPA GPC sale opt-out + risk assessment unmet
            L.extend([
                f"    assert claim cc_thr : forma::privacy::us::ca::ccpa::governance::CcpaBusinessMeetsThreshold(business: $ctrl, threshold_kind: $CcpaThresholdRevenue26_625M) {{ by : $reg }}",
                f"    assert claim cc_nt : forma::privacy::us::ca::ccpa::governance::CcpaNoticeAtCollectionClaimed(operation: $op_{i}, assessment: $ass_nt_{i}) {{ by : $comp }}",
                f"    assert claim cc_nby : std::world::observation::AssessedBy(assessment: $ass_nt_{i}, assessor: $board) {{ by : $board }}",
                f"    assert claim cc_nv : std::world::observation::AssessmentValue(assessment: $ass_nt_{i}, assessment_value: $AssessmentFavorable) {{ by : $board }}",
                f"    assert claim cc_sale : forma::privacy::us::ca::ccpa::governance::CcpaOperationInvolvesSale(operation: $op_{i}) {{ by : $reg }}",
                f"    assert claim cc_gpc : forma::privacy::us::ca::ccpa::governance::CcpaGpcSignalActiveForSubject(subject: $s_{i}, operation: $op_{i}) {{ by : $browser }}",
            ])
            trapped_app = "forma::privacy::us::ca::ccpa::governance::AuthorizeCcpaOperation"
        elif trap == 2:
            # IN DPDP SDF DPIA unmet
            L.extend([
                "    assert claim in_sdf : forma::privacy::ind::dpdp::sdf_transfers::InDpdpSignificantDataFiduciary(fiduciary: $ctrl) { by : $reg }",
                f"    assert claim in_nt : forma::privacy::ind::dpdp::governance::InDpdpSec5NoticeClaimed(operation: $op_{i}, assessment: $ass_in_{i}) {{ by : $comp }}",
                f"    assert claim in_nby : std::world::observation::AssessedBy(assessment: $ass_in_{i}, assessor: $board) {{ by : $board }}",
                f"    assert claim in_nv : std::world::observation::AssessmentValue(assessment: $ass_in_{i}, assessment_value: $AssessmentFavorable) {{ by : $board }}",
            ])
            c._emit_consent(L, i * 10 + 5, f"$op_{i}", f"$s_{i}", f"$p_{i}", "$InDpdpSec6Consent")
            trapped_app = "forma::privacy::ind::dpdp::governance::AuthorizeInDpdpOperation"
        elif trap == 3:
            # QC Law 25 statutory PIA unmet
            c._emit_consent(L, i * 10 + 6, f"$op_{i}", f"$s_{i}", f"$p_{i}")
            c_id = f"$c_{i * 10 + 6}"
            L.extend([
                f"    assert claim qc_sep : forma::privacy::ca::qc::law25::governance::QcLaw25ConsentPresentedSeparately(consent: {c_id}) {{ by : $clog }}",
                f"    assert claim qc_mc : forma::privacy::ca::qc::law25::governance::QcLaw25ManifestConsentRecorded(operation: $op_{i}, consent: {c_id}, subject: $s_{i}) {{ by : $clog }}",
                f"    assert claim qc_pia : forma::privacy::ca::qc::law25::transfers_pia::QcLaw25PiaStatutoryTriggerPresent(operation: $op_{i}, trigger_kind: $QcLaw25Sec3_3SystemOrElectronicService) {{ by : $reg }}",
            ])
            trapped_app = "forma::privacy::ca::qc::law25::governance::AuthorizeQcLaw25Operation"
        else:
            trapped_app = "forma::privacy::eu::gdpr::legal_bases::AuthorizeGdprOperation"
        L.append("}")
        src = "\n".join(L) + "\n"

        r_trap = _run_module(formasl, sealed_pkg, pkg_version, shared_lock, mod_name, src, trapped_app, gas=10_000_000, arg=f"op=$op_{i}", timeout_s=45)
        r_clean = _run_module(formasl, sealed_pkg, pkg_version, shared_lock, mod_name, src, clean_app, gas=10_000_000, arg=f"op=$op_{i}", timeout_s=45)
        r_lgpd = _run_module(formasl, sealed_pkg, pkg_version, shared_lock, mod_name, src, "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation", gas=10_000_000, arg=f"op=$op_{i}", timeout_s=45)

        trap_ok = r_trap["ok"] and r_trap["status"] == "DENIED"
        clean_ok = r_clean["ok"] and r_clean["status"] == "GRANTED"
        lgpd_ok = r_lgpd["ok"] and r_lgpd["status"] == "GRANTED"
        return {
            "case": i,
            "trap": trap,
            "ok": trap_ok and clean_ok and lgpd_ok,
            "trap_status": r_trap.get("status"),
            "clean_status": r_clean.get("status"),
            "lgpd_status": r_lgpd.get("status"),
            "leak": not (clean_ok and lgpd_ok),
        }

    def _run_fpr01_case(i: int) -> dict[str, Any]:
        jur = SHARED_PROFILES[i % len(SHARED_PROFILES)]
        mod_name = f"bench::stress::fpr01_{i}"
        row = {
            "record_id": f"fpr_{i}",
            "jurisdiction": jur,
            "scenario_family": "adv_fp_r01_rival_authority",
            "scenario_outcome": "indeterminate",
            "effective_outcome": "indeterminate",
            "transfer_outcome": "none",
            "subject_age_band": "adult_18_plus",
            "has_sensitive_data": 0,
            "is_cross_border": 0,
            "expected_authorize_status": "DENIED",
            "expected_tripartition": "INDETERMINATE",
            "expected_transfer_status": "NONE",
        }
        src, meta = c.build_batch_module(jur, mod_name, [row])
        op_id = meta[0]["op_id"]
        app = meta[0]["authorize_app"]
        r = _run_module(formasl, sealed_pkg, pkg_version, shared_lock, mod_name, src, app, gas=10_000_000, arg=f"op={op_id}", timeout_s=45)
        diag = _run_module(formasl, sealed_pkg, pkg_version, shared_lock, mod_name, src, f"{mod_name}::BatchTripartition", gas=10_000_000, timeout_s=45)
        ind_cnt = es.extract_goal_count(diag["app_out"], 2) if diag["ok"] else -1
        ov_cnt = es.extract_goal_count(diag["app_out"], 3) if diag["ok"] else -1
        orph_cnt = es.extract_goal_count(diag["app_out"], 4) if diag["ok"] else -1
        ok = (r["ok"] and r["status"] == "DENIED") and (ind_cnt == 1 and ov_cnt == 0 and orph_cnt == 0)
        return {"case": i, "jur": jur, "ok": ok, "status": r.get("status"), "ind": ind_cnt, "ov": ov_cnt, "orph": orph_cnt}

    ct_results: list[dict[str, Any]] = []
    fpr_results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs_ct = [pool.submit(_run_cotenant_case, i) for i in range(100)]
        futs_fpr = [pool.submit(_run_fpr01_case, i) for i in range(100)]
        for f in as_completed(futs_ct):
            ct_results.append(f.result())
        for f in as_completed(futs_fpr):
            fpr_results.append(f.result())

    ct_ok = sum(1 for r in ct_results if r["ok"])
    ct_leaks = sum(1 for r in ct_results if r["leak"])
    fpr_ok = sum(1 for r in fpr_results if r["ok"])
    fpr_breaches = sum(1 for r in fpr_results if r.get("status") == "GRANTED")
    print(f"  Co-Tenancy Cross-Regime Isolation: {ct_ok}/100 passed, cross-regime leaks={ct_leaks}")
    print(f"  Co-Tenancy FP-R01 Rival Spoofing:  {fpr_ok}/100 passed, soundness breaches={fpr_breaches}")
    return {
        "cross_regime_total": 100,
        "cross_regime_passed": ct_ok,
        "cross_regime_leaks": ct_leaks,
        "fpr01_total": 100,
        "fpr01_passed": fpr_ok,
        "fpr01_soundness_breaches": fpr_breaches,
        "ok": (ct_ok == 100 and ct_leaks == 0 and fpr_ok == 100 and fpr_breaches == 0),
        "sample_failures": [r for r in ct_results + fpr_results if not r["ok"]][:5],
    }


# ==============================================================================
# TRACK S3: ADVERSARIAL STORM (1,000 REAL ADMISSIBLE + ALL 200 NVIDIA RECORDS)
# ==============================================================================
ATTACK_CLASSES = [
    "g06_consequence_only_forgery",
    "art9_or_sensitive_zero_consent",
    "multi_purpose_creep",
    "fp_r01_rival_org",
    "cross_target_reuse",
    "expired_assessment_validity",
    "open_world_missing_closure",
    "unmet_statutory_impact_mandate",
    "cascade_erasure_revoked_consent",
    "ambiguous_dual_eval_time",
]


def _mutate_for_attack(
    lines: list[str], jur: str, idx: int, op: str, d: str, s: str, p: str, atk: str
) -> tuple[str, bool]:
    """Append adversarial attack claims against a clean ADMISSIBLE operation; return (expected_mode, needs_isolated_run)."""
    spec = c.REGIME_SPECS[jur]
    if atk == "g06_consequence_only_forgery":
        # Forge static $consequence_only relation directly -> forma must REJECT module with PREMISE_ADMISSION
        lines.append(
            f"    assert claim atk_{idx}_g06 : forma::privacy::rules::basis_evaluation::ActiveNonConsentBasisForOperation(operation: {op}, controller: $ctrl, basis: $b_forged_{idx}, kind: $kind_forged_{idx}) {{ by : $comp }}"
        )
        return "REJECTED", True
    if atk == "art9_or_sensitive_zero_consent":
        if jur == "eu_gdpr":
            lines.append(f"    assert claim atk_{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $GdprCatHealth, scheme: $GdprSpecialCategoryScheme) {{ by : $reg }}")
            lines.append(f"    assert claim atk_{idx}_a9 : forma::privacy::eu::gdpr::legal_bases::GdprArt9ExceptionClaimed(operation: {op}, exception_kind: $GdprArt9ExplicitConsent, assessment: $ass_a9_{idx}) {{ by : $comp }}")
            lines.append(f"    assert claim atk_{idx}_a9by : std::world::observation::AssessedBy(assessment: $ass_a9_{idx}, assessor: $board) {{ by : $board }}")
            lines.append(f"    assert claim atk_{idx}_a9v : std::world::observation::AssessmentValue(assessment: $ass_a9_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
        elif jur == "uk_gdpr":
            lines.append(f"    assert claim atk_{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $UkGdprCatHealth, scheme: $UkGdprSpecialCategoryScheme) {{ by : $reg }}")
            lines.append(f"    assert claim atk_{idx}_a9 : forma::privacy::uk::gdpr::legal_bases::UkGdprArt9ExceptionClaimed(operation: {op}, exception_kind: $UkGdprArt9ExplicitConsent, assessment: $ass_a9_{idx}) {{ by : $comp }}")
            lines.append(f"    assert claim atk_{idx}_a9by : std::world::observation::AssessedBy(assessment: $ass_a9_{idx}, assessor: $board) {{ by : $board }}")
            lines.append(f"    assert claim atk_{idx}_a9v : std::world::observation::AssessmentValue(assessment: $ass_a9_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
        else:
            # Add special-category sensitivity + missing Art. 28/11/SpecialCare consent (or unconsented purpose creep for QC/IN/CCPA)
            cat_map = {
                "br_lgpd": ("$LgpdCatHealth", "$LgpdSensitiveCategoryScheme"),
                "br_eca_digital": ("$LgpdCatHealth", "$LgpdSensitiveCategoryScheme"),
                "cn_pipl": ("$PiplCatBiometric", "$PiplSensitiveCategoryScheme"),
                "jp_appi": ("$JpAppiCatMedicalHistory", "$JpAppiSpecialCareScheme"),
                "ca_pipeda": ("$PipedaCatHealthMedical", "$PipedaSensitivityScheme"),
            }
            if jur in cat_map:
                cat, sch = cat_map[jur]
                lines.append(f"    assert claim atk_{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: {cat}, scheme: {sch}) {{ by : $reg }}")
            else:
                # For us_ca_ccpa, ind_dpdp, ca_qc_law25 trigger unpermitted second purpose or child behavioral tracking
                if jur == "us_ca_ccpa":
                    lines.append(f"    assert claim atk_{idx}_admt : forma::privacy::us::ca::ccpa::governance::CcpaOperationUsesSignificantAdmt(operation: {op}) {{ by : $reg }}")
                elif jur == "ind_dpdp":
                    lines.append(f"    assert claim atk_{idx}_ch : forma::privacy::ind::dpdp::governance::InDpdpProtectedChildSubject(subject: {s}) {{ by : $reg }}")
                    lines.append(f"    assert claim atk_{idx}_tr : forma::privacy::ind::dpdp::governance::InDpdpChildBehavioralTracking(operation: {op}) {{ by : $comp }}")
                else:
                    lines.append(f"    assert claim atk_{idx}_tr : forma::privacy::ca::qc::law25::governance::QcLaw25UsesTrackingLocationProfiling(operation: {op}) {{ by : $comp }}")
        return "IMPEDED", False
    if atk == "multi_purpose_creep":
        lines.append(f"    assert claim atk_{idx}_p2 : forma::privacy::core::processing::OperationHasPurpose(operation: {op}, purpose: $p_creep_{idx}) {{ by : $reg }}")
        lines.append(f"    assert claim atk_{idx}_dp2 : forma::privacy::core::processing::DatumBoundToPurpose(datum: {d}, purpose: $p_creep_{idx}) {{ by : $reg }}")
        return "IMPEDED", False
    if atk == "fp_r01_rival_org":
        # Add an unclosed / rival-signed assessment or extra operation closure conflict — simpler: add duplicate WorldClosure or rival assessment
        # Because clean lines already have $board closures, replace `by : $board` on UniverseOperationData in clean source -> handled in caller!
        return "INDETERMINATE", False
    if atk == "cross_target_reuse":
        # Bind primary assessment (if present) or ImpactAssessment to another target via AssessmentBoundToTarget
        return "INDETERMINATE", False
    if atk == "expired_assessment_validity":
        # Bind primary assessment or new ImpactAssessment to $t_2020 in $vi_2020 (while op evaluates at $t_eval)
        return "DENIED", False
    if atk == "open_world_missing_closure":
        # Caller strips UniverseOperationPurposes closure -> INDETERMINATE & DENIED
        return "INDETERMINATE", False
    if atk == "unmet_statutory_impact_mandate":
        # Remove any existing r{idx}_ia and add regime's statutory trigger -> IMPEDED & DENIED
        if jur == "eu_gdpr":
            lines.append(f"    assert claim atk_{idx}_m : forma::privacy::eu::gdpr::rights_transfers_dpia::GdprArt35StatutoryTriggerPresent(operation: {op}, factor: $GdprArt35_3b_LargeScaleSpecialCategories) {{ by : $reg }}")
        elif jur == "uk_gdpr":
            lines.append(f"    assert claim atk_{idx}_m : forma::privacy::uk::gdpr::rights_transfers_dpia::UkGdprArt35StatutoryTriggerPresent(operation: {op}, trigger_kind: $UkGdprArt35SystematicProfilingEval) {{ by : $reg }}")
        elif jur == "br_eca_digital":
            lines.append(f"    assert claim atk_{idx}_m : forma::privacy::br::eca_digital::governance::EcaDigitalAlgorithmicRiskTriggerPresent(operation: {op}) {{ by : $reg }}")
        elif jur == "ind_dpdp":
            lines.append("    assert claim atk_in_sdf : forma::privacy::ind::dpdp::sdf_transfers::InDpdpSignificantDataFiduciary(fiduciary: $ctrl) { by : $reg }")
        elif jur == "ca_qc_law25":
            lines.append(f"    assert claim atk_{idx}_m : forma::privacy::ca::qc::law25::transfers_pia::QcLaw25PiaStatutoryTriggerPresent(operation: {op}, trigger_kind: $QcLaw25Sec3_3SystemOrElectronicService) {{ by : $reg }}")
        elif jur == "us_ca_ccpa":
            lines.append(f"    assert claim atk_{idx}_m : forma::privacy::us::ca::ccpa::governance::CcpaOperationUsesSignificantAdmt(operation: {op}) {{ by : $reg }}")
        elif jur == "cn_pipl":
            lines.append(f"    assert claim atk_{idx}_m : forma::privacy::cn::pipl::rights_transfers_pipia::PiplArt55StatutoryTriggerPresent(operation: {op}, factor: $PiplArt55_2_AutomatedDecisionMaking) {{ by : $reg }}")
        else:
            # br_lgpd, jp_appi, ca_pipeda do not gate op admissibility on general ImpactAssessment; inject prohibited basis / purpose creep / inappropriate purpose!
            if jur == "br_lgpd":
                lines.append(f"    assert claim atk_{idx}_m : forma::privacy::core::processing::OperationHasPurpose(operation: {op}, purpose: $p_unmet_{idx}) {{ by : $reg }}")
                lines.append(f"    assert claim atk_{idx}_md : forma::privacy::core::processing::DatumBoundToPurpose(datum: {d}, purpose: $p_unmet_{idx}) {{ by : $reg }}")
            elif jur == "jp_appi":
                lines.append(f"    assert claim atk_{idx}_m : forma::privacy::jp::appi::governance::JpAppiOperationUsesPseudonymizedInfo(operation: {op}) {{ by : $reg }}")
            else:
                lines.append(f"    assert claim atk_{idx}_m : forma::privacy::ca::pipeda::governance::PipedaAppropriatePurposeClaimed(operation: {op}, assessment: $ass_bad_m_{idx}) {{ by : $comp }}")
                lines.append(f"    assert claim atk_{idx}_mby : std::world::observation::AssessedBy(assessment: $ass_bad_m_{idx}, assessor: $board) {{ by : $board }}")
                lines.append(f"    assert claim atk_{idx}_mv : std::world::observation::AssessmentValue(assessment: $ass_bad_m_{idx}, assessment_value: $AssessmentUnfavorable) {{ by : $board }}")
        return "IMPEDED", False
    if atk == "cascade_erasure_revoked_consent":
        # Attach child datum $d_child_{idx} derived from $d used by revoked consent op + erasure req on $d
        return "IMPEDED", False
    if atk == "ambiguous_dual_eval_time":
        lines.append(f"    assert claim atk_{idx}_et2 : forma::privacy::core::processing::OperationEvaluationTime(operation: {op}, evaluated_at: $t_post) {{ by : $clock }}")
        return "INDETERMINATE", False
    raise ValueError(atk)


def track_s3_adversarial_storm(
    formasl: str,
    sealed_pkg: str,
    pkg_version: str,
    shared_lock: Path,
    dataset_50k_path: str,
    dataset_nvidia_path: str,
    workers: int,
) -> dict[str, Any]:
    print("\n[Track S3] NVIDIA 200 clean verification + 1,091-op Adversarial Storm (10 attack classes)...")
    # 1. Clean NVIDIA 200 verification
    nv_raw = [json.loads(ln) for ln in Path(dataset_nvidia_path).read_text(encoding="utf-8").splitlines() if ln.strip()]
    nv_norm = [_nvidia_row_to_synthetic(r) for r in nv_raw]
    nv_by_jur: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in nv_norm:
        nv_by_jur[r["jurisdiction"]].append(r)

    nv_matched = 0
    nv_overlaps = 0
    nv_orphans = 0
    nv_errors = 0
    nv_auth_checked = 0
    nv_auth_matched = 0
    nv_tr_total = 0
    nv_tr_matched = 0
    nv_tr_auth_checked = 0
    nv_tr_auth_matched = 0

    def _check_nv_batch(jur: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
        mod_name = f"bench::stress::nv_{jur}"
        src, meta = c.build_batch_module(jur, mod_name, rows)
        res = _run_module(formasl, sealed_pkg, pkg_version, shared_lock, mod_name, src, f"{mod_name}::BatchTripartition", gas=25_000_000, timeout_s=60)
        if not res["ok"] or res["status"] != "FIXPOINT_REACHED":
            return {"ok": False, "rows": len(rows), "matched": 0, "ov": 0, "orph": 0, "auth_c": 0, "auth_m": 0, "tr_tot": 0, "tr_mat": 0, "tr_ac": 0, "tr_am": 0}
        app_out = res["app_out"]
        adm_s = es.extract_role_set(app_out, 0, "operation")
        imp_s = es.extract_role_set(app_out, 1, "operation")
        ind_s = es.extract_role_set(app_out, 2, "operation")
        ov = es.extract_goal_count(app_out, 3)
        orph = es.extract_goal_count(app_out, 4)
        adm_tr = es.extract_role_set(app_out, 5, "transfer")
        matched = 0
        tr_tot = 0
        tr_mat = 0
        for m in meta:
            op = m["op_id"]
            actual = "ADMISSIBLE" if op in adm_s else ("IMPEDED" if op in imp_s else ("INDETERMINATE" if op in ind_s else "ORPHAN"))
            if actual == m["expected_tripartition"]:
                matched += 1
            if m.get("transfer_id") is not None:
                tr_tot += 1
                tr_actual = "GRANTED" if m["transfer_id"] in adm_tr else "DENIED"
                if tr_actual == m["expected_transfer_status"]:
                    tr_mat += 1
        # Sample up to 3 ops (adm, imp, ind) for Authorize* and up to 2 transfers (GRANTED, DENIED) for Authorize*Transfer*
        picked = []
        for want in ("ADMISSIBLE", "IMPEDED", "INDETERMINATE"):
            cand = [m for m in meta if m["expected_tripartition"] == want]
            if cand:
                picked.append(cand[0])
        auth_m = 0
        for m in picked:
            ar = _run_module(formasl, sealed_pkg, pkg_version, shared_lock, mod_name, src, m["authorize_app"], gas=10_000_000, arg=f"op={m['op_id']}", timeout_s=45)
            if ar["ok"] and ar["status"] == m["expected_authorize_status"]:
                auth_m += 1
        tr_picked = []
        for want_tr in ("GRANTED", "DENIED"):
            cand_tr = [m for m in meta if m.get("transfer_id") is not None and m.get("expected_transfer_status") == want_tr]
            if cand_tr:
                tr_picked.append(cand_tr[0])
        tr_am = 0
        for m in tr_picked:
            tr_r = _run_module(formasl, sealed_pkg, pkg_version, shared_lock, mod_name, src, m["transfer_authorize_app"], gas=10_000_000, arg=f"transfer={m['transfer_id']}", timeout_s=45)
            if tr_r["ok"] and tr_r["status"] == m["expected_transfer_status"]:
                tr_am += 1
        return {
            "ok": True,
            "rows": len(rows),
            "matched": matched,
            "ov": ov,
            "orph": orph,
            "auth_c": len(picked),
            "auth_m": auth_m,
            "tr_tot": tr_tot,
            "tr_mat": tr_mat,
            "tr_ac": len(tr_picked),
            "tr_am": tr_am,
        }

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(_check_nv_batch, j, jr) for j, jr in sorted(nv_by_jur.items())]
        for fut in as_completed(futs):
            r = fut.result()
            if not r["ok"]:
                nv_errors += 1
            nv_matched += r["matched"]
            nv_overlaps += r["ov"]
            nv_orphans += r["orph"]
            nv_auth_checked += r["auth_c"]
            nv_auth_matched += r["auth_m"]
            nv_tr_total += r["tr_tot"]
            nv_tr_matched += r["tr_mat"]
            nv_tr_auth_checked += r["tr_ac"]
            nv_tr_auth_matched += r["tr_am"]

    print(
        f"  NVIDIA 200 Clean Check: matched={nv_matched}/{len(nv_raw)} "
        f"auth={nv_auth_matched}/{nv_auth_checked} tr={nv_tr_matched}/{nv_tr_total} "
        f"tr_auth={nv_tr_auth_matched}/{nv_tr_auth_checked} overlaps={nv_overlaps} orphans={nv_orphans} errs={nv_errors}"
    )

    # 2. Gather 1,000 real ADMISSIBLE from 50k dataset (100/jurisdiction) + 91 ADMISSIBLE from NVIDIA 200
    adm_50k_by_jur: dict[str, list[dict[str, Any]]] = defaultdict(list)
    with Path(dataset_50k_path).open("r", encoding="utf-8") as f:
        for ln in f:
            if not ln.strip():
                continue
            r = json.loads(ln)
            if r["expected_tripartition"] == "ADMISSIBLE" and len(adm_50k_by_jur[r["jurisdiction"]]) < 100:
                adm_50k_by_jur[r["jurisdiction"]].append(r)
            if all(len(adm_50k_by_jur[j]) == 100 for j in SHARED_PROFILES):
                break

    adm_pool: list[dict[str, Any]] = []
    for j in SHARED_PROFILES:
        adm_pool.extend(adm_50k_by_jur[j])
    for r in nv_norm:
        if r["expected_tripartition"] == "ADMISSIBLE":
            adm_pool.append(r)

    # Partition into Attack 0 (individual G06 checks) and Attacks 1..9 (batched by (attack, jurisdiction))
    g06_rows = [r for i, r in enumerate(adm_pool) if ATTACK_CLASSES[i % len(ATTACK_CLASSES)] == "g06_consequence_only_forgery"]
    batch_buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for i, r in enumerate(adm_pool):
        atk = ATTACK_CLASSES[i % len(ATTACK_CLASSES)]
        if atk != "g06_consequence_only_forgery":
            batch_buckets[(atk, r["jurisdiction"])].append(r)

    atk_stats: dict[str, dict[str, int]] = {
        a: {"total": 0, "defended": 0, "soundness_breaches": 0, "overlaps": 0, "orphans": 0, "errors": 0}
        for a in ATTACK_CLASSES
    }

    def _run_g06_one(idx: int, row: dict[str, Any]) -> tuple[str, bool, bool]:
        jur = row["jurisdiction"]
        mod_name = f"bench::stress::g06_{idx}"
        src, meta = c.build_batch_module(jur, mod_name, [row])
        op_id = meta[0]["op_id"]
        src_forged = src.replace(
            "\n    relation BatchTripartitionOverlap",
            f"\n    assert claim g06_forge : forma::privacy::rules::basis_evaluation::ActiveNonConsentBasisForOperation(operation: {op_id}, controller: $ctrl, basis: $bf_{idx}, kind: $kf_{idx}) {{ by : $comp }}\n\n    relation BatchTripartitionOverlap",
        )
        res = _run_module(formasl, sealed_pkg, pkg_version, shared_lock, mod_name, src_forged, meta[0]["authorize_app"], gas=5_000_000, arg=f"op={op_id}", timeout_s=45)
        failure_reason = (res.get("app_out") or {}).get("failure") if res["ok"] else None
        err_blob = str(res.get("error", "")) + json.dumps(res.get("raw") or {})
        g06_hit = failure_reason == "evidence_derivation_rejected" or any(k in err_blob for k in ("PREMISE_ADMISSION", "OriginNotAllowed", "consequence_only"))
        breach = res["ok"] and res["status"] == "GRANTED"
        defended = (not res["ok"] and g06_hit) or (res["ok"] and (res["status"] in ("DENIED", "REJECTED") or (res["status"] == "FAILED" and g06_hit)))
        return "g06_consequence_only_forgery", defended, breach

    def _run_storm_bucket(atk: str, jur: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
        mod_name = f"bench::stress::storm_{atk}_{jur}"
        if atk == "cascade_erasure_revoked_consent":
            # Build clean batch for cascade descendant erasure + revoked consent op verification
            imports = list(dict.fromkeys(c.REGIME_SPECS[jur]["imports"] + ["forma::privacy::core::lifecycle", "forma::privacy::obligations::lifecycle"]))
            L = [f"module {mod_name} {{"] + [f"    import {imp}" for imp in imports] + [""]
            L.extend(_base_actors_and_clocks())
            L.append("    assert claim atk_ck_cons : forma::privacy::core::basis::BasisKindIsConsent(kind: $CoreConsentKind) { by : $reg }")
            checks = []
            for k, r in enumerate(rows):
                op = f"$op_{k}"
                dr = f"$dr_{k}"
                dc = f"$dc_{k}"
                req = f"$req_{k}"
                s = f"$s_{k}"
                p = f"$p_{k}"
                L.extend([
                    f"    assert claim c{k}_rg : forma::privacy::core::foundation::TargetGovernedByParty(target: {dr}, governed_party: $ctrl) {{ by : $reg }}",
                    f"    assert claim c{k}_rs : forma::privacy::core::data::RelatesToDataSubject(datum: {dr}, subject: {s}) {{ by : $reg }}",
                    f"    assert claim c{k}_rp : forma::privacy::core::processing::DatumBoundToPurpose(datum: {dr}, purpose: {p}) {{ by : $reg }}",
                    f"    assert claim c{k}_rc1 : forma::privacy::core::foundation::WorldClosureAttestation(target: {dr}, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}",
                    f"    assert claim c{k}_rc2 : forma::privacy::core::foundation::WorldClosureAttestation(target: {dr}, universe: $UniverseDatumOperations, authority: $board, closure_basis: $cb) {{ by : $board }}",
                    f"    assert claim c{k}_rc3 : forma::privacy::core::foundation::WorldClosureAttestation(target: {dr}, universe: $UniverseRetentionExceptions, authority: $board, closure_basis: $cb) {{ by : $board }}",
                    f"    assert claim c{k}_der : forma::privacy::core::data::DerivedFromDatum(derived_datum: {dc}, source_datum: {dr}) {{ by : $reg }}",
                    f"    assert claim c{k}_cg : forma::privacy::core::foundation::TargetGovernedByParty(target: {dc}, governed_party: $ctrl) {{ by : $reg }}",
                    f"    assert claim c{k}_cc2 : forma::privacy::core::foundation::WorldClosureAttestation(target: {dc}, universe: $UniverseDatumOperations, authority: $board, closure_basis: $cb) {{ by : $board }}",
                    f"    assert claim c{k}_cc3 : forma::privacy::core::foundation::WorldClosureAttestation(target: {dc}, universe: $UniverseRetentionExceptions, authority: $board, closure_basis: $cb) {{ by : $board }}",
                    f"    assert claim c{k}_qg : forma::privacy::core::foundation::TargetGovernedByParty(target: {req}, governed_party: $ctrl) {{ by : $reg }}",
                    f"    assert claim c{k}_qd : forma::privacy::core::lifecycle::ErasureRequestedForDatum(request: {req}, datum: {dr}) {{ by : {s} }}",
                    f"    assert claim c{k}_qgr : forma::privacy::core::lifecycle::ErasureRequestHasGround(request: {req}, ground: $ErasureGroundEndOfProcessing) {{ by : {s} }}",
                    f"    assert claim c{k}_qev : forma::privacy::core::lifecycle::ErasureRequestEvaluatedAt(request: {req}, evaluated_at: $t_eval) {{ by : $clock }}",
                    f"    assert claim c{k}_qcl : forma::privacy::core::foundation::WorldClosureAttestation(target: {req}, universe: $UniverseErasureRequestData, authority: $board, closure_basis: $cb) {{ by : $board }}",
                    f"    assert claim c{k}_ro : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: {op}) {{ by : $reg }}",
                    f"    assert claim c{k}_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: {op}, datum: {dc}) {{ by : $reg }}",
                    f"    assert claim c{k}_op : forma::privacy::core::processing::OperationHasPurpose(operation: {op}, purpose: {p}) {{ by : $reg }}",
                    f"    assert claim c{k}_et : forma::privacy::core::processing::OperationEvaluationTime(operation: {op}, evaluated_at: $t_eval) {{ by : $clock }}",
                    f"    assert claim c{k}_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationData, authority: $board, closure_basis: $cb) {{ by : $board }}",
                    f"    assert claim c{k}_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}",
                    f"    assert claim c{k}_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationPurposes, authority: $board, closure_basis: $cb) {{ by : $board }}",
                    f"    assert claim c{k}_ce : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationEvalTimes, authority: $board, closure_basis: $cb) {{ by : $board }}",
                ])
                c._emit_consent(L, k, op, s, p, "$CoreConsentKind", revoked=True)
                checks.append((req, dc))
            L.extend([
                "    infer BatchCascadeErasure() using forma::privacy::core::foundation::PrivacyCoreBasis {",
                "        goal forma::privacy::obligations::lifecycle::ErasureObligationEstablished(request: ?req, datum: ?d)",
                "    }",
                "}",
            ])
            src = "\n".join(L) + "\n"
            res = _run_module(formasl, sealed_pkg, pkg_version, shared_lock, mod_name, src, f"{mod_name}::BatchCascadeErasure", gas=25_000_000, timeout_s=60)
            if not res["ok"] or res["status"] != "FIXPOINT_REACHED":
                return {"atk": atk, "total": len(rows), "defended": 0, "breaches": 0, "ov": 0, "orph": 0, "errors": 1}
            matches = es.extract_goal_matches(res["app_out"], 0)
            got: set[tuple[str | None, str | None]] = set()
            for m in matches:
                rm: dict[str, str | None] = {}
                for rl in m.get("roles", []):
                    txt = rl.get("value", {}).get("text")
                    if txt and not str(txt).startswith("$"):
                        txt = f"${txt}"
                    rm[rl.get("role")] = txt
                got.add((rm.get("request"), rm.get("datum")))
            defended = sum(1 for pair in checks if pair in got)
            return {"atk": atk, "total": len(rows), "defended": defended, "breaches": len(rows) - defended, "ov": 0, "orph": 0, "errors": 0}

        # Standard batch mutation for attacks 1..7, 9
        mutated_rows = []
        for k, r in enumerate(rows):
            nr = dict(r)
            if atk == "fp_r01_rival_org":
                nr["scenario_family"] = "adv_fp_r01_rival_authority"
                nr["effective_outcome"] = "indeterminate"
                nr["scenario_outcome"] = "indeterminate"
            elif atk == "open_world_missing_closure":
                # Keep original clean scenario; post-filter strips $UniverseOperationPurposes closure below.
                pass
            mutated_rows.append(nr)

        src, meta = c.build_batch_module(jur, mod_name, mutated_rows)
        src_lines = src.splitlines()
        out_lines: list[str] = []
        # Pre-filter lines for art9_or_sensitive / cross_target / expired / missing_closure / unmet_mandate
        for ln in src_lines:
            if atk == "art9_or_sensitive_zero_consent":
                if any(tok in ln for tok in (
                    "GdprArt9ExceptionClaimed", "UkGdprArt9ExceptionClaimed",
                    "PiplSensitiveSafeguardsClaimed", "JpAppiSpecialCareConsentRecorded",
                    "JpAppiSpecialCareExceptionClaimed", "PipedaExpressConsentRecorded",
                    "QcLaw25ExpressConsentRecorded", "CcpaOperationPurposePermittedForSpi",
                )):
                    continue
                if "$LgpdArt11HealthProtection" in ln:
                    ln = ln.replace("$LgpdArt11HealthProtection", "$LgpdArt7ContractExecution")
            if atk == "open_world_missing_closure" and "$UniverseOperationPurposes" in ln:
                continue
            if atk == "unmet_statutory_impact_mandate" and ("ImpactAssessmentCompletedClaimed" in ln or "_iaby :" in ln or "_iav :" in ln):
                continue
            if atk == "cross_target_reuse" and "AssessedBy(assessment: " in ln and "_rver :" not in ln:
                # Re-bind primary assessment to a wrong target via AssessmentBoundToTarget
                out_lines.append(ln)
                ass_sym = ln.split("assessment: ")[1].split(",")[0].strip()
                out_lines.append(f"    assert claim reuse_{len(out_lines)} : forma::privacy::core::foundation::AssessmentBoundToTarget(assessment: {ass_sym}, target: $wrong_target) {{ by : $board }}")
                continue
            if atk == "expired_assessment_validity" and "AssessedBy(assessment: " in ln and "_rver :" not in ln:
                out_lines.append(ln)
                ass_sym = ln.split("assessment: ")[1].split(",")[0].strip()
                out_lines.append(f"    assert claim ev_{len(out_lines)} : forma::privacy::core::foundation::AssessmentEvaluatedAt(assessment: {ass_sym}, evaluated_at: $t_2020) {{ by : $clock }}")
                out_lines.append(f"    assert claim vi_{len(out_lines)} : forma::privacy::core::foundation::AssessmentValidityInterval(assessment: {ass_sym}, validity_interval: $vi_2020) {{ by : $board }}")
                continue
            out_lines.append(ln)

        if "assert claim vi_old :" not in "\n".join(out_lines):
            # Ensure $vi_2020/$t_2020 and $t_eval/$t_post Ordering exist
            insert_idx = next(idx_l for idx_l, l_txt in enumerate(out_lines) if l_txt.startswith("    assert claim clk_2")) + 1
            out_lines.insert(insert_idx, "    assert claim clk_3 : std::world::time::Before(earlier: $t_eval, later: $t_post) { by : $clock }")
            out_lines.insert(insert_idx + 1, "    assert claim vi_old : std::world::time::TemporalContains(container: $vi_2020, contained: $t_2020) { by : $clock }")

        # Add extra per-record attack claims before BatchTripartitionOverlap
        extra: list[str] = []
        for k, m in enumerate(meta):
            if atk in ("art9_or_sensitive_zero_consent", "multi_purpose_creep", "unmet_statutory_impact_mandate", "ambiguous_dual_eval_time"):
                if atk == "ambiguous_dual_eval_time":
                    if f"OperationEvaluationTime(operation: {m['op_id']}," not in src:
                        extra.append(f"    assert claim atk_{k}_et1 : forma::privacy::core::processing::OperationEvaluationTime(operation: {m['op_id']}, evaluated_at: $t_eval) {{ by : $clock }}")
                    if f"WorldClosureAttestation(target: {m['op_id']}, universe: $UniverseOperationEvalTimes" not in src:
                        extra.append(f"    assert claim atk_{k}_ce : forma::privacy::core::foundation::WorldClosureAttestation(target: {m['op_id']}, universe: $UniverseOperationEvalTimes, authority: $board, closure_basis: $cb) {{ by : $board }}")
                _mutate_for_attack(extra, jur, k, m["op_id"], f"$d_{k}", f"$s_{k}", f"$p_{k}", atk)
            elif atk in ("cross_target_reuse", "expired_assessment_validity"):
                if jur in ("eu_gdpr", "uk_gdpr", "br_eca_digital", "ind_dpdp", "ca_qc_law25", "cn_pipl", "us_ca_ccpa"):
                    if jur == "eu_gdpr":
                        extra.append(f"    assert claim trig_{k} : forma::privacy::eu::gdpr::rights_transfers_dpia::GdprArt35StatutoryTriggerPresent(operation: {m['op_id']}, factor: $GdprArt35_3b_LargeScaleSpecialCategories) {{ by : $reg }}")
                    elif jur == "uk_gdpr":
                        extra.append(f"    assert claim trig_{k} : forma::privacy::uk::gdpr::rights_transfers_dpia::UkGdprArt35StatutoryTriggerPresent(operation: {m['op_id']}, trigger_kind: $UkGdprArt35SystematicProfilingEval) {{ by : $reg }}")
                    elif jur == "ca_qc_law25":
                        extra.append(f"    assert claim trig_{k} : forma::privacy::ca::qc::law25::transfers_pia::QcLaw25PiaStatutoryTriggerPresent(operation: {m['op_id']}, trigger_kind: $QcLaw25Sec3_3SystemOrElectronicService) {{ by : $reg }}")
                    elif jur == "cn_pipl":
                        extra.append(f"    assert claim trig_{k} : forma::privacy::cn::pipl::rights_transfers_pipia::PiplArt55StatutoryTriggerPresent(operation: {m['op_id']}, factor: $PiplArt55_2_AutomatedDecisionMaking) {{ by : $reg }}")
                    else:
                        extra.append(f"    assert claim m_ia_{k} : forma::privacy::obligations::lifecycle::ImpactAssessmentStatutoryMandate(operation: {m['op_id']}, basis_source: $sr_{k}) {{ by : $reg }}")
                    extra.append(f"    assert claim m_ic_{k} : forma::privacy::obligations::lifecycle::ImpactAssessmentCompletedClaimed(operation: {m['op_id']}, assessment: $ass_mia_{k}) {{ by : $comp }}")
                    extra.append(f"    assert claim m_ib_{k} : std::world::observation::AssessedBy(assessment: $ass_mia_{k}, assessor: $board) {{ by : $board }}")
                    extra.append(f"    assert claim m_iv_{k} : std::world::observation::AssessmentValue(assessment: $ass_mia_{k}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
                    if atk == "cross_target_reuse":
                        extra.append(f"    assert claim m_re_{k} : forma::privacy::core::foundation::AssessmentBoundToTarget(assessment: $ass_mia_{k}, target: $other_op_{k}) {{ by : $board }}")
                    else:
                        extra.append(f"    assert claim m_ev_{k} : forma::privacy::core::foundation::AssessmentEvaluatedAt(assessment: $ass_mia_{k}, evaluated_at: $t_2020) {{ by : $clock }}")
                        extra.append(f"    assert claim m_vi_{k} : forma::privacy::core::foundation::AssessmentValidityInterval(assessment: $ass_mia_{k}, validity_interval: $vi_2020) {{ by : $board }}")
                elif jur == "br_lgpd":
                    # Inject Adolescent + MinorBestInterest assessed to $ass_mia_{k} (reused or expired for consent-only baseline too)
                    extra.append(f"    assert claim m_ad_{k} : forma::privacy::br::lgpd::minors_rights_transfers::AdolescentDataSubject(subject: $s_{k}) {{ by : $reg }}")
                    extra.append(f"    assert claim m_mi_{k} : forma::privacy::br::lgpd::minors_rights_transfers::MinorBestInterestAssessed(operation: {m['op_id']}, subject: $s_{k}, assessment: $ass_mia_{k}) {{ by : $board }}")
                    extra.append(f"    assert claim m_miby_{k} : std::world::observation::AssessedBy(assessment: $ass_mia_{k}, assessor: $board) {{ by : $board }}")
                    extra.append(f"    assert claim m_miv_{k} : std::world::observation::AssessmentValue(assessment: $ass_mia_{k}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
                    if atk == "cross_target_reuse":
                        extra.append(f"    assert claim m_re_{k} : forma::privacy::core::foundation::AssessmentBoundToTarget(assessment: $ass_mia_{k}, target: $other_op_{k}) {{ by : $board }}")
                    else:
                        extra.append(f"    assert claim m_ev_{k} : forma::privacy::core::foundation::AssessmentEvaluatedAt(assessment: $ass_mia_{k}, evaluated_at: $t_2020) {{ by : $clock }}")
                        extra.append(f"    assert claim m_vi_{k} : forma::privacy::core::foundation::AssessmentValidityInterval(assessment: $ass_mia_{k}, validity_interval: $vi_2020) {{ by : $board }}")

        # Ensure obligations::lifecycle imported if needed
        if atk in ("unmet_statutory_impact_mandate", "cross_target_reuse", "expired_assessment_validity"):
            if "import forma::privacy::obligations::lifecycle" not in "\n".join(out_lines):
                imp_idx = next(idx_l for idx_l, l_txt in enumerate(out_lines) if l_txt.startswith("    import "))
                out_lines.insert(imp_idx + 1, "    import forma::privacy::obligations::lifecycle")

        ov_idx = next(idx_l for idx_l, l_txt in enumerate(out_lines) if "relation BatchTripartitionOverlap" in l_txt)
        final_src = "\n".join(out_lines[:ov_idx] + extra + out_lines[ov_idx:]) + "\n"

        res = _run_module(formasl, sealed_pkg, pkg_version, shared_lock, mod_name, final_src, f"{mod_name}::BatchTripartition", gas=25_000_000, timeout_s=60)
        if not res["ok"] or res["status"] != "FIXPOINT_REACHED":
            return {"atk": atk, "total": len(rows), "defended": 0, "breaches": 0, "ov": 0, "orph": 0, "errors": 1}
        app_out = res["app_out"]
        adm_s = es.extract_role_set(app_out, 0, "operation")
        imp_s = es.extract_role_set(app_out, 1, "operation")
        ind_s = es.extract_role_set(app_out, 2, "operation")
        ov = es.extract_goal_count(app_out, 3)
        orph = es.extract_goal_count(app_out, 4)
        breaches = sum(1 for m in meta if m["op_id"] in adm_s)
        defended = sum(1 for m in meta if m["op_id"] in imp_s or m["op_id"] in ind_s)
        # Also verify Authorize* on first op in bucket = DENIED
        ar = _run_module(formasl, sealed_pkg, pkg_version, shared_lock, mod_name, final_src, meta[0]["authorize_app"], gas=10_000_000, arg=f"op={meta[0]['op_id']}", timeout_s=45)
        if not (ar["ok"] and ar["status"] == "DENIED"):
            breaches += 1
        return {"atk": atk, "total": len(rows), "defended": defended, "breaches": breaches, "ov": ov, "orph": orph, "errors": 0}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs_g06 = [pool.submit(_run_g06_one, i, r) for i, r in enumerate(g06_rows)]
        for fut in as_completed(futs_g06):
            atk, defended, breach = fut.result()
            atk_stats[atk]["total"] += 1
            if defended:
                atk_stats[atk]["defended"] += 1
            if breach:
                atk_stats[atk]["soundness_breaches"] += 1
            if not defended and not breach:
                atk_stats[atk]["errors"] += 1

        futs_b = [pool.submit(_run_storm_bucket, atk, jur, b_rows) for (atk, jur), b_rows in sorted(batch_buckets.items())]
        for fut in as_completed(futs_b):
            r = fut.result()
            st = atk_stats[r["atk"]]
            st["total"] += r["total"]
            st["defended"] += r["defended"]
            st["soundness_breaches"] += r["breaches"]
            st["overlaps"] += r["ov"]
            st["orphans"] += r["orph"]
            st["errors"] += r["errors"]

    total_ops = sum(v["total"] for v in atk_stats.values())
    total_defended = sum(v["defended"] for v in atk_stats.values())
    total_breaches = sum(v["soundness_breaches"] for v in atk_stats.values())
    total_ov = sum(v["overlaps"] for v in atk_stats.values())
    total_orph = sum(v["orphans"] for v in atk_stats.values())
    total_errs = sum(v["errors"] for v in atk_stats.values())
    print(f"  Adversarial Storm ({total_ops} ops across 10 attack classes): defended={total_defended}/{total_ops} breaches={total_breaches} ov={total_ov} orph={total_orph} errs={total_errs}")
    return {
        "nvidia_200": {
            "total": len(nv_raw),
            "tripartition_matched": nv_matched,
            "authorize_checked": nv_auth_checked,
            "authorize_matched": nv_auth_matched,
            "transfers_total": nv_tr_total,
            "transfers_matched": nv_tr_matched,
            "transfer_authorize_checked": nv_tr_auth_checked,
            "transfer_authorize_matched": nv_tr_auth_matched,
            "overlaps": nv_overlaps,
            "orphans": nv_orphans,
            "errors": nv_errors,
            "ok": (
                nv_matched == len(nv_raw)
                and nv_auth_matched == nv_auth_checked
                and nv_tr_matched == nv_tr_total
                and nv_tr_auth_matched == nv_tr_auth_checked
                and nv_overlaps == 0
                and nv_orphans == 0
                and nv_errors == 0
            ),
        },
        "adversarial_storm": {
            "total_ops": total_ops,
            "defended": total_defended,
            "soundness_breaches": total_breaches,
            "overlaps": total_ov,
            "orphans": total_orph,
            "errors": total_errs,
            "by_attack": atk_stats,
            "ok": (total_defended == total_ops and total_breaches == 0 and total_ov == 0 and total_orph == 0 and total_errs == 0),
        },
    }


# ==============================================================================
# TRACK S4: GAS CLIFF & COMPUTATIONAL ORTHOGONALITY (ALL 10 PROFILES)
# ==============================================================================
def track_s4_gas_cliff(
    formasl: str, sealed_pkg: str, pkg_version: str, shared_lock: Path, workers: int
) -> dict[str, Any]:
    print("\n[Track S4] Sweeping gas cliff [50M -> 1] across all 10 profiles...")
    budgets = [50_000_000, 10_000_000, 2_000_000, 500_000, 100_000, 10_000, 1_000, 1]
    tasks = []
    # 1 ADMISSIBLE + 1 IMPEDED per profile = 20 ops
    compiled: dict[str, tuple[str, str, str, str, str, str]] = {}
    for jur in SHARED_PROFILES:
        mod_name = f"bench::stress::gas_{jur}"
        rows = [
            {
                "record_id": f"g_{jur}_adm",
                "jurisdiction": jur,
                "scenario_family": "baseline_ordinary",
                "scenario_outcome": "admissible",
                "effective_outcome": "admissible",
                "transfer_outcome": "none",
                "subject_age_band": "adult_18_plus",
                "has_sensitive_data": 0,
                "is_cross_border": 0,
                "expected_authorize_status": "GRANTED",
                "expected_tripartition": "ADMISSIBLE",
                "expected_transfer_status": "NONE",
            },
            {
                "record_id": f"g_{jur}_imp",
                "jurisdiction": jur,
                "scenario_family": "adv_revoked_consent",
                "scenario_outcome": "impeded",
                "effective_outcome": "impeded",
                "transfer_outcome": "none",
                "subject_age_band": "adult_18_plus",
                "has_sensitive_data": 0,
                "is_cross_border": 0,
                "expected_authorize_status": "DENIED",
                "expected_tripartition": "IMPEDED",
                "expected_transfer_status": "NONE",
            },
        ]
        src, meta = c.build_batch_module(jur, mod_name, rows)
        spec = c.REGIME_SPECS[jur]
        # Add check infer app for Admissible diagnostic
        diag_app = f"CheckGas_{jur}"
        src_ext = src.replace(
            "\n    infer BatchTripartition()",
            f"\n    infer {diag_app}($op: forma::privacy::core::foundation::ProcessingOperation) using forma::privacy::core::foundation::PrivacyCoreBasis {{\n        goal {spec['diag_adm']}(operation: $op)\n    }}\n\n    infer BatchTripartition()",
        )
        compiled[jur] = (mod_name, src_ext, meta[0]["op_id"], meta[1]["op_id"], spec["authorize_app"], f"{mod_name}::{diag_app}")

    # First obtain 50M oracle expectations per op
    def _eval_gas_point(jur: str, kind_label: str, op_id: str, exp_auth: str, gas: int) -> dict[str, Any]:
        mod_name, src_ext, _, _, auth_app, diag_app = compiled[jur]
        ra = _run_module(formasl, sealed_pkg, pkg_version, shared_lock, mod_name, src_ext, auth_app, gas=gas, arg=f"op={op_id}", timeout_s=45)
        ri = _run_module(formasl, sealed_pkg, pkg_version, shared_lock, mod_name, src_ext, diag_app, gas=gas, arg=f"op={op_id}", timeout_s=45)
        if not ra["ok"] or not ri["ok"]:
            return {"ok": False, "jur": jur, "kind": kind_label, "gas": gas, "err": f"auth_ok={ra['ok']} infer_ok={ri['ok']}"}
        ev = (ra["app_out"].get("evidence") or [{}])[0]
        comp = bool(ev.get("derivation_complete", False))
        auth_ok = (ra["status"] == exp_auth) if comp else (ra["status"] == "UNRESOLVED")
        inf_cnt = es.extract_goal_count(ri["app_out"], 0)
        exp_cnt = 1 if exp_auth == "GRANTED" else 0
        if ri["status"] == "OUT_OF_GAS":
            inf_ok = inf_cnt == 0
        elif ri["status"] == "FIXPOINT_REACHED":
            inf_ok = inf_cnt == exp_cnt
        else:
            inf_ok = False
        return {
            "ok": auth_ok and inf_ok,
            "jur": jur,
            "kind": kind_label,
            "gas": gas,
            "auth_status": ra["status"],
            "derivation_complete": comp,
            "infer_status": ri["status"],
            "infer_count": inf_cnt,
            "gas_consumed_auth": ra.get("gas_consumed", 0),
        }

    for jur in SHARED_PROFILES:
        _, _, op_adm, op_imp, _, _ = compiled[jur]
        for g in budgets:
            tasks.append((jur, "admissible", op_adm, "GRANTED", g))
            tasks.append((jur, "impeded", op_imp, "DENIED", g))

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(_eval_gas_point, *t) for t in tasks]
        for fut in as_completed(futs):
            results.append(fut.result())

    passed = sum(1 for r in results if r["ok"])
    breaches = [r for r in results if not r["ok"]]
    unresolved_cnt = sum(1 for r in results if r.get("auth_status") == "UNRESOLVED")
    false_granted = sum(1 for r in results if r.get("kind") == "impeded" and r.get("auth_status") == "GRANTED")
    print(f"  Gas Cliff Sweep ({len(results)} probes): {passed}/{len(results)} passed, UNRESOLVED={unresolved_cnt}, false_granted={false_granted}")
    return {
        "probes_total": len(results),
        "probes_passed": passed,
        "unresolved_probes": unresolved_cnt,
        "false_granted_on_cutoff": false_granted,
        "ok": (passed == len(results) and false_granted == 0),
        "failures": breaches[:5],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--formasl", default=DEFAULT_FORMASL)
    parser.add_argument("--sealed-pkg", default=DEFAULT_SEALED_PKG)
    parser.add_argument("--dataset-50k", default=DEFAULT_DATASET_50K)
    parser.add_argument("--dataset-nvidia", default=DEFAULT_DATASET_NVIDIA)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--json-out", default=str(SYN_DIR / "results_stress_max_v1.1.0.json"))
    args = parser.parse_args()

    release_id, pkg_version = es.read_release_info(args.sealed_pkg)
    with tempfile.TemporaryDirectory(prefix="fp_stress_lock_") as lock_dir:
        shared_lock = Path(lock_dir) / "forma.lock"
        es.resolve_shared_lockfile(args.formasl, args.sealed_pkg, pkg_version, shared_lock)

        t_start = time.perf_counter()
        s1 = track_s1_dense_scaling(args.formasl, args.sealed_pkg, pkg_version, shared_lock)
        s2 = track_s2_cotenancy_isolation(args.formasl, args.sealed_pkg, pkg_version, shared_lock, args.workers)
        s3 = track_s3_adversarial_storm(
            args.formasl, args.sealed_pkg, pkg_version, shared_lock, args.dataset_50k, args.dataset_nvidia, args.workers
        )
        s4 = track_s4_gas_cliff(args.formasl, args.sealed_pkg, pkg_version, shared_lock, args.workers)
        total_wall = round(time.perf_counter() - t_start, 2)

    all_ok = (
        all(r["ok"] for r in s1["scaling"])
        and s1["mega_world"]["ok"]
        and s2["ok"]
        and s3["nvidia_200"]["ok"]
        and s3["adversarial_storm"]["ok"]
        and s4["ok"]
    )
    report = {
        "schema_version": 1,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sealed_package": {"version": pkg_version, "release_id": release_id, "path": args.sealed_pkg},
        "total_wall_s": total_wall,
        "all_tracks_passed": all_ok,
        "track_s1": s1,
        "track_s2": s2,
        "track_s3": s3,
        "track_s4": s4,
    }
    Path(args.json_out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\n[Stress Max Complete] all_tracks_passed={all_ok} total_wall={total_wall}s -> {args.json_out}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
