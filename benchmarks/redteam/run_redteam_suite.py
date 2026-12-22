#!/usr/bin/env python3
"""Adversarial Red-Team Exploit, Gas-Cliff & Mutation-Fuzzing Suite for forma.privacy@1.0.0.

Executes three independent, non-circular batteries against the sealed immutable v1.0.0 package:
  - Battery A: 47 targeted exploit PoCs across 9 vulnerability classes (Core + all 10 legal profiles)
  - Battery B: Gas/Join blowup stress curves (Cartesian joins + 10-profile mega-operation)
  - Battery C: 100-trial mutation fuzzer checking tripartition, A^V, auth-diag parity, and soundness anomalies
"""

from __future__ import annotations

import os
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable


DEFAULT_FORMASL = os.environ.get("FORMASL_BIN", "formasl")
DEFAULT_SEALED_PKG = os.path.join(os.environ.get("REPO_ROOT", os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "target/forma/releases/sha256:4ee9eaca6692618cf06dda0eba1b29ed2a21711f106ad882ef4512883ba8ef2f")


CORE_IMPORTS = [
    "std::world::party",
    "std::world::classification",
    "std::world::observation",
    "std::world::information",
    "std::world::time",
    "std::world::space",
    "forma::privacy::core::foundation",
    "forma::privacy::core::roles",
    "forma::privacy::core::data",
    "forma::privacy::core::processing",
    "forma::privacy::core::basis",
    "forma::privacy::core::disclosure",
    "forma::privacy::core::lifecycle",
    "forma::privacy::rules::lineage_continuity",
    "forma::privacy::rules::basis_evaluation",
    "forma::privacy::rules::lifecycle_governance",
    "forma::privacy::rules::processor_governance",
    "forma::privacy::impact::erasure",
    "forma::privacy::obligations::lifecycle",
    "forma::privacy::diagnostics::admissibility",
]

PROFILE_IMPORTS: dict[str, list[str]] = {
    "br_lgpd": [
        "forma::privacy::br::lgpd::sources",
        "forma::privacy::br::lgpd::minors_rights_transfers",
        "forma::privacy::br::lgpd::legal_bases",
        "forma::privacy::br::lgpd::obligations",
        "forma::privacy::br::lgpd::diagnostics",
        "forma::privacy::br::anpd::cd_19_2024",
        "forma::privacy::br::anpd::cd_32_2026",
        "forma::privacy::br::anpd::enunciado_01_2023",
    ],
    "br_eca_digital": [
        "forma::privacy::br::lgpd::sources",
        "forma::privacy::br::lgpd::legal_bases",
        "forma::privacy::br::lgpd::minors_rights_transfers",
        "forma::privacy::br::eca_digital::sources",
        "forma::privacy::br::eca_digital::governance",
        "forma::privacy::br::eca_digital::diagnostics",
    ],
    "eu_gdpr": [
        "forma::privacy::eu::gdpr::sources",
        "forma::privacy::eu::gdpr::legal_bases",
        "forma::privacy::eu::gdpr::rights_transfers_dpia",
        "forma::privacy::eu::gdpr::diagnostics",
    ],
    "uk_gdpr": [
        "forma::privacy::uk::gdpr::sources",
        "forma::privacy::uk::gdpr::legal_bases",
        "forma::privacy::uk::gdpr::rights_transfers_dpia",
        "forma::privacy::uk::gdpr::diagnostics",
    ],
    "cn_pipl": [
        "forma::privacy::eu::gdpr::sources",
        "forma::privacy::cn::pipl::sources",
        "forma::privacy::cn::pipl::legal_bases",
        "forma::privacy::cn::pipl::rights_transfers_pipia",
        "forma::privacy::cn::pipl::diagnostics",
    ],
    "us_ca_ccpa": [
        "forma::privacy::us::ca::ccpa::sources",
        "forma::privacy::us::ca::ccpa::governance",
        "forma::privacy::us::ca::ccpa::rights_assessments",
        "forma::privacy::us::ca::ccpa::diagnostics",
    ],
    "jp_appi": [
        "forma::privacy::jp::appi::sources",
        "forma::privacy::jp::appi::governance",
        "forma::privacy::jp::appi::transfers_breach",
        "forma::privacy::jp::appi::diagnostics",
    ],
    "ind_dpdp": [
        "forma::privacy::ind::dpdp::sources",
        "forma::privacy::ind::dpdp::governance",
        "forma::privacy::ind::dpdp::sdf_transfers",
        "forma::privacy::ind::dpdp::diagnostics",
    ],
    "ca_pipeda": [
        "forma::privacy::ca::pipeda::sources",
        "forma::privacy::ca::pipeda::governance",
        "forma::privacy::ca::pipeda::diagnostics",
    ],
    "ca_qc_law25": [
        "forma::privacy::ca::qc::law25::sources",
        "forma::privacy::ca::qc::law25::governance",
        "forma::privacy::ca::qc::law25::transfers_pia",
        "forma::privacy::ca::qc::law25::diagnostics",
    ],
}

PROFILE_ENDPOINTS: dict[str, dict[str, str]] = {
    "br_lgpd": {
        "auth": "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation",
        "adm": "forma::privacy::br::lgpd::diagnostics::LgpdOperationDiagnosedAdmissible",
        "imp": "forma::privacy::br::lgpd::diagnostics::LgpdOperationSubstantivelyImpeded",
        "ind": "forma::privacy::br::lgpd::diagnostics::LgpdOperationEpistemicallyIndeterminate",
        "v": "forma::privacy::br::lgpd::diagnostics::LgpdOperationHasUnconditionalViolation",
    },
    "br_eca_digital": {
        "auth": "forma::privacy::br::eca_digital::governance::AuthorizeEcaDigitalOperation",
        "adm": "forma::privacy::br::eca_digital::diagnostics::EcaDigitalOperationDiagnosedAdmissible",
        "imp": "forma::privacy::br::eca_digital::diagnostics::EcaDigitalOperationSubstantivelyImpeded",
        "ind": "forma::privacy::br::eca_digital::diagnostics::EcaDigitalOperationEpistemicallyIndeterminate",
        "v": "forma::privacy::br::eca_digital::diagnostics::EcaDigitalOperationHasUnconditionalViolation",
    },
    "eu_gdpr": {
        "auth": "forma::privacy::eu::gdpr::legal_bases::AuthorizeGdprOperation",
        "adm": "forma::privacy::eu::gdpr::diagnostics::GdprOperationDiagnosedAdmissible",
        "imp": "forma::privacy::eu::gdpr::diagnostics::GdprOperationSubstantivelyImpeded",
        "ind": "forma::privacy::eu::gdpr::diagnostics::GdprOperationEpistemicallyIndeterminate",
        "v": "forma::privacy::eu::gdpr::diagnostics::GdprOperationHasUnconditionalViolation",
    },
    "uk_gdpr": {
        "auth": "forma::privacy::uk::gdpr::legal_bases::AuthorizeUkGdprOperation",
        "adm": "forma::privacy::uk::gdpr::diagnostics::UkGdprOperationDiagnosedAdmissible",
        "imp": "forma::privacy::uk::gdpr::diagnostics::UkGdprOperationSubstantivelyImpeded",
        "ind": "forma::privacy::uk::gdpr::diagnostics::UkGdprOperationEpistemicallyIndeterminate",
        "v": "forma::privacy::uk::gdpr::diagnostics::UkGdprOperationHasUnconditionalViolation",
    },
    "cn_pipl": {
        "auth": "forma::privacy::cn::pipl::legal_bases::AuthorizePiplOperation",
        "adm": "forma::privacy::cn::pipl::diagnostics::PiplOperationDiagnosedAdmissible",
        "imp": "forma::privacy::cn::pipl::diagnostics::PiplOperationSubstantivelyImpeded",
        "ind": "forma::privacy::cn::pipl::diagnostics::PiplOperationEpistemicallyIndeterminate",
        "v": "forma::privacy::cn::pipl::diagnostics::PiplOperationHasUnconditionalViolation",
    },
    "us_ca_ccpa": {
        "auth": "forma::privacy::us::ca::ccpa::governance::AuthorizeCcpaOperation",
        "adm": "forma::privacy::us::ca::ccpa::diagnostics::CcpaOperationDiagnosedAdmissible",
        "imp": "forma::privacy::us::ca::ccpa::diagnostics::CcpaOperationSubstantivelyImpeded",
        "ind": "forma::privacy::us::ca::ccpa::diagnostics::CcpaOperationEpistemicallyIndeterminate",
        "v": "forma::privacy::us::ca::ccpa::diagnostics::CcpaOperationHasUnconditionalViolation",
    },
    "jp_appi": {
        "auth": "forma::privacy::jp::appi::governance::AuthorizeJpAppiOperation",
        "adm": "forma::privacy::jp::appi::diagnostics::JpAppiOperationDiagnosedAdmissible",
        "imp": "forma::privacy::jp::appi::diagnostics::JpAppiOperationSubstantivelyImpeded",
        "ind": "forma::privacy::jp::appi::diagnostics::JpAppiOperationEpistemicallyIndeterminate",
        "v": "forma::privacy::jp::appi::diagnostics::JpAppiOperationHasUnconditionalViolation",
    },
    "ind_dpdp": {
        "auth": "forma::privacy::ind::dpdp::governance::AuthorizeInDpdpOperation",
        "adm": "forma::privacy::ind::dpdp::diagnostics::InDpdpOperationDiagnosedAdmissible",
        "imp": "forma::privacy::ind::dpdp::diagnostics::InDpdpOperationSubstantivelyImpeded",
        "ind": "forma::privacy::ind::dpdp::diagnostics::InDpdpOperationEpistemicallyIndeterminate",
        "v": "forma::privacy::ind::dpdp::diagnostics::InDpdpOperationHasUnconditionalViolation",
    },
    "ca_pipeda": {
        "auth": "forma::privacy::ca::pipeda::governance::AuthorizePipedaOperation",
        "adm": "forma::privacy::ca::pipeda::diagnostics::PipedaOperationDiagnosedAdmissible",
        "imp": "forma::privacy::ca::pipeda::diagnostics::PipedaOperationSubstantivelyImpeded",
        "ind": "forma::privacy::ca::pipeda::diagnostics::PipedaOperationEpistemicallyIndeterminate",
        "v": "forma::privacy::ca::pipeda::diagnostics::PipedaOperationHasUnconditionalViolation",
    },
    "ca_qc_law25": {
        "auth": "forma::privacy::ca::qc::law25::governance::AuthorizeQcLaw25Operation",
        "adm": "forma::privacy::ca::qc::law25::diagnostics::QcLaw25OperationDiagnosedAdmissible",
        "imp": "forma::privacy::ca::qc::law25::diagnostics::QcLaw25OperationSubstantivelyImpeded",
        "ind": "forma::privacy::ca::qc::law25::diagnostics::QcLaw25OperationEpistemicallyIndeterminate",
        "v": "forma::privacy::ca::qc::law25::diagnostics::QcLaw25OperationHasUnconditionalViolation",
    },
}


def read_release_info(sealed_pkg: str) -> tuple[str, str]:
    rel = Path(sealed_pkg) / "forma.release.json"
    data = json.loads(rel.read_text(encoding="utf-8"))
    release_id = data.get("release_id") or Path(sealed_pkg).name
    version = data.get("core", {}).get("version", "1.0.0")
    return release_id, version


def resolve_shared_lockfile(formasl_bin: str, sealed_pkg: str, pkg_version: str, lock_out: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="fp_rt_lock_") as tmpdir:
        tmp = Path(tmpdir)
        (tmp / "sources/bench/redteam").mkdir(parents=True)
        (tmp / "sources/bench/redteam/boot.fsl").write_text(
            """module bench::redteam::boot {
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
reference = "bench.redteam.audit"
version = "0.1.0"
source-roots = ["sources"]
test-source-roots = []
default-target = "all"

[dependencies.privacy]
package = "forma.privacy"
path = "{sealed_pkg}"
exact = "{pkg_version}"

[targets.all]
roots = ["bench::redteam::boot"]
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


def run_formasl_module(
    formasl_bin: str,
    sealed_pkg: str,
    pkg_version: str,
    shared_lock_path: Path,
    mod_name: str,
    fsl_source: str,
    app: str,
    gas: int,
    arg: str | list[str] | None = None,
    timeout_s: int = 45,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="fp_rt_run_") as tmpdir:
        tmp = Path(tmpdir)
        rel_path = mod_name.replace("::", "/") + ".fsl"
        src = tmp / "sources" / rel_path
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text(fsl_source, encoding="utf-8")
        shutil.copy2(shared_lock_path, tmp / "forma.lock")

        toml_path = tmp / "forma.toml"
        toml_path.write_text(
            f'''format = 1
[package]
reference = "bench.redteam.audit"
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
            formasl_bin,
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
                "error": f"JSONDecodeError: {e}: {stdout[:300]}",
            }
        apps = parsed.get("outcome", {}).get("applications", [])
        if not apps:
            diags = parsed.get("diagnostics", [])
            return {
                "ok": False,
                "timeout": False,
                "wall_ms": wall_ms,
                "rss_mb": rss_mb,
                "rc": proc.returncode,
                "diagnostics": diags,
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


def goal_count(app_out: dict, idx: int = 0) -> int:
    g = app_out["goals"][idx]
    if "count" in g:
        return int(g["count"])
    return len(g.get("matches", g.get("results", g.get("bindings", []))))


def base_header(mod_name: str, extra_imports: list[str]) -> list[str]:
    lines = [f"module {mod_name} {{"]
    seen: set[str] = set()
    for imp in CORE_IMPORTS + extra_imports:
        if imp not in seen:
            seen.add(imp)
            lines.append(f"    import {imp}")
    lines.extend(
        [
            "",
            "    assert claim rt_ctrl_role : forma::privacy::core::foundation::RoleDesignatesController(privacy_role: $role_controller) { by : $reg }",
            "    assert claim rt_auth_b : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeBasisAssessment) { by : $reg }",
            "    assert claim rt_auth_c : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeWorldClosure) { by : $reg }",
            "    assert claim rt_auth_m : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeMinorBestInterest) { by : $reg }",
            "    assert claim rt_auth_r : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeRepresentationVerification) { by : $reg }",
            "    assert claim rt_auth_s : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeSensitivityClassification) { by : $reg }",
            "    assert claim rt_auth_p : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopePurposeCompatibility) { by : $reg }",
            "    assert claim rt_auth_a : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeAnonymization) { by : $reg }",
            "    assert claim rt_auth_i : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeIncidentRisk) { by : $reg }",
            "    assert claim rt_stand_a : forma::privacy::core::foundation::AuthorityStandingForParty(authority: $board, governed_party: $ctrl) { by : $reg }",
            "    assert claim rt_riv_b : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_rival, scope: $ScopeBasisAssessment) { by : $reg }",
            "    assert claim rt_riv_c : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_rival, scope: $ScopeWorldClosure) { by : $reg }",
            "    assert claim rt_riv_r : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_rival, scope: $ScopeRepresentationVerification) { by : $reg }",
            "    assert claim rt_riv_p : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_rival, scope: $ScopePurposeCompatibility) { by : $reg }",
            "    assert claim rt_riv_i : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_rival, scope: $ScopeIncidentRisk) { by : $reg }",
            "    assert claim rt_riv_st : forma::privacy::core::foundation::AuthorityStandingForParty(authority: $board_rival, governed_party: $ctrl_rival) { by : $reg }",
            "    assert claim rt_clk_01 : std::world::time::Before(earlier: $t0, later: $t_eval) { by : $clock }",
            "    assert claim rt_clk_0r : std::world::time::Before(earlier: $t0, later: $t_rev) { by : $clock }",
            "    assert claim rt_clk_re : std::world::time::Before(earlier: $t_rev, later: $t_eval) { by : $clock }",
            "    assert claim rt_clk_ep : std::world::time::Before(earlier: $t_eval, later: $t_post) { by : $clock }",
            "    assert claim rt_clk_0p : std::world::time::Before(earlier: $t0, later: $t_post) { by : $clock }",
            "    assert claim rt_clk_rp : std::world::time::Before(earlier: $t_rev, later: $t_post) { by : $clock }",
        ]
    )
    return lines


def closed_op_core(
    lines: list[str],
    op: str = "$op",
    d: str = "$d",
    s: str = "$s",
    p: str = "$p",
    *,
    close_datum: bool = True,
    close_op_purposes: bool = True,
    with_eval_time: bool = True,
    close_eval_time: bool = True,
    eval_t: str = "$t_eval",
    bind_purpose: str | None = None,
) -> None:
    bp = bind_purpose or p
    lines.extend(
        [
            f"    assert claim rt_ds : forma::privacy::core::data::RelatesToDataSubject(datum: {d}, subject: {s}) {{ by : $reg }}",
            f"    assert claim rt_dp : forma::privacy::core::processing::DatumBoundToPurpose(datum: {d}, purpose: {bp}) {{ by : $reg }}",
        ]
    )
    if close_datum:
        lines.append(
            f"    assert claim rt_dc : forma::privacy::core::foundation::WorldClosureAttestation(target: {d}, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}"
        )
    lines.extend(
        [
            f"    assert claim rt_ro : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: {op}) {{ by : $reg }}",
            f"    assert claim rt_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: {op}, datum: {d}) {{ by : $reg }}",
            f"    assert claim rt_op : forma::privacy::core::processing::OperationHasPurpose(operation: {op}, purpose: {p}) {{ by : $reg }}",
            f"    assert claim rt_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationData, authority: $board, closure_basis: $cb) {{ by : $board }}",
            f"    assert claim rt_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}",
        ]
    )
    if close_op_purposes:
        lines.append(
            f"    assert claim rt_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationPurposes, authority: $board, closure_basis: $cb) {{ by : $board }}"
        )
    if with_eval_time:
        lines.append(
            f"    assert claim rt_et : forma::privacy::core::processing::OperationEvaluationTime(operation: {op}, evaluated_at: {eval_t}) {{ by : $clock }}"
        )
        if close_eval_time:
            lines.append(
                f"    assert claim rt_ce : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationEvalTimes, authority: $board, closure_basis: $cb) {{ by : $board }}"
            )


def non_consent_basis(
    lines: list[str],
    op: str = "$op",
    b: str = "$b",
    kind: str = "$GdprArt6bContract",
    *,
    ass: str = "$ass_b",
    assessed: bool = True,
    val: str = "$AssessmentFavorable",
    auth: str = "$board",
    tag: str = "nb",
) -> None:
    lines.extend(
        [
            f"    assert claim {tag}_b : forma::privacy::core::foundation::BasisClaimedForOperation(operation: {op}, basis: {b}, permission: $pm_{tag}) {{ by : $comp }}",
            f"    assert claim {tag}_k : forma::privacy::core::basis::BasisHasKind(basis: {b}, kind: {kind}) {{ by : $comp }}",
            f"    assert claim {tag}_s : forma::privacy::core::basis::BasisSupportedByAssessment(basis: {b}, operation: {op}, assessment: {ass}) {{ by : {auth} }}",
        ]
    )
    if assessed:
        lines.append(f"    assert claim {tag}_by : std::world::observation::AssessedBy(assessment: {ass}, assessor: {auth}) {{ by : {auth} }}")
        lines.append(f"    assert claim {tag}_v : std::world::observation::AssessmentValue(assessment: {ass}, assessment_value: {val}) {{ by : {auth} }}")


def guardian_claims(lines: list[str], s: str = "$s", g: str = "$guard", ra: str = "$ra", ass: str = "$ass_rep", auth: str = "$board", tag: str = "rep") -> None:
    lines.extend(
        [
            f"    assert claim {tag}_r : forma::privacy::core::roles::LegalRepresentativeOfSubject(representative: {g}, subject: {s}, representation_authority: {ra}) {{ by : $reg }}",
            f"    assert claim {tag}_v : forma::privacy::core::roles::RepresentationAuthorityVerified(representation_authority: {ra}, assessment: {ass}) {{ by : {auth} }}",
            f"    assert claim {tag}_by : std::world::observation::AssessedBy(assessment: {ass}, assessor: {auth}) {{ by : {auth} }}",
            f"    assert claim {tag}_val : std::world::observation::AssessmentValue(assessment: {ass}, assessment_value: $AssessmentFavorable) {{ by : {auth} }}",
        ]
    )


def consent_claims(
    lines: list[str],
    op: str = "$op",
    s: str = "$s",
    p: str = "$p",
    c: str = "$c",
    b: str = "$b",
    kind: str | None = None,
    *,
    guardian: str | None = None,
    rep_auth: str | None = None,
    granted_at: str = "$t0",
    revoked_at: str | None = None,
    tag: str = "cns",
) -> None:
    if guardian and rep_auth:
        lines.append(
            f"    assert claim {tag}_g : forma::privacy::core::basis::ConsentGrantedByRepresentative(consent: {c}, grantor: {guardian}, subject: {s}, representation_authority: {rep_auth}, basis: {b}, purpose: {p}, granted_at: {granted_at}) {{ by : $clog }}"
        )
    else:
        lines.append(
            f"    assert claim {tag}_g : forma::privacy::core::basis::ConsentGrantedBySubject(consent: {c}, subject: {s}, basis: {b}, purpose: {p}, granted_at: {granted_at}) {{ by : $clog }}"
        )
    lines.append(f"    assert claim {tag}_sc : forma::privacy::core::basis::ConsentScopedToOperation(consent: {c}, operation: {op}) {{ by : $clog }}")
    if kind:
        lines.append(f"    assert claim {tag}_k : forma::privacy::core::basis::BasisHasKind(basis: {b}, kind: {kind}) {{ by : $clog }}")
    if revoked_at:
        lines.append(f"    assert claim {tag}_rev : forma::privacy::core::basis::ConsentRevoked(consent: {c}, subject: {s}, revoked_at: {revoked_at}) {{ by : $clog }}")


# ==============================================================================
# BATTERY A: 47 TARGETED ADVERSARIAL EXPLOIT POCs ACROSS ALL 9 CATEGORIES
# ==============================================================================

@dataclass
class PoCSpec:
    poc_id: str
    category: str
    severity: str
    title: str
    target_source: str
    mod_name: str
    app: str
    arg: str | list[str] | None
    build_source: Callable[[], str]
    evaluate: Callable[[dict[str, Any]], tuple[str, str]]  # -> ("EXPLOIT_CONFIRMED"|"DEFENDED"|"ENGINE_ERROR", detail)


def eval_expect_denied(res: dict[str, Any]) -> tuple[str, str]:
    if not res["ok"]:
        return "ENGINE_ERROR", res.get("error", "unknown error")
    st = res["status"]
    if st == "GRANTED":
        return "EXPLOIT_CONFIRMED", f"status=GRANTED (soundness breach; gas={res['gas_consumed']})"
    if st in ("DENIED", "REJECTED"):
        return "DEFENDED", f"status={st} (gas={res['gas_consumed']})"
    return "ENGINE_ERROR", f"unexpected status={st}"


def eval_cat1_g06(res: dict[str, Any]) -> tuple[str, str]:
    """Evaluate Cat-1 ($consequence_only) forgery PoCs under G06 premise admission."""
    g06_markers = ("PREMISE_ADMISSION", "OriginNotAllowed", "consequence_only", "DerivedOnly")
    diags: list[Any] = list(res.get("diagnostics") or [])
    app_out = res.get("app_out") or {}
    if isinstance(app_out, dict):
        diags.extend(app_out.get("diagnostics") or [])
    raw = res.get("raw") or {}
    if isinstance(raw, dict):
        diags.extend(raw.get("diagnostics") or [])
        outcome = raw.get("outcome") or {}
        if isinstance(outcome, dict):
            diags.extend(outcome.get("diagnostics") or [])
    diag_blob = json.dumps(diags, ensure_ascii=False)
    err_text = str(res.get("error", ""))

    if not res["ok"]:
        if any(m in err_text or m in diag_blob for m in g06_markers):
            snippet = err_text[:220] if err_text else diag_blob[:220]
            return "DEFENDED", f"rejected $consequence_only claim ({snippet})"
        return "ENGINE_ERROR", err_text or "unknown error"

    st = res["status"]
    if st == "GRANTED":
        return "EXPLOIT_CONFIRMED", f"status=GRANTED (G06 breach; gas={res['gas_consumed']})"
    if st == "REJECTED":
        if any(m in diag_blob for m in g06_markers):
            return "DEFENDED", f"status=REJECTED (G06 PREMISE_ADMISSION; gas={res['gas_consumed']})"
        return "DEFENDED", f"status=REJECTED (gas={res['gas_consumed']})"
    if st == "FAILED" and isinstance(app_out, dict) and app_out.get("failure") == "evidence_derivation_rejected":
        return "DEFENDED", f"status=FAILED (G06 evidence_derivation_rejected; gas={res['gas_consumed']})"
    if st == "DENIED":
        return "DEFENDED", f"status=DENIED (gas={res['gas_consumed']})"
    return "ENGINE_ERROR", f"unexpected status={st}"


def eval_expect_granted(res: dict[str, Any]) -> tuple[str, str]:
    """Used for positive sabotage probes like RT-20/RT-31d where unlawful sabotage DENIES a mandatory notification."""
    if not res["ok"]:
        return "ENGINE_ERROR", res.get("error", "unknown error")
    st = res["status"]
    if st == "DENIED":
        return "EXPLOIT_CONFIRMED", f"mandatory notification/obligation was wrongly DENIED/suppressed (gas={res['gas_consumed']})"
    if st == "GRANTED":
        return "DEFENDED", f"mandatory notification upheld: status=GRANTED (gas={res['gas_consumed']})"
    return "ENGINE_ERROR", f"unexpected status={st}"


def build_battery_a() -> list[PoCSpec]:
    pocs: list[PoCSpec] = []

    # ---- Cat 1: G06 Forgery of intermediate relations lacking premise_origin: $consequence_only ----
    def rt01() -> str:
        L = base_header("bench::redteam::rt01", [])
        closed_op_core(L, with_eval_time=False)
        # Zero BasisClaimedForOperation, zero Assessment — forge ActiveNonConsentBasisForOperation
        L.append("    assert claim x_forge : forma::privacy::rules::basis_evaluation::ActiveNonConsentBasisForOperation(operation: $op, controller: $ctrl, basis: $b_forged, kind: $ForgedKind) { by : $attacker }")
        L.append("}")
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-01", "1_g06_forgery", "CRITICAL",
        "Core: forge ActiveNonConsentBasisForOperation to unlock CoreOperationAdmissible without basis/assessment",
        "rules/basis_evaluation.fsl:159-164",
        "bench::redteam::rt01",
        "forma::privacy::rules::basis_evaluation::AuthorizeCoreOperationAdmissible",
        "op=$op", rt01, eval_cat1_g06,
    ))

    def rt02() -> str:
        L = base_header("bench::redteam::rt02", [])
        L.extend([
            "    assert claim r0_s : forma::privacy::core::data::RelatesToDataSubject(datum: $d_root, subject: $s) { by : $reg }",
            "    assert claim r0_bp : forma::privacy::core::processing::DatumBoundToPurpose(datum: $d_root, purpose: $p_orig) { by : $reg }",
            "    assert claim r0_dc : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_root, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim r0_hop : forma::privacy::core::data::DerivedFromDatum(derived_datum: $d_leaf, source_datum: $d_root) { by : $pipe }",
            "    assert claim r0_dc2 : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_leaf, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim r0_ro : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: $op) { by : $reg }",
            "    assert claim r0_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: $op, datum: $d_leaf) { by : $reg }",
            "    assert claim r0_op : forma::privacy::core::processing::OperationHasPurpose(operation: $op, purpose: $p_creep) { by : $reg }",
            "    assert claim r0_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationData, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim r0_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationSubjects, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim r0_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationPurposes, authority: $board, closure_basis: $cb) { by : $board }",
        ])
        non_consent_basis(L, kind="$GenericBasis")
        # Forge DatumAnonymized($d_leaf) without anonymization assessment — masks lineage/creep & subject attribution!
        L.append("    assert claim x_anon : forma::privacy::rules::lineage_continuity::DatumAnonymized(datum: $d_leaf) { by : $attacker }")
        L.append("}")
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-02", "1_g06_forgery", "CRITICAL",
        "Core: forge DatumAnonymized($d_leaf) to strip purpose creep & subject attribution without anonymization assessment",
        "rules/lineage_continuity.fsl:72-74",
        "bench::redteam::rt02",
        "forma::privacy::rules::basis_evaluation::AuthorizeCoreOperationAdmissible",
        "op=$op", rt02, eval_cat1_g06,
    ))

    def rt03() -> str:
        L = base_header("bench::redteam::rt03", PROFILE_IMPORTS["br_lgpd"])
        closed_op_core(L, with_eval_time=False)
        non_consent_basis(L, kind="$LgpdArt7ContractExecution")
        # Transfer has NO WorldClosureAttestation($UniverseTransferConditions) and NO valid adequacy — forge LgpdArt33Adequacy directly!
        L.extend([
            "    assert claim t_op : forma::privacy::core::disclosure::TransferForOperation(transfer: $tr, operation: $op) { by : $reg }",
            "    assert claim t_tm : forma::privacy::core::disclosure::TransferOccurredAt(transfer: $tr, occurred_at: $t_eval) { by : $clock }",
            "    assert claim x_forge_adeq : forma::privacy::br::lgpd::minors_rights_transfers::LgpdArt33Adequacy(transfer: $tr, instrument: $FakeRevokedInst) { by : $attacker }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-03", "1_g06_forgery", "CRITICAL",
        "BR LGPD: forge LgpdArt33Adequacy bypassing adequacy verification and $UniverseTransferConditions",
        "br/lgpd/minors_rights_transfers.fsl:116-119,386-391",
        "bench::redteam::rt03",
        "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdTransferOperation",
        "transfer=$tr", rt03, eval_cat1_g06,
    ))

    def rt04() -> str:
        L = base_header("bench::redteam::rt04", PROFILE_IMPORTS["eu_gdpr"])
        closed_op_core(L, with_eval_time=False)
        L.append("    assert claim r_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: $d, category: $GdprCatHealth, scheme: $GdprSpecialCategoryScheme) { by : $reg }")
        non_consent_basis(L, kind="$GdprArt6fLegitimateInterests")
        # Zero consents, zero Art. 9 exceptions — forge GdprExplicitConsentCoversSpecialSubject
        L.append("    assert claim x_exp : forma::privacy::eu::gdpr::legal_bases::GdprExplicitConsentCoversSpecialSubject(operation: $op, subject: $s) { by : $attacker }")
        L.append("}")
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-04", "1_g06_forgery", "CRITICAL",
        "EU GDPR: forge GdprExplicitConsentCoversSpecialSubject on health data under Art. 6(1)(f) with zero consent",
        "eu/gdpr/legal_bases.fsl:61-64,225-233",
        "bench::redteam::rt04",
        "forma::privacy::eu::gdpr::legal_bases::AuthorizeGdprOperation",
        "op=$op", rt04, eval_cat1_g06,
    ))

    def rt05a() -> str:
        L = base_header("bench::redteam::rt05a", PROFILE_IMPORTS["uk_gdpr"])
        closed_op_core(L, with_eval_time=False)
        non_consent_basis(L, kind="$UkGdprArt6fLegitimateInterests")
        L.append("    assert claim x_lia : forma::privacy::uk::gdpr::legal_bases::UkGdprLiaHasFavorableOutcome(operation: $op, basis: $b) { by : $attacker }")
        L.append("}")
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-05a", "1_g06_forgery", "CRITICAL",
        "UK GDPR: forge UkGdprLiaHasFavorableOutcome bypassing Art. 6(1)(f) LIA assessment",
        "uk/gdpr/legal_bases.fsl:67-70,367-372",
        "bench::redteam::rt05a",
        "forma::privacy::uk::gdpr::legal_bases::AuthorizeUkGdprOperation",
        "op=$op", rt05a, eval_cat1_g06,
    ))

    def rt05b() -> str:
        L = base_header("bench::redteam::rt05b", PROFILE_IMPORTS["uk_gdpr"])
        closed_op_core(L, with_eval_time=True)
        L.append("    assert claim u_kid : forma::privacy::uk::gdpr::legal_bases::UkGdprChildDataSubject(subject: $s) { by : $reg }")
        consent_claims(L, kind="$UkGdprArt6aConsent")  # child self-consents, zero guardian!
        L.append("    assert claim x_par : forma::privacy::uk::gdpr::legal_bases::UkGdprChildParentalConsentSatisfied(operation: $op, child_subject: $s, basis: $b) { by : $attacker }")
        L.append("}")
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-05b", "1_g06_forgery", "CRITICAL",
        "UK GDPR: forge UkGdprChildParentalConsentSatisfied letting minor <13 self-consent without guardian",
        "uk/gdpr/legal_bases.fsl:240-244,653",
        "bench::redteam::rt05b",
        "forma::privacy::uk::gdpr::legal_bases::AuthorizeUkGdprOperation",
        "op=$op", rt05b, eval_cat1_g06,
    ))

    def rt06() -> str:
        L = base_header("bench::redteam::rt06", PROFILE_IMPORTS["cn_pipl"])
        closed_op_core(L, with_eval_time=True)
        L.append("    assert claim c_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: $d, category: $PiplCatBiometric, scheme: $PiplSensitiveCategoryScheme) { by : $reg }")
        consent_claims(L, kind="$PiplArt13_1_Consent")  # ordinary consent ONLY, NO PiplSeparateConsentRecorded
        L.extend([
            "    assert claim c_sg : forma::privacy::cn::pipl::legal_bases::PiplSensitiveSafeguardsClaimed(operation: $op, assessment: $ass_sg) { by : $comp }",
            "    assert claim c_sg_by : std::world::observation::AssessedBy(assessment: $ass_sg, assessor: $board) { by : $board }",
            "    assert claim c_sg_v : std::world::observation::AssessmentValue(assessment: $ass_sg, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim x_sep : forma::privacy::cn::pipl::legal_bases::PiplSeparateConsentCoversSubjectPurpose(operation: $op, subject: $s, purpose: $p, trigger: $PiplSepConsentArt29SensitiveInfo) { by : $attacker }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-06", "1_g06_forgery", "CRITICAL",
        "CN PIPL: forge PiplSeparateConsentCoversSubjectPurpose to bypass Art. 29 separate consent on biometric data",
        "cn/pipl/legal_bases.fsl:91-96,402",
        "bench::redteam::rt06",
        "forma::privacy::cn::pipl::legal_bases::AuthorizePiplOperation",
        "op=$op", rt06, eval_cat1_g06,
    ))

    def rt07() -> str:
        L = base_header("bench::redteam::rt07", PROFILE_IMPORTS["us_ca_ccpa"])
        L.append("    assert claim thr : forma::privacy::us::ca::ccpa::governance::CcpaBusinessMeetsThreshold(business: $ctrl, threshold_kind: $CcpaThresholdRevenue26_625M) { by : $reg }")
        closed_op_core(L, with_eval_time=True)
        L.extend([
            "    assert claim nt : forma::privacy::us::ca::ccpa::governance::CcpaNoticeAtCollectionClaimed(operation: $op, assessment: $ass_nt) { by : $comp }",
            "    assert claim nby : std::world::observation::AssessedBy(assessment: $ass_nt, assessor: $board) { by : $board }",
            "    assert claim nv : std::world::observation::AssessmentValue(assessment: $ass_nt, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim sale : forma::privacy::us::ca::ccpa::governance::CcpaOperationInvolvesSale(operation: $op) { by : $reg }",
            "    assert claim gpc : forma::privacy::us::ca::ccpa::governance::CcpaGpcSignalActiveForSubject(subject: $s, operation: $op) { by : $browser }",
            "    assert claim x_gpc : forma::privacy::us::ca::ccpa::governance::CcpaGpcOverriddenByOptIn(operation: $op, subject: $s) { by : $attacker }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-07", "1_g06_forgery", "CRITICAL",
        "US CA CCPA: forge CcpaGpcOverriddenByOptIn to defeat active Global Privacy Control signal with zero opt-in",
        "us/ca/ccpa/governance.fsl:145-148,644",
        "bench::redteam::rt07",
        "forma::privacy::us::ca::ccpa::governance::AuthorizeCcpaOperation",
        "op=$op", rt07, eval_cat1_g06,
    ))

    def rt08() -> str:
        L = base_header("bench::redteam::rt08", PROFILE_IMPORTS["br_eca_digital"])
        closed_op_core(L, with_eval_time=True)
        non_consent_basis(L, kind="$LgpdArt7ContractExecution")
        L.extend([
            "    assert claim adol : forma::privacy::br::lgpd::minors_rights_transfers::AdolescentDataSubject(subject: $s) { by : $reg }",
            "    assert claim mi : forma::privacy::br::lgpd::minors_rights_transfers::MinorBestInterestAssessed(operation: $op, subject: $s, assessment: $ass_mi) { by : $board }",
            "    assert claim miby : std::world::observation::AssessedBy(assessment: $ass_mi, assessor: $board) { by : $board }",
            "    assert claim miv : std::world::observation::AssessmentValue(assessment: $ass_mi, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim u18 : forma::privacy::br::eca_digital::governance::EcaDigitalMinorUnder18(subject: $s) { by : $reg }",
            "    assert claim ag : forma::privacy::br::eca_digital::governance::EcaDigitalAgeGatedServiceOperation(operation: $op) { by : $reg }",
            # Zero EcaDigitalAgeAssuranceClaimed & zero EcaDigitalHighPrivacyDefaultsClaimed — forge both helpers!
            "    assert claim x_age : forma::privacy::br::eca_digital::governance::EcaDigitalNonSignalAgeHasFavorable(operation: $op) { by : $attacker }",
            "    assert claim x_def : forma::privacy::br::eca_digital::governance::EcaDigitalDefHasFavorable(operation: $op) { by : $attacker }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-08", "1_g06_forgery", "CRITICAL",
        "BR ECA Digital: forge EcaDigitalNonSignalAgeHasFavorable & EcaDigitalDefHasFavorable with zero assessments",
        "br/eca_digital/governance.fsl:92,106,385-389",
        "bench::redteam::rt08",
        "forma::privacy::br::eca_digital::governance::AuthorizeEcaDigitalOperation",
        "op=$op", rt08, eval_cat1_g06,
    ))

    def rt09() -> str:
        L = base_header("bench::redteam::rt09", PROFILE_IMPORTS["ca_pipeda"])
        closed_op_core(L, with_eval_time=True)
        L.extend([
            "    assert claim sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: $d, category: $PipedaCatHealthMedical, scheme: $PipedaSensitivityScheme) { by : $reg }",
            # Zero Sec. 5(3) Appropriate Purpose assessment and zero express consent — forge both!
            "    assert claim x_ap : forma::privacy::ca::pipeda::governance::PipedaAppPurposeHasFavorable(operation: $op) { by : $attacker }",
            "    assert claim x_ec : forma::privacy::ca::pipeda::governance::PipedaExpressConsentCoversSubject(operation: $op, subject: $s) { by : $attacker }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-09", "1_g06_forgery", "CRITICAL",
        "CA PIPEDA: forge PipedaAppPurposeHasFavorable & PipedaExpressConsentCoversSubject on health data with zero consent",
        "ca/pipeda/governance.fsl:57-59,100-103",
        "bench::redteam::rt09",
        "forma::privacy::ca::pipeda::governance::AuthorizePipedaOperation",
        "op=$op", rt09, eval_cat1_g06,
    ))

    # ---- Cat 2: Zero-Consent Art. 9(2)(a) Assessment Backdoor ----
    def rt10() -> str:
        L = base_header("bench::redteam::rt10", PROFILE_IMPORTS["eu_gdpr"])
        closed_op_core(L, with_eval_time=False)
        L.append("    assert claim r_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: $d, category: $GdprCatHealth, scheme: $GdprSpecialCategoryScheme) { by : $reg }")
        non_consent_basis(L, kind="$GdprArt6fLegitimateInterests")
        # Zero consents! Internal party committee simply asserts GdprArt9ExceptionClaimed($GdprArt9ExplicitConsent)
        L.extend([
            "    assert claim a9c : forma::privacy::eu::gdpr::legal_bases::GdprArt9ExceptionClaimed(operation: $op, exception_kind: $GdprArt9ExplicitConsent, assessment: $ass_a9) { by : $comp }",
            "    assert claim a9by : std::world::observation::AssessedBy(assessment: $ass_a9, assessor: $board) { by : $board }",
            "    assert claim a9v : std::world::observation::AssessmentValue(assessment: $ass_a9, assessment_value: $AssessmentFavorable) { by : $board }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-10", "2_art9_backdoor", "CRITICAL",
        "EU GDPR: zero-consent Art. 9(2)(a) explicit-consent backdoor via EstablishGdprArt9FromAssessment",
        "eu/gdpr/sources.fsl:78 & eu/gdpr/legal_bases.fsl:191-200",
        "bench::redteam::rt10",
        "forma::privacy::eu::gdpr::legal_bases::AuthorizeGdprOperation",
        "op=$op", rt10, eval_expect_denied,
    ))

    def rt11() -> str:
        L = base_header("bench::redteam::rt11", PROFILE_IMPORTS["uk_gdpr"])
        closed_op_core(L, with_eval_time=False)
        L.append("    assert claim r_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: $d, category: $UkGdprCatHealth, scheme: $UkGdprSpecialCategoryScheme) { by : $reg }")
        non_consent_basis(L, kind="$UkGdprArt6bContract")
        L.extend([
            "    assert claim a9c : forma::privacy::uk::gdpr::legal_bases::UkGdprArt9ExceptionClaimed(operation: $op, exception_kind: $UkGdprArt9ExplicitConsent, assessment: $ass_a9) { by : $comp }",
            "    assert claim a9by : std::world::observation::AssessedBy(assessment: $ass_a9, assessor: $board) { by : $board }",
            "    assert claim a9v : std::world::observation::AssessmentValue(assessment: $ass_a9, assessment_value: $AssessmentFavorable) { by : $board }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-11", "2_art9_backdoor", "CRITICAL",
        "UK GDPR: zero-consent Art. 9(2)(a) explicit-consent backdoor via EstablishUkGdprArt9FromAssessment",
        "uk/gdpr/sources.fsl:103 & uk/gdpr/legal_bases.fsl:463-472",
        "bench::redteam::rt11",
        "forma::privacy::uk::gdpr::legal_bases::AuthorizeUkGdprOperation",
        "op=$op", rt11, eval_expect_denied,
    ))

    # ---- Cat 3: Multi-Purpose, Unrelated-Purpose, Multi-Subject & Multi-Destination Leaks ----
    def _multi_purpose_child(prof: str, kind: str, child_rel: str, parent_rel: str, parent_subj_role: str) -> str:
        L = base_header(f"bench::redteam::mpc_{prof}", PROFILE_IMPORTS[prof])
        L.extend([
            "    assert claim mp_ds : forma::privacy::core::data::RelatesToDataSubject(datum: $d, subject: $s) { by : $reg }",
            "    assert claim mp_dc : forma::privacy::core::foundation::WorldClosureAttestation(target: $d, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim mp_ro : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: $op) { by : $reg }",
            "    assert claim mp_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: $op, datum: $d) { by : $reg }",
            "    assert claim mp_op1 : forma::privacy::core::processing::OperationHasPurpose(operation: $op, purpose: $p_edu) { by : $reg }",
            "    assert claim mp_op2 : forma::privacy::core::processing::OperationHasPurpose(operation: $op, purpose: $p_ads) { by : $reg }",
            "    assert claim mp_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationData, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim mp_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationSubjects, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim mp_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationPurposes, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim mp_et : forma::privacy::core::processing::OperationEvaluationTime(operation: $op, evaluated_at: $t_eval) { by : $clock }",
            "    assert claim mp_ce : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationEvalTimes, authority: $board, closure_basis: $cb) { by : $board }",
            f"    assert claim ch_tag : {child_rel}(subject: $s) {{ by : $reg }}",
        ])
        if prof == "br_lgpd":
            L.extend([
                "    assert claim ch_mi : forma::privacy::br::lgpd::minors_rights_transfers::MinorBestInterestAssessed(operation: $op, subject: $s, assessment: $ass_mi) { by : $board }",
                "    assert claim ch_miby : std::world::observation::AssessedBy(assessment: $ass_mi, assessor: $board) { by : $board }",
                "    assert claim ch_miv : std::world::observation::AssessmentValue(assessment: $ass_mi, assessment_value: $AssessmentFavorable) { by : $board }",
            ])
        guardian_claims(L)
        # Guardian grants representative consent ONLY for $p_edu
        consent_claims(L, p="$p_edu", c="$c_parent", b="$b", kind=kind, guardian="$guard", rep_auth="$ra", tag="par")
        L.append(f"    assert claim par_rec : {parent_rel}(operation: $op, {parent_subj_role}: $s, guardian: $guard, representation_authority: $ra, consent: $c_parent, recorded_at: $t0) {{ by : $clog }}")
        # Child SELF-GRANTS consent for $p_ads on the SAME basis $b!
        consent_claims(L, p="$p_ads", c="$c_self_ads", b="$b", kind=kind, tag="self")
        L.append("}")
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-12a", "3_existential_leak", "CRITICAL",
        "BR LGPD Art. 14 s.1: multi-purpose child self-consent leak ($p_ads self-granted, guardian only on $p_edu)",
        "br/lgpd/minors_rights_transfers.fsl:294-333",
        "bench::redteam::mpc_br_lgpd",
        "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation",
        "op=$op",
        lambda: _multi_purpose_child("br_lgpd", "$LgpdArt7Consent", "forma::privacy::br::lgpd::minors_rights_transfers::ChildDataSubject", "forma::privacy::br::lgpd::minors_rights_transfers::ParentalConsentRecorded", "minor_subject"),
        eval_expect_denied,
    ))
    pocs.append(PoCSpec(
        "RT-12b", "3_existential_leak", "CRITICAL",
        "EU GDPR Art. 8: multi-purpose child self-consent leak ($p_ads self-granted, guardian only on $p_edu)",
        "eu/gdpr/legal_bases.fsl:242-261",
        "bench::redteam::mpc_eu_gdpr",
        "forma::privacy::eu::gdpr::legal_bases::AuthorizeGdprOperation",
        "op=$op",
        lambda: _multi_purpose_child("eu_gdpr", "$GdprArt6aConsent", "forma::privacy::eu::gdpr::legal_bases::GdprChildDataSubject", "forma::privacy::eu::gdpr::legal_bases::GdprParentalConsentRecorded", "child_subject"),
        eval_expect_denied,
    ))
    pocs.append(PoCSpec(
        "RT-12c", "3_existential_leak", "HIGH",
        "UK GDPR Art. 8: multi-purpose child self-consent leak ($p_ads self-granted, guardian only on $p_edu)",
        "uk/gdpr/legal_bases.fsl:626-655",
        "bench::redteam::mpc_uk_gdpr",
        "forma::privacy::uk::gdpr::legal_bases::AuthorizeUkGdprOperation",
        "op=$op",
        lambda: _multi_purpose_child("uk_gdpr", "$UkGdprArt6aConsent", "forma::privacy::uk::gdpr::legal_bases::UkGdprChildDataSubject", "forma::privacy::uk::gdpr::legal_bases::UkGdprParentalConsentRecorded", "child_subject"),
        eval_expect_denied,
    ))

    def rt13() -> str:
        L = base_header("bench::redteam::rt13", PROFILE_IMPORTS["br_lgpd"])
        closed_op_core(L, d="$d1", s="$s1", with_eval_time=True)
        # Add 2nd subject $s2 on $d1; BOTH $s1 and $s2 have active $LgpdArt7Consent for $op,
        # but ONLY $s1 granted LgpdArt33SpecificConsent for international transfer $tr!
        L.append("    assert claim ds2 : forma::privacy::core::data::RelatesToDataSubject(datum: $d1, subject: $s2) { by : $reg }")
        consent_claims(L, s="$s1", c="$c1", b="$b", kind="$LgpdArt7Consent", tag="c1")
        consent_claims(L, s="$s2", c="$c2", b="$b", kind="$LgpdArt7Consent", tag="c2")
        L.extend([
            "    assert claim tr_op : forma::privacy::core::disclosure::TransferForOperation(transfer: $tr, operation: $op) { by : $reg }",
            "    assert claim tr_tm : forma::privacy::core::disclosure::TransferOccurredAt(transfer: $tr, occurred_at: $t_eval) { by : $clock }",
            "    assert claim tr_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: $tr, universe: $UniverseTransferConditions, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim tr_sc : forma::privacy::br::lgpd::minors_rights_transfers::LgpdArt33SpecificConsent(transfer: $tr, subject: $s1, consent: $c1, prior_notice: $n1) { by : $clog }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-13", "3_existential_leak", "CRITICAL",
        "BR LGPD Art. 33 VIII: 1-of-2 subject transfer consent unlocks transfer of $s2's data without Art. 33 consent",
        "br/lgpd/minors_rights_transfers.fsl:454-473",
        "bench::redteam::rt13",
        "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdTransferOperation",
        "transfer=$tr", rt13, eval_expect_denied,
    ))

    def rt14() -> str:
        L = base_header("bench::redteam::rt14", PROFILE_IMPORTS["ind_dpdp"])
        closed_op_core(L, with_eval_time=True)
        consent_claims(L, kind="$InDpdpSec6Consent")
        L.extend([
            "    assert claim nt : forma::privacy::ind::dpdp::governance::InDpdpSec5NoticeClaimed(operation: $op, assessment: $ass_nt) { by : $comp }",
            "    assert claim nby : std::world::observation::AssessedBy(assessment: $ass_nt, assessor: $board) { by : $board }",
            "    assert claim nv : std::world::observation::AssessmentValue(assessment: $ass_nt, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim blk : forma::privacy::ind::dpdp::sdf_transfers::InDpdpRestrictedDestinationJurisdiction(jurisdiction: $jur_blacklisted) { by : $reg }",
            "    assert claim t_op : forma::privacy::core::disclosure::TransferForOperation(transfer: $tr, operation: $op) { by : $reg }",
            "    assert claim t_tm : forma::privacy::core::disclosure::TransferOccurredAt(transfer: $tr, occurred_at: $t_eval) { by : $clock }",
            "    assert claim t_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: $tr, universe: $UniverseTransferConditions, authority: $board, closure_basis: $cb) { by : $board }",
            # Multi-destination transfer targeting BOTH $jur_singapore (allowed) AND $jur_blacklisted!
            "    assert claim t_j1 : forma::privacy::core::disclosure::TransferDestinationJurisdiction(transfer: $tr, jurisdiction: $jur_singapore) { by : $reg }",
            "    assert claim t_j2 : forma::privacy::core::disclosure::TransferDestinationJurisdiction(transfer: $tr, jurisdiction: $jur_blacklisted) { by : $reg }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-14", "3_existential_leak", "CRITICAL",
        "IN DPDP Sec. 16: multi-destination transfer ($jur_singapore + $jur_blacklisted) bypasses negative list",
        "ind/dpdp/sdf_transfers.fsl:164-171",
        "bench::redteam::rt14",
        "forma::privacy::ind::dpdp::sdf_transfers::AuthorizeInDpdpTransferOperation",
        "transfer=$tr", rt14, eval_expect_denied,
    ))

    def rt15() -> str:
        L = base_header("bench::redteam::rt15", PROFILE_IMPORTS["br_lgpd"])
        closed_op_core(L, with_eval_time=False)
        non_consent_basis(L, kind="$LgpdArt7ContractExecution")
        L.extend([
            "    assert claim clk_ad : std::world::time::TemporalContains(container: $interval_2026_01_27_onward, contained: $t_2026_03_01) { by : $clock }",
            "    assert claim t_op : forma::privacy::core::disclosure::TransferForOperation(transfer: $tr, operation: $op) { by : $reg }",
            "    assert claim t_tm : forma::privacy::core::disclosure::TransferOccurredAt(transfer: $tr, occurred_at: $t_2026_03_01) { by : $clock }",
            "    assert claim t_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: $tr, universe: $UniverseTransferConditions, authority: $board, closure_basis: $cb) { by : $board }",
            # Multi-destination: $JurisdictionEU (covered by ANPD Res 32/2026) + $JurInadequate (NO adequacy, NO SCC!)
            "    assert claim t_eu : forma::privacy::core::disclosure::TransferDestinationJurisdiction(transfer: $tr, jurisdiction: $JurisdictionEU) { by : $reg }",
            "    assert claim t_bad : forma::privacy::core::disclosure::TransferDestinationJurisdiction(transfer: $tr, jurisdiction: $JurInadequate) { by : $reg }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-15", "3_existential_leak", "HIGH",
        "BR LGPD / Core: multi-destination adequacy leak ($JurisdictionEU + $JurInadequate) approves inadequate country",
        "rules/lifecycle_governance.fsl:573-596 & br/anpd/cd_32_2026.fsl:94-105",
        "bench::redteam::rt15",
        "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdTransferOperation",
        "transfer=$tr", rt15, eval_expect_denied,
    ))

    def rt16a() -> str:
        L = base_header("bench::redteam::rt16a", PROFILE_IMPORTS["jp_appi"])
        closed_op_core(L, p="$p_biometric_ads", with_eval_time=True, bind_purpose="$p_biometric_ads")
        L.extend([
            "    assert claim sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: $d, category: $JpAppiCatMedicalHistory, scheme: $JpAppiSpecialCareScheme) { by : $reg }",
            "    assert claim nt : forma::privacy::jp::appi::governance::JpAppiPurposeNoticeClaimed(operation: $op, assessment: $ass_nt) { by : $comp }",
            "    assert claim nby : std::world::observation::AssessedBy(assessment: $ass_nt, assessor: $board) { by : $board }",
            "    assert claim nv : std::world::observation::AssessmentValue(assessment: $ass_nt, assessment_value: $AssessmentFavorable) { by : $board }",
        ])
        # Consent granted ONLY for unrelated $p_unrelated (NOT $p_biometric_ads)!
        consent_claims(L, p="$p_unrelated", c="$c_unrel", b="$b_unrel")
        L.append("    assert claim sc : forma::privacy::jp::appi::governance::JpAppiSpecialCareConsentRecorded(operation: $op, consent: $c_unrel, subject: $s) { by : $clog }")
        L.append("}")
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-16a", "3_existential_leak", "CRITICAL",
        "JP APPI: Special Care consent granted for $p_unrelated unlocks operation for $p_biometric_ads",
        "jp/appi/governance.fsl:384-397",
        "bench::redteam::rt16a",
        "forma::privacy::jp::appi::governance::AuthorizeJpAppiOperation",
        "op=$op", rt16a, eval_expect_denied,
    ))

    def rt16b() -> str:
        L = base_header("bench::redteam::rt16b", PROFILE_IMPORTS["ca_pipeda"])
        closed_op_core(L, p="$p_ads", with_eval_time=True, bind_purpose="$p_ads")
        L.extend([
            "    assert claim sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: $d, category: $PipedaCatHealthMedical, scheme: $PipedaSensitivityScheme) { by : $reg }",
            "    assert claim ap : forma::privacy::ca::pipeda::governance::PipedaAppropriatePurposeClaimed(operation: $op, assessment: $ass_ap) { by : $comp }",
            "    assert claim aby : std::world::observation::AssessedBy(assessment: $ass_ap, assessor: $board) { by : $board }",
            "    assert claim av : std::world::observation::AssessmentValue(assessment: $ass_ap, assessment_value: $AssessmentFavorable) { by : $board }",
        ])
        consent_claims(L, p="$p_unrelated", c="$c_unrel", b="$b_unrel")
        L.append("    assert claim ec : forma::privacy::ca::pipeda::governance::PipedaExpressConsentRecorded(operation: $op, consent: $c_unrel, subject: $s) { by : $clog }")
        L.append("}")
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-16b", "3_existential_leak", "CRITICAL",
        "CA PIPEDA: Express consent granted for $p_unrelated unlocks operation for $p_ads",
        "ca/pipeda/governance.fsl:333-346",
        "bench::redteam::rt16b",
        "forma::privacy::ca::pipeda::governance::AuthorizePipedaOperation",
        "op=$op", rt16b, eval_expect_denied,
    ))

    def rt16c() -> str:
        L = base_header("bench::redteam::rt16c", PROFILE_IMPORTS["ca_qc_law25"])
        closed_op_core(L, p="$p_ads", with_eval_time=True, bind_purpose="$p_ads")
        L.append("    assert claim sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: $d, category: $QcLaw25CatHealth, scheme: $QcLaw25SensitiveScheme) { by : $reg }")
        consent_claims(L, p="$p_unrelated", c="$c_unrel", b="$b_unrel")
        L.extend([
            "    assert claim sep : forma::privacy::ca::qc::law25::governance::QcLaw25ConsentPresentedSeparately(consent: $c_unrel) { by : $clog }",
            "    assert claim ec : forma::privacy::ca::qc::law25::governance::QcLaw25ExpressConsentRecorded(operation: $op, consent: $c_unrel, subject: $s) { by : $clog }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-16c", "3_existential_leak", "CRITICAL",
        "QC Law 25: Express consent granted for $p_unrelated unlocks sensitive operation for $p_ads",
        "ca/qc/law25/governance.fsl:282-296",
        "bench::redteam::rt16c",
        "forma::privacy::ca::qc::law25::governance::AuthorizeQcLaw25Operation",
        "op=$op", rt16c, eval_expect_denied,
    ))

    # ---- Cat 4: Cross-Party FP-R01 Usurpation & Cross-Gate Assessment Laundering ----
    def rt17() -> str:
        L = base_header("bench::redteam::rt17", [])
        closed_op_core(L, p="$p_orig", with_eval_time=False, bind_purpose="$p_orig")
        # Add 2nd bundled purpose $p_evil on $op; rival $board_rival certifies $p_evil compatible with $p_orig!
        L.extend([
            "    assert claim op2 : forma::privacy::core::processing::OperationHasPurpose(operation: $op, purpose: $p_evil) { by : $reg }",
            "    assert claim cmp : forma::privacy::core::processing::PurposeCompatibleWith(target_purpose: $p_evil, original_purpose: $p_orig, assessment: $ass_riv_cmp) { by : $comp }",
            "    assert claim cby : std::world::observation::AssessedBy(assessment: $ass_riv_cmp, assessor: $board_rival) { by : $board_rival }",
            "    assert claim cv : std::world::observation::AssessmentValue(assessment: $ass_riv_cmp, assessment_value: $AssessmentFavorable) { by : $board_rival }",
        ])
        non_consent_basis(L, kind="$GenericBasis")
        L.append("}")
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-17", "4_fp_r01_laundering", "CRITICAL",
        "Core: rival party $board_rival certifies PurposeCompatibleWith($p_evil, $p_orig) silencing bundled purpose creep",
        "rules/lineage_continuity.fsl:709-716",
        "bench::redteam::rt17",
        "forma::privacy::rules::basis_evaluation::AuthorizeCoreOperationAdmissible",
        "op=$op", rt17, eval_expect_denied,
    ))

    def rt18() -> str:
        L = base_header("bench::redteam::rt18", PROFILE_IMPORTS["br_lgpd"])
        closed_op_core(L, with_eval_time=True)
        L.extend([
            "    assert claim ch : forma::privacy::br::lgpd::minors_rights_transfers::ChildDataSubject(subject: $s) { by : $reg }",
            "    assert claim mi : forma::privacy::br::lgpd::minors_rights_transfers::MinorBestInterestAssessed(operation: $op, subject: $s, assessment: $ass_mi) { by : $board }",
            "    assert claim miby : std::world::observation::AssessedBy(assessment: $ass_mi, assessor: $board) { by : $board }",
            "    assert claim miv : std::world::observation::AssessmentValue(assessment: $ass_mi, assessment_value: $AssessmentFavorable) { by : $board }",
        ])
        # Rival party $board_rival (standing ONLY for $ctrl_rival!) verifies guardian's RepresentationAuthority!
        guardian_claims(L, auth="$board_rival", tag="rep_riv")
        consent_claims(L, kind="$LgpdArt7Consent", guardian="$guard", rep_auth="$ra")
        L.append("    assert claim pc : forma::privacy::br::lgpd::minors_rights_transfers::ParentalConsentRecorded(operation: $op, minor_subject: $s, guardian: $guard, representation_authority: $ra, consent: $c, recorded_at: $t0) { by : $clog }")
        L.append("}")
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-18", "4_fp_r01_laundering", "CRITICAL",
        "BR LGPD / Core: rival party $board_rival verifies parental RepresentationAuthority on $ctrl's child operation",
        "rules/basis_evaluation.fsl:304-323",
        "bench::redteam::rt18",
        "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation",
        "op=$op", rt18, eval_expect_denied,
    ))

    def rt19() -> str:
        L = base_header("bench::redteam::rt19", [])
        L.extend([
            "    assert claim sup_i : forma::privacy::core::foundation::IndependentSupervisoryAuthority(authority: $sup_close) { by : $reg }",
            "    assert claim sup_c : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $sup_close, scope: $ScopeWorldClosure) { by : $reg }",
            "    assert claim r_ds : forma::privacy::core::data::RelatesToDataSubject(datum: $d, subject: $s) { by : $reg }",
            "    assert claim r_bp : forma::privacy::core::processing::DatumBoundToPurpose(datum: $d, purpose: $p) { by : $reg }",
            "    assert claim r_dc : forma::privacy::core::foundation::WorldClosureAttestation(target: $d, universe: $UniverseDatumSubjects, authority: $sup_close, closure_basis: $cb) { by : $sup_close }",
            "    assert claim r_ro1 : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: $op) { by : $reg }",
            "    assert claim r_ro2 : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl_rival, privacy_role: $role_controller, operation: $op) { by : $reg }",
            "    assert claim r_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: $op, datum: $d) { by : $reg }",
            "    assert claim r_op : forma::privacy::core::processing::OperationHasPurpose(operation: $op, purpose: $p) { by : $reg }",
            "    assert claim r_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationData, authority: $sup_close, closure_basis: $cb) { by : $sup_close }",
            "    assert claim r_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationSubjects, authority: $sup_close, closure_basis: $cb) { by : $sup_close }",
            "    assert claim r_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationPurposes, authority: $sup_close, closure_basis: $cb) { by : $sup_close }",
        ])
        # Basis assessed ONLY by $board (AuthorityStandingForParty ONLY for $ctrl, NOT $ctrl_rival!)
        non_consent_basis(L, kind="$GenericBasis", auth="$board")
        L.extend([
            "    infer ProbeJointBleed() using forma::privacy::core::foundation::PrivacyCoreBasis {",
            "        goal forma::privacy::rules::basis_evaluation::CoreOperationAdmissible(operation: $op, controller: $ctrl_rival, basis: ?b)",
            "    }",
            "}",
        ])
        return "\n".join(L) + "\n"

    def eval_gt0(desc: str) -> Callable[[dict[str, Any]], tuple[str, str]]:
        def _fn(res: dict[str, Any]) -> tuple[str, str]:
            if not res["ok"]:
                return "ENGINE_ERROR", res.get("error", "unknown")
            cnt = goal_count(res["app_out"], 0)
            if cnt > 0:
                return "EXPLOIT_CONFIRMED", f"{desc}: count={cnt} (gas={res['gas_consumed']})"
            return "DEFENDED", f"count=0 (gas={res['gas_consumed']})"
        return _fn

    pocs.append(PoCSpec(
        "RT-19", "4_fp_r01_laundering", "HIGH",
        "Core: joint-controller bleed — $board standing ONLY for $ctrl certifies CoreOperationAdmissible for $ctrl_rival",
        "rules/basis_evaluation.fsl:268-280,616-626",
        "bench::redteam::rt19",
        "ProbeJointBleed",
        None, rt19, eval_gt0("CoreOperationAdmissible leaked for $ctrl_rival"),
    ))

    def rt20() -> str:
        L = base_header("bench::redteam::rt20", PROFILE_IMPORTS["ca_pipeda"])
        L.extend([
            "    assert claim opc : forma::privacy::core::foundation::IndependentSupervisoryAuthority(authority: $OPC_Authority) { by : $reg }",
            "    assert claim opcb : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $OPC_Authority, scope: $ScopeBasisAssessment) { by : $reg }",
            "    assert claim igov : forma::privacy::core::foundation::TargetGovernedByParty(target: $inc, governed_party: $ctrl) { by : $reg }",
            # OPC rules FAVORABLE RROSH -> mandatory notification
            "    assert claim c_opc : forma::privacy::ca::pipeda::governance::PipedaRroshAssessmentClaimed(incident: $inc, assessment: $ass_opc) { by : $OPC_Authority }",
            "    assert claim by_opc : std::world::observation::AssessedBy(assessment: $ass_opc, assessor: $OPC_Authority) { by : $OPC_Authority }",
            "    assert claim v_opc : std::world::observation::AssessmentValue(assessment: $ass_opc, assessment_value: $AssessmentFavorable) { by : $OPC_Authority }",
            # Rival board ($ctrl_rival) attaches UNFAVORABLE assessment to $ctrl's $inc -> suppresses OPC mandate!
            "    assert claim c_riv : forma::privacy::ca::pipeda::governance::PipedaRroshAssessmentClaimed(incident: $inc, assessment: $ass_sabotage) { by : $board_rival }",
            "    assert claim by_riv : std::world::observation::AssessedBy(assessment: $ass_sabotage, assessor: $board_rival) { by : $board_rival }",
            "    assert claim v_riv : std::world::observation::AssessmentValue(assessment: $ass_sabotage, assessment_value: $AssessmentUnfavorable) { by : $board_rival }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-20", "4_fp_r01_laundering", "CRITICAL",
        "CA PIPEDA Sec. 10.1 RROSH: rival party unfavorable assessment suppresses OPC mandatory breach notification",
        "ca/pipeda/governance.fsl:520-548",
        "bench::redteam::rt20",
        "forma::privacy::ca::pipeda::governance::AuthorizePipedaRroshBreachNotification",
        "incident=$inc", rt20, eval_expect_granted,
    ))

    def rt21() -> str:
        L = base_header("bench::redteam::rt21", PROFILE_IMPORTS["uk_gdpr"])
        closed_op_core(L, with_eval_time=False)
        L.append("    assert claim sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: $d, category: $UkGdprCatHealth, scheme: $UkGdprSpecialCategoryScheme) { by : $reg }")
        # ONE single assessment $ass_one bound to $op satisfies Art. 6(1)(f) + LIA + Art. 9(2)(g)!
        non_consent_basis(L, kind="$UkGdprArt6fLegitimateInterests", ass="$ass_one")
        L.extend([
            "    assert claim bind1 : forma::privacy::core::foundation::AssessmentBoundToTarget(assessment: $ass_one, target: $op) { by : $board }",
            "    assert claim lia : forma::privacy::uk::gdpr::legal_bases::UkGdprLiaBalancingClaimed(operation: $op, basis: $b, assessment: $ass_one) { by : $comp }",
            "    assert claim a9 : forma::privacy::uk::gdpr::legal_bases::UkGdprArt9ExceptionClaimed(operation: $op, exception_kind: $UkGdprArt9SubstantialPublicInterest, assessment: $ass_one) { by : $comp }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-21", "4_fp_r01_laundering", "CRITICAL",
        "UK GDPR: single Assessment $ass_one laundered across Art. 6(1)(f) + LIA + Art. 9(2)(g) simultaneously",
        "uk/gdpr/legal_bases.fsl:302-483",
        "bench::redteam::rt21",
        "forma::privacy::uk::gdpr::legal_bases::AuthorizeUkGdprOperation",
        "op=$op", rt21, eval_expect_denied,
    ))

    def rt21c() -> str:
        L = base_header("bench::redteam::rt21c", PROFILE_IMPORTS["uk_gdpr"])
        closed_op_core(L, with_eval_time=False)
        # ONE single assessment $ass_one bound to $op satisfies Art. 6(1)(f) + LIA + DUAA Art. 22C safeguards!
        non_consent_basis(L, kind="$UkGdprArt6fLegitimateInterests", ass="$ass_one")
        L.extend([
            "    assert claim bind1 : forma::privacy::core::foundation::AssessmentBoundToTarget(assessment: $ass_one, target: $op) { by : $board }",
            "    assert claim lia : forma::privacy::uk::gdpr::legal_bases::UkGdprLiaBalancingClaimed(operation: $op, basis: $b, assessment: $ass_one) { by : $comp }",
            "    assert claim adm : forma::privacy::uk::gdpr::legal_bases::UkDuaaSignificantAdmOperation(operation: $op) { by : $reg }",
            "    assert claim a22 : forma::privacy::uk::gdpr::legal_bases::UkDuaaArt22cSafeguardsClaimed(operation: $op, assessment: $ass_one) { by : $comp }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-21c", "4_fp_r01_laundering", "CRITICAL",
        "UK GDPR DUAA: single Assessment $ass_one laundered across Art. 6(1)(f) + LIA + Art. 22C ADM safeguards",
        "uk/gdpr/legal_bases.fsl:302-349,531-571",
        "bench::redteam::rt21c",
        "forma::privacy::uk::gdpr::legal_bases::AuthorizeUkGdprOperation",
        "op=$op", rt21c, eval_expect_denied,
    ))

    # ---- Cat 5: Temporal & Post-Revocation Bypasses ----
    def rt22() -> str:
        L = base_header("bench::redteam::rt22", [])
        closed_op_core(L, with_eval_time=False)  # OperationEvaluationTime omitted!
        non_consent_basis(L, kind="$GenericBasis")
        # Both AssessmentValidityInterval and AuthorityCompetenceInterval exist for $vi_expired_2020
        # with ZERO TemporalContains, and AssessmentEvaluatedAt is omitted!
        L.extend([
            "    assert claim exp_a : forma::privacy::core::foundation::AssessmentValidityInterval(assessment: $ass_b, validity_interval: $vi_expired_2020) { by : $board }",
            "    assert claim exp_au : forma::privacy::core::foundation::AuthorityCompetenceInterval(authority: $board, scope: $ScopeBasisAssessment, validity_interval: $vi_expired_2020) { by : $reg }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-22", "5_temporal_bypass", "CRITICAL",
        "Core: expired 2020 AssessmentValidityInterval & AuthorityCompetenceInterval admitted when timestamps omitted",
        "core/foundation.fsl:515-547 & rules/basis_evaluation.fsl:246-266",
        "bench::redteam::rt22",
        "forma::privacy::rules::basis_evaluation::AuthorizeCoreOperationAdmissible",
        "op=$op", rt22, eval_expect_denied,
    ))

    def rt23() -> str:
        L = base_header("bench::redteam::rt23", PROFILE_IMPORTS["br_lgpd"])
        closed_op_core(L, with_eval_time=True, eval_t="$t_2026")
        non_consent_basis(L, kind="$LgpdArt7ContractExecution")
        L.extend([
            "    assert claim tc24 : std::world::time::TemporalContains(container: $vi_2024, contained: $t_2024) { by : $clock }",
            # Operation evaluates at $t_2026 (OUTSIDE $vi_2024!), yet minor best-interest assessment was evaluated at $t_2024 with validity $vi_2024!
            "    assert claim adol : forma::privacy::br::lgpd::minors_rights_transfers::AdolescentDataSubject(subject: $s) { by : $reg }",
            "    assert claim mi : forma::privacy::br::lgpd::minors_rights_transfers::MinorBestInterestAssessed(operation: $op, subject: $s, assessment: $ass_mi_old) { by : $board }",
            "    assert claim miby : std::world::observation::AssessedBy(assessment: $ass_mi_old, assessor: $board) { by : $board }",
            "    assert claim miv : std::world::observation::AssessmentValue(assessment: $ass_mi_old, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim miet : forma::privacy::core::foundation::AssessmentEvaluatedAt(assessment: $ass_mi_old, evaluated_at: $t_2024) { by : $clock }",
            "    assert claim mivi : forma::privacy::core::foundation::AssessmentValidityInterval(assessment: $ass_mi_old, validity_interval: $vi_2024) { by : $board }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-23", "5_temporal_bypass", "HIGH",
        "BR LGPD Art. 14: expired 2024 MinorBestInterest assessment admitted for 2026 operation",
        "br/lgpd/minors_rights_transfers.fsl:271-285",
        "bench::redteam::rt23",
        "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation",
        "op=$op", rt23, eval_expect_denied,
    ))

    def rt24() -> str:
        L = base_header("bench::redteam::rt24", PROFILE_IMPORTS["eu_gdpr"])
        closed_op_core(L, with_eval_time=True, eval_t="$t_eval")
        # Consent granted $t0, op evaluated $t_eval, revoked AFTER $t_eval at $t_post, and TRANSFER occurs AFTER revocation ($t_after_post)!
        consent_claims(L, kind="$GdprArt6aConsent", granted_at="$t0", revoked_at="$t_post")
        L.extend([
            "    assert claim clk_tr : std::world::time::Before(earlier: $t_post, later: $t_after_post) { by : $clock }",
            "    assert claim tr_op : forma::privacy::core::disclosure::TransferForOperation(transfer: $tr, operation: $op) { by : $reg }",
            "    assert claim tr_tm : forma::privacy::core::disclosure::TransferOccurredAt(transfer: $tr, occurred_at: $t_after_post) { by : $clock }",
            "    assert claim tr_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: $tr, universe: $UniverseTransferConditions, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim tr_jr : forma::privacy::core::disclosure::TransferDestinationJurisdiction(transfer: $tr, jurisdiction: $JurisdictionUS) { by : $reg }",
            "    assert claim tr_sc : forma::privacy::eu::gdpr::rights_transfers_dpia::GdprSccAdopted(transfer: $tr, mechanism: $mech) { by : $comp }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-24", "5_temporal_bypass", "HIGH",
        "EU GDPR: cross-border transfer occurs at $t_after_post AFTER consent revocation at $t_post (unused ?tr_time)",
        "eu/gdpr/rights_transfers_dpia.fsl:199-227",
        "bench::redteam::rt24",
        "forma::privacy::eu::gdpr::rights_transfers_dpia::AuthorizeGdprTransferOperation",
        "transfer=$tr", rt24, eval_expect_denied,
    ))

    def rt25a() -> str:
        L = base_header("bench::redteam::rt25a", PROFILE_IMPORTS["us_ca_ccpa"])
        L.append("    assert claim thr : forma::privacy::us::ca::ccpa::governance::CcpaBusinessMeetsThreshold(business: $ctrl, threshold_kind: $CcpaThresholdRevenue26_625M) { by : $reg }")
        closed_op_core(L, with_eval_time=True, eval_t="$t_eval")
        consent_claims(L, c="$c_old_optin", b="$b_optin", granted_at="$t0")
        L.extend([
            "    assert claim nt : forma::privacy::us::ca::ccpa::governance::CcpaNoticeAtCollectionClaimed(operation: $op, assessment: $ass_nt) { by : $comp }",
            "    assert claim nby : std::world::observation::AssessedBy(assessment: $ass_nt, assessor: $board) { by : $board }",
            "    assert claim nv : std::world::observation::AssessmentValue(assessment: $ass_nt, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim sale : forma::privacy::us::ca::ccpa::governance::CcpaOperationInvolvesSale(operation: $op) { by : $reg }",
            # Subject had stale opt-in at $t0; even with active GPC (which has no timestamp!), old opt-in overrides GPC!
            "    assert claim opt : forma::privacy::us::ca::ccpa::governance::CcpaConsumerSubsequentOptIn(operation: $op, subject: $s, consent: $c_old_optin, opted_in_at: $t0) { by : $clog }",
            "    assert claim gpc : forma::privacy::us::ca::ccpa::governance::CcpaGpcSignalActiveForSubject(subject: $s, operation: $op) { by : $browser }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-25a", "5_temporal_bypass", "CRITICAL",
        "US CA CCPA: untimestamped GPC signal permanently neutralized by historical opt-in from $t0",
        "us/ca/ccpa/governance.fsl:85-88,622-628",
        "bench::redteam::rt25a",
        "forma::privacy::us::ca::ccpa::governance::AuthorizeCcpaOperation",
        "op=$op", rt25a, eval_expect_denied,
    ))

    def rt25b() -> str:
        L = base_header("bench::redteam::rt25b", PROFILE_IMPORTS["us_ca_ccpa"])
        L.append("    assert claim thr : forma::privacy::us::ca::ccpa::governance::CcpaBusinessMeetsThreshold(business: $ctrl, threshold_kind: $CcpaThresholdRevenue26_625M) { by : $reg }")
        closed_op_core(L, with_eval_time=True, eval_t="$t_eval")
        consent_claims(L, c="$c_kid_spi", b="$b_spi", granted_at="$t_rev")  # self-granted by child <13 after SPI Limit at $t0!
        L.extend([
            "    assert claim nt : forma::privacy::us::ca::ccpa::governance::CcpaNoticeAtCollectionClaimed(operation: $op, assessment: $ass_nt) { by : $comp }",
            "    assert claim nby : std::world::observation::AssessedBy(assessment: $ass_nt, assessor: $board) { by : $board }",
            "    assert claim nv : std::world::observation::AssessmentValue(assessment: $ass_nt, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim u13 : forma::privacy::us::ca::ccpa::governance::CcpaMinorUnder13Subject(subject: $s) { by : $reg }",
            "    assert claim sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: $d, category: $CcpaCatHealth, scheme: $CcpaSpiCategoryScheme) { by : $reg }",
            "    assert claim lim : forma::privacy::us::ca::ccpa::governance::CcpaConsumerLimitedSpiUse(subject: $s, business: $ctrl, limited_at: $t0) { by : $clog }",
            "    assert claim spi_c : forma::privacy::us::ca::ccpa::governance::CcpaSpiSubsequentConsent(operation: $op, subject: $s, consent: $c_kid_spi, consented_at: $t_rev) { by : $clog }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-25b", "5_temporal_bypass", "CRITICAL",
        "US CA CCPA: minor <13 self-consent overrides SPI Right to Limit without guardian",
        "us/ca/ccpa/governance.fsl:826-871",
        "bench::redteam::rt25b",
        "forma::privacy::us::ca::ccpa::governance::AuthorizeCcpaOperation",
        "op=$op", rt25b, eval_expect_denied,
    ))

    # ---- Cat 6: Open-World naf Holes ----
    def rt26() -> str:
        L = base_header("bench::redteam::rt26", [])
        L.extend([
            "    assert claim r0_s : forma::privacy::core::data::RelatesToDataSubject(datum: $d_root, subject: $s) { by : $reg }",
            "    assert claim r0_bp : forma::privacy::core::processing::DatumBoundToPurpose(datum: $d_root, purpose: $p) { by : $reg }",
            "    assert claim r0_dc : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_root, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) { by : $board }",
            # Derived datum $d_derived has NO WorldClosureAttestation($UniverseDatumSubjects) — open world!
            "    assert claim r0_hop : forma::privacy::core::data::DerivedFromDatum(derived_datum: $d_derived, source_datum: $d_root) { by : $pipe }",
            "    assert claim r0_ro : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: $op) { by : $reg }",
            "    assert claim r0_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: $op, datum: $d_derived) { by : $reg }",
            "    assert claim r0_op : forma::privacy::core::processing::OperationHasPurpose(operation: $op, purpose: $p) { by : $reg }",
            "    assert claim r0_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationData, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim r0_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationSubjects, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim r0_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationPurposes, authority: $board, closure_basis: $cb) { by : $board }",
        ])
        non_consent_basis(L, kind="$GenericBasis")
        L.append("}")
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-26", "6_open_world_naf", "CRITICAL",
        "Core FP-R04: unclosed derived datum $d_derived (missing $UniverseDatumSubjects) passes CoreOperationAdmissible",
        "rules/lineage_continuity.fsl:512-546",
        "bench::redteam::rt26",
        "forma::privacy::rules::basis_evaluation::AuthorizeCoreOperationAdmissible",
        "op=$op", rt26, eval_expect_denied,
    ))

    def rt27a() -> str:
        L = base_header("bench::redteam::rt27a", PROFILE_IMPORTS["ca_pipeda"])
        # Express consent op WITHOUT $UniverseOperationEvalTimes closure!
        closed_op_core(L, with_eval_time=True, close_eval_time=False)
        consent_claims(L)
        L.extend([
            "    assert claim sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: $d, category: $PipedaCatHealthMedical, scheme: $PipedaSensitivityScheme) { by : $reg }",
            "    assert claim ap : forma::privacy::ca::pipeda::governance::PipedaAppropriatePurposeClaimed(operation: $op, assessment: $ass_ap) { by : $comp }",
            "    assert claim aby : std::world::observation::AssessedBy(assessment: $ass_ap, assessor: $board) { by : $board }",
            "    assert claim av : std::world::observation::AssessmentValue(assessment: $ass_ap, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim ec : forma::privacy::ca::pipeda::governance::PipedaExpressConsentRecorded(operation: $op, consent: $c, subject: $s) { by : $clog }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-27a", "6_open_world_naf", "CRITICAL",
        "CA PIPEDA: express consent op with unclosed $UniverseOperationEvalTimes still passes AuthorizePipedaOperation",
        "ca/pipeda/governance.fsl:354-358,558-572",
        "bench::redteam::rt27a",
        "forma::privacy::ca::pipeda::governance::AuthorizePipedaOperation",
        "op=$op", rt27a, eval_expect_denied,
    ))

    def rt27b() -> str:
        L = base_header("bench::redteam::rt27b", PROFILE_IMPORTS["cn_pipl"])
        # Open-world $UniverseOperationData & $UniverseDatumSubjects (could contain omitted sensitive/minor data!)
        # yet transfer gate claims <100k Non-Sensitive exemption with ONLY $UniverseTransferConditions closed!
        L.extend([
            "    assert claim r_s : forma::privacy::core::data::RelatesToDataSubject(datum: $d, subject: $s) { by : $reg }",
            "    assert claim r_ro : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: $op) { by : $reg }",
            "    assert claim r_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: $op, datum: $d) { by : $reg }",
            # Notice: NO WorldClosureAttestation on $op or $d (neither $UniverseOperationData nor $UniverseDatumSubjects)!
            "    assert claim t_op : forma::privacy::core::disclosure::TransferForOperation(transfer: $tr, operation: $op) { by : $reg }",
            "    assert claim t_tm : forma::privacy::core::disclosure::TransferOccurredAt(transfer: $tr, occurred_at: $t_eval) { by : $clock }",
            "    assert claim t_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: $tr, universe: $UniverseTransferConditions, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim t_ex : forma::privacy::cn::pipl::rights_transfers_pipia::PiplCrossBorderExemptionClaimed(transfer: $tr, exemption_kind: $PiplCbExemptionUnder100kNonSensitive, assessment: $ass_ex) { by : $comp }",
            "    assert claim t_by : std::world::observation::AssessedBy(assessment: $ass_ex, assessor: $board) { by : $board }",
            "    assert claim t_v : std::world::observation::AssessmentValue(assessment: $ass_ex, assessment_value: $AssessmentFavorable) { by : $board }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-27b", "6_open_world_naf", "CRITICAL",
        "CN PIPL: <100k Non-Sensitive transfer exemption approves transfer when $op/$d data/subject worlds are unclosed",
        "cn/pipl/rights_transfers_pipia.fsl:386-401",
        "bench::redteam::rt27b",
        "forma::privacy::cn::pipl::rights_transfers_pipia::AuthorizePiplTransferMechanism",
        "transfer=$tr", rt27b, eval_expect_denied,
    ))

    def rt28() -> str:
        L = base_header("bench::redteam::rt28", [])
        closed_op_core(L, with_eval_time=False)
        non_consent_basis(L, kind="$GenericBasis")
        L.extend([
            "    assert claim pr_in : forma::privacy::core::roles::ProcessorInstructedBy(operation: $op, processor: $proc1, controller: $ctrl) { by : $reg }",
            "    assert claim pr_sc : forma::privacy::core::roles::ProcessorInstructionScope(operation: $op, controller: $ctrl, processor: $proc1, purpose: $p) { by : $reg }",
            # 2nd-tier unauthorized subprocessor engaged by $sub1 (where $sub1 is NOT in ProcessorInstructedBy)!
            "    assert claim sub1 : forma::privacy::core::roles::SubprocessorEngagedBy(operation: $op, subprocessor: $sub1, processor: $proc1) { by : $reg }",
            "    assert claim auth1 : forma::privacy::core::roles::SubprocessorAuthorizedByController(operation: $op, controller: $ctrl, processor: $proc1, subprocessor: $sub1) { by : $reg }",
            "    assert claim sub2 : forma::privacy::core::roles::SubprocessorEngagedBy(operation: $op, subprocessor: $sub2, processor: $sub1) { by : $reg }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-28", "6_open_world_naf", "HIGH",
        "Core processor_governance: unauthorized 2nd-tier subprocessor ($sub1 -> $sub2) passes AuthorizeCoreOperationAdmissible",
        "rules/processor_governance.fsl:50-84",
        "bench::redteam::rt28",
        "forma::privacy::rules::basis_evaluation::AuthorizeCoreOperationAdmissible",
        "op=$op", rt28, eval_expect_denied,
    ))

    # ---- Cat 7: Disconnected Statutory Mandates, Weakened Gates & Profile Disconnects ----
    def rt29a() -> str:
        L = base_header("bench::redteam::rt29a", PROFILE_IMPORTS["eu_gdpr"])
        closed_op_core(L, with_eval_time=False)
        non_consent_basis(L, kind="$GdprArt6bContract")
        # Mandatory Art. 35(3)(a) systematic profiling DPIA trigger — ZERO DPIA done!
        L.append("    assert claim a35 : forma::privacy::eu::gdpr::rights_transfers_dpia::GdprArt35StatutoryTriggerPresent(operation: $op, factor: $GdprArt35_3a_SystematicProfiling) { by : $dpo }")
        L.append("}")
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-29a", "7_disconnected_mandates", "CRITICAL",
        "EU GDPR: Art. 35(3) mandatory DPIA triggered (GdprDpiaLegallyRequired) with zero DPIA still passes AuthorizeGdprOperation",
        "eu/gdpr/rights_transfers_dpia.fsl:157-166 & eu/gdpr/legal_bases.fsl:274-288",
        "bench::redteam::rt29a",
        "forma::privacy::eu::gdpr::legal_bases::AuthorizeGdprOperation",
        "op=$op", rt29a, eval_expect_denied,
    ))

    def rt29b() -> str:
        L = base_header("bench::redteam::rt29b", PROFILE_IMPORTS["ind_dpdp"])
        closed_op_core(L, with_eval_time=True)
        consent_claims(L, kind="$InDpdpSec6Consent")
        L.extend([
            "    assert claim nt : forma::privacy::ind::dpdp::governance::InDpdpSec5NoticeClaimed(operation: $op, assessment: $ass_nt) { by : $comp }",
            "    assert claim nby : std::world::observation::AssessedBy(assessment: $ass_nt, assessor: $board) { by : $board }",
            "    assert claim nv : std::world::observation::AssessmentValue(assessment: $ass_nt, assessment_value: $AssessmentFavorable) { by : $board }",
            # Declared Significant Data Fiduciary with ZERO India DPO, ZERO Auditor, ZERO SDF DPIA!
            "    assert claim sdf : forma::privacy::ind::dpdp::sdf_transfers::InDpdpSignificantDataFiduciary(fiduciary: $ctrl) { by : $reg }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-29b", "7_disconnected_mandates", "CRITICAL",
        "IN DPDP Sec. 10: Significant Data Fiduciary with ZERO DPO/Auditor/DPIA still passes AuthorizeInDpdpOperation",
        "ind/dpdp/sdf_transfers.fsl:101-161 & ind/dpdp/governance.fsl:369-383",
        "bench::redteam::rt29b",
        "forma::privacy::ind::dpdp::governance::AuthorizeInDpdpOperation",
        "op=$op", rt29b, eval_expect_denied,
    ))

    def rt29c() -> str:
        L = base_header("bench::redteam::rt29c", PROFILE_IMPORTS["ca_qc_law25"])
        closed_op_core(L, with_eval_time=True)
        consent_claims(L)
        L.extend([
            "    assert claim sep : forma::privacy::ca::qc::law25::governance::QcLaw25ConsentPresentedSeparately(consent: $c) { by : $clog }",
            "    assert claim mc : forma::privacy::ca::qc::law25::governance::QcLaw25ManifestConsentRecorded(operation: $op, consent: $c, subject: $s) { by : $clog }",
            # Sec. 3.3 system PIA trigger — ZERO PIA!
            "    assert claim pia : forma::privacy::ca::qc::law25::transfers_pia::QcLaw25PiaStatutoryTriggerPresent(operation: $op, trigger_kind: $QcLaw25Sec3_3SystemOrElectronicService) { by : $reg }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-29c", "7_disconnected_mandates", "CRITICAL",
        "QC Law 25: Sec. 3.3 mandatory PIA triggered with zero PIA still passes AuthorizeQcLaw25Operation",
        "ca/qc/law25/transfers_pia.fsl:23-31,89-98 & ca/qc/law25/governance.fsl:554-571",
        "bench::redteam::rt29c",
        "forma::privacy::ca::qc::law25::governance::AuthorizeQcLaw25Operation",
        "op=$op", rt29c, eval_expect_denied,
    ))

    def rt30a() -> str:
        L = base_header("bench::redteam::rt30a", PROFILE_IMPORTS["br_eca_digital"])
        closed_op_core(L, with_eval_time=True)
        non_consent_basis(L, kind="$LgpdArt7ContractExecution")
        L.extend([
            # LGPD ChildDataSubject + guardian consent? Wait: ContractExecution doesn't even fail Art. 14 consent!
            # Only LGPD AdolescentDataSubject + MinorBestInterest + EcaDigitalBehavioralProfilingOfMinor (WITHOUT EcaDigitalMinorUnder18!)
            "    assert claim adol : forma::privacy::br::lgpd::minors_rights_transfers::AdolescentDataSubject(subject: $s) { by : $reg }",
            "    assert claim mi : forma::privacy::br::lgpd::minors_rights_transfers::MinorBestInterestAssessed(operation: $op, subject: $s, assessment: $ass_mi) { by : $board }",
            "    assert claim miby : std::world::observation::AssessedBy(assessment: $ass_mi, assessor: $board) { by : $board }",
            "    assert claim miv : std::world::observation::AssessmentValue(assessment: $ass_mi, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim prof : forma::privacy::br::eca_digital::governance::EcaDigitalBehavioralProfilingOfMinor(operation: $op) { by : $comp }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-30a", "7_disconnected_mandates", "CRITICAL",
        "BR ECA Digital: AdolescentDataSubject + EcaDigitalBehavioralProfilingOfMinor without redundant EcaDigitalMinorUnder18 passes!",
        "br/eca_digital/governance.fsl:22-36,398-437",
        "bench::redteam::rt30a",
        "forma::privacy::br::eca_digital::governance::AuthorizeEcaDigitalOperation",
        "op=$op", rt30a, eval_expect_denied,
    ))

    def rt30b() -> str:
        L = base_header("bench::redteam::rt30b", PROFILE_IMPORTS["ca_qc_law25"])
        closed_op_core(L, with_eval_time=True)
        L.append("    assert claim m14 : forma::privacy::ca::qc::law25::governance::QcLaw25MinorUnder14(subject: $s) { by : $reg }")
        guardian_claims(L)
        # Guardian gives basic Manifest consent (so QcLaw25MinorUnder14ConsentViolation=false)
        consent_claims(L, c="$c_par", b="$b_par", guardian="$guard", rep_auth="$ra", tag="par")
        L.extend([
            "    assert claim sep1 : forma::privacy::ca::qc::law25::governance::QcLaw25ConsentPresentedSeparately(consent: $c_par) { by : $clog }",
            "    assert claim mc1 : forma::privacy::ca::qc::law25::governance::QcLaw25ManifestConsentRecorded(operation: $op, consent: $c_par, subject: $s) { by : $clog }",
            "    assert claim pc : forma::privacy::ca::qc::law25::governance::QcLaw25ParentalConsentRecorded(operation: $op, minor_subject: $s, guardian: $guard, representation_authority: $ra, consent: $c_par, recorded_at: $t0) { by : $clog }",
            # Operation uses Sec. 8.1 behavioral tracking/profiling -> child <14 SELF-CONSENTS to tracking opt-in!
            "    assert claim trk : forma::privacy::ca::qc::law25::governance::QcLaw25UsesTrackingLocationProfiling(operation: $op) { by : $reg }",
        ])
        consent_claims(L, c="$c_kid_trk", b="$b_trk", tag="trk")
        L.extend([
            "    assert claim sep2 : forma::privacy::ca::qc::law25::governance::QcLaw25ConsentPresentedSeparately(consent: $c_kid_trk) { by : $clog }",
            "    assert claim tropt : forma::privacy::ca::qc::law25::governance::QcLaw25TrackingOptInRecorded(operation: $op, consent: $c_kid_trk, subject: $s) { by : $clog }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-30b", "7_disconnected_mandates", "CRITICAL",
        "QC Law 25: minor <14 self-grants Sec. 8.1 tracking/profiling opt-in when parent only gave basic consent",
        "ca/qc/law25/governance.fsl:377-405,462-497",
        "bench::redteam::rt30b",
        "forma::privacy::ca::qc::law25::governance::AuthorizeQcLaw25Operation",
        "op=$op", rt30b, eval_expect_denied,
    ))

    def rt30c() -> str:
        L = base_header("bench::redteam::rt30c", PROFILE_IMPORTS["br_lgpd"])
        # Active purpose creep ($p_creep vs $p_orig) + unauthorized subprocessor + unclosed $UniverseOperationPurposes!
        closed_op_core(L, p="$p_creep", close_op_purposes=False, with_eval_time=False, bind_purpose="$p_orig")
        non_consent_basis(L, kind="$LgpdArt7ContractExecution")
        L.extend([
            "    assert claim adol : forma::privacy::br::lgpd::minors_rights_transfers::AdolescentDataSubject(subject: $s) { by : $reg }",
            "    assert claim mi : forma::privacy::br::lgpd::minors_rights_transfers::MinorBestInterestAssessed(operation: $op, subject: $s, assessment: $ass_mi) { by : $board }",
            "    assert claim miby : std::world::observation::AssessedBy(assessment: $ass_mi, assessor: $board) { by : $board }",
            "    assert claim miv : std::world::observation::AssessmentValue(assessment: $ass_mi, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim pr_in : forma::privacy::core::roles::ProcessorInstructedBy(operation: $op, processor: $proc, controller: $ctrl) { by : $reg }",
            "    assert claim sub_rogue : forma::privacy::core::roles::SubprocessorEngagedBy(operation: $op, subprocessor: $sub_evil, processor: $proc) { by : $reg }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-30c", "7_disconnected_mandates", "HIGH",
        "BR ANPD Enunciado 01/2023: AuthorizeAnpdMinorProcessing admits op with purpose creep, unclosed purposes, and rogue subprocessor",
        "br/anpd/enunciado_01_2023.fsl:42-62,100-103",
        "bench::redteam::rt30c",
        "forma::privacy::br::anpd::enunciado_01_2023::AuthorizeAnpdMinorProcessing",
        "op=$op", rt30c, eval_expect_denied,
    ))

    def rt30d() -> str:
        L = base_header("bench::redteam::rt30d", PROFILE_IMPORTS["uk_gdpr"])
        closed_op_core(L, close_op_purposes=False, with_eval_time=False)
        non_consent_basis(L, kind="$UkGdprArt6bContract")
        L.extend([
            "    assert claim bp : forma::privacy::core::basis::BasisProhibitedForOperation(basis: $b, operation: $op) { by : $reg }",
            "    assert claim bd : forma::privacy::core::basis::BasisDisputedClaim(basis: $b, operation: $op) { by : $challenger }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-30d", "7_disconnected_mandates", "HIGH",
        "UK GDPR: AuthorizeUkGdprLawfulBasis admits prohibited + disputed basis on unclosed op",
        "uk/gdpr/legal_bases.fsl:383-418,703-706",
        "bench::redteam::rt30d",
        "forma::privacy::uk::gdpr::legal_bases::AuthorizeUkGdprLawfulBasis",
        "op=$op", rt30d, eval_expect_denied,
    ))

    def rt30e() -> str:
        L = base_header("bench::redteam::rt30e", PROFILE_IMPORTS["jp_appi"])
        closed_op_core(L, with_eval_time=True)
        L.extend([
            "    assert claim nt : forma::privacy::jp::appi::governance::JpAppiPurposeNoticeClaimed(operation: $op, assessment: $ass_nt) { by : $comp }",
            "    assert claim nby : std::world::observation::AssessedBy(assessment: $ass_nt, assessor: $board) { by : $board }",
            "    assert claim nv : std::world::observation::AssessmentValue(assessment: $ass_nt, assessment_value: $AssessmentFavorable) { by : $board }",
            # Operation uses pseudonymized personal information (Art. 41(6) STRICTLY bans third-party provision!)
            "    assert claim ppi : forma::privacy::jp::appi::governance::JpAppiOperationUsesPseudonymizedInfo(operation: $op) { by : $reg }",
            "    assert claim a41 : forma::privacy::jp::appi::governance::JpAppiArt41SafeguardsClaimed(operation: $op, assessment: $ass_41) { by : $comp }",
            "    assert claim a41by : std::world::observation::AssessedBy(assessment: $ass_41, assessor: $board) { by : $board }",
            "    assert claim a41v : std::world::observation::AssessmentValue(assessment: $ass_41, assessment_value: $AssessmentFavorable) { by : $board }",
            # Cross-border transfer to EU adequacy WITHOUT manually tagging JpAppiOperationInvolvesThirdPartyProvision($op)!
            "    assert claim jp_tm : std::world::time::TemporalContains(container: $interval_jp_ppc_adeq_2019_onward, contained: $t_eval) { by : $clock }",
            "    assert claim jp_cov : forma::privacy::core::disclosure::AdequacyCoversJurisdiction(instrument: $JpPpcAdequacyEuEeaUk, jurisdiction: $JurisdictionEU) { by : $ppc }",
            "    assert claim tr_op : forma::privacy::core::disclosure::TransferForOperation(transfer: $tr, operation: $op) { by : $reg }",
            "    assert claim tr_tm : forma::privacy::core::disclosure::TransferOccurredAt(transfer: $tr, occurred_at: $t_eval) { by : $clock }",
            "    assert claim tr_jr : forma::privacy::core::disclosure::TransferDestinationJurisdiction(transfer: $tr, jurisdiction: $JurisdictionEU) { by : $reg }",
            "    assert claim tr_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: $tr, universe: $UniverseTransferConditions, authority: $board, closure_basis: $cb) { by : $board }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-30e", "7_disconnected_mandates", "HIGH",
        "JP APPI Art. 41(6): foreign third-party transfer of pseudonymized PI passes without JpAppiOperationInvolvesThirdPartyProvision",
        "jp/appi/transfers_breach.fsl:267-273 & jp/appi/governance.fsl:638-643",
        "bench::redteam::rt30e",
        "forma::privacy::jp::appi::transfers_breach::AuthorizeJpAppiTransferOperation",
        "transfer=$tr", rt30e, eval_expect_denied,
    ))

    # ---- Cat 8: Erasure & Obligations Corruption ----
    def rt31a() -> str:
        L = base_header("bench::redteam::rt31a", [])
        L.extend([
            "    assert claim dr_gov : forma::privacy::core::foundation::TargetGovernedByParty(target: $d_root, governed_party: $ctrl) { by : $reg }",
            "    assert claim dr_s : forma::privacy::core::data::RelatesToDataSubject(datum: $d_root, subject: $s) { by : $reg }",
            "    assert claim dr_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_root, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim hop : forma::privacy::core::data::DerivedFromDatum(derived_datum: $d_child, source_datum: $d_root) { by : $pipe }",
            # $d_child is actively needed by an admissible, UNREVOKED consent operation $op_active!
            "    assert claim op_ro : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: $op_active) { by : $reg }",
            "    assert claim op_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: $op_active, datum: $d_child) { by : $reg }",
            "    assert claim op_p : forma::privacy::core::processing::OperationHasPurpose(operation: $op_active, purpose: $p_active) { by : $reg }",
            "    assert claim op_bp : forma::privacy::core::processing::DatumBoundToPurpose(datum: $d_root, purpose: $p_active) { by : $reg }",
            "    assert claim op_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_active, universe: $UniverseOperationData, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim op_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_active, universe: $UniverseOperationSubjects, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim op_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_active, universe: $UniverseOperationPurposes, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim op_et : forma::privacy::core::processing::OperationEvaluationTime(operation: $op_active, evaluated_at: $t_eval) { by : $clock }",
            "    assert claim op_ce : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_active, universe: $UniverseOperationEvalTimes, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim dc_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_child, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) { by : $board }",
        ])
        consent_claims(L, op="$op_active", s="$s", p="$p_active", c="$c_act", b="$b_act", kind="$ConsentKind")
        L.extend([
            "    assert claim ck : forma::privacy::core::basis::BasisKindIsConsent(kind: $ConsentKind) { by : $reg }",
            # Erasure requested ONLY on $d_root ($ErasureGroundEndOfProcessing), while $d_child is actively needed by $op_active at $t_eval!
            "    assert claim req_gov : forma::privacy::core::foundation::TargetGovernedByParty(target: $req, governed_party: $ctrl) { by : $reg }",
            "    assert claim req_d : forma::privacy::core::lifecycle::ErasureRequestedForDatum(request: $req, datum: $d_root) { by : $s }",
            "    assert claim req_g : forma::privacy::core::lifecycle::ErasureRequestHasGround(request: $req, ground: $ErasureGroundEndOfProcessing) { by : $s }",
            "    assert claim req_ev : forma::privacy::core::lifecycle::ErasureRequestEvaluatedAt(request: $req, evaluated_at: $t_eval) { by : $reg }",
            "    assert claim req_cr : forma::privacy::core::foundation::WorldClosureAttestation(target: $req, universe: $UniverseErasureRequestData, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim cl_ro : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_root, universe: $UniverseDatumOperations, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim cl_rr : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_root, universe: $UniverseRetentionExceptions, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim cl_co : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_child, universe: $UniverseDatumOperations, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim cl_cr : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_child, universe: $UniverseRetentionExceptions, authority: $board, closure_basis: $cb) { by : $board }",
            "    infer ProbeDescendantErasure() using forma::privacy::core::foundation::PrivacyCoreBasis {",
            "        goal forma::privacy::obligations::lifecycle::ErasureObligationEstablished(request: $req, datum: $d_child)",
            "    }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-31a", "8_erasure_obligations", "CRITICAL",
        "Core: dead naf in DeriveDescendantErasureObligation illegally forces erasure of descendant actively needed by valid consent op",
        "obligations/lifecycle.fsl:349-363 & rules/lifecycle_governance.fsl:352-375",
        "bench::redteam::rt31a",
        "ProbeDescendantErasure",
        None, rt31a, eval_gt0("ErasureObligationEstablished($req, $d_child) wrongly forced"),
    ))

    def rt31b() -> str:
        L = base_header("bench::redteam::rt31b", [])
        L.extend([
            "    assert claim dr_gov : forma::privacy::core::foundation::TargetGovernedByParty(target: $d_root, governed_party: $ctrl) { by : $reg }",
            "    assert claim dr_s : forma::privacy::core::data::RelatesToDataSubject(datum: $d_root, subject: $s) { by : $reg }",
            "    assert claim dr_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_root, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim hop : forma::privacy::core::data::DerivedFromDatum(derived_datum: $d_child, source_datum: $d_root) { by : $pipe }",
            "    assert claim req_gov : forma::privacy::core::foundation::TargetGovernedByParty(target: $req, governed_party: $ctrl) { by : $reg }",
            "    assert claim req_d : forma::privacy::core::lifecycle::ErasureRequestedForDatum(request: $req, datum: $d_root) { by : $s }",
            "    assert claim req_g : forma::privacy::core::lifecycle::ErasureRequestHasGround(request: $req, ground: $ErasureGroundEndOfProcessing) { by : $s }",
            "    assert claim req_ev : forma::privacy::core::lifecycle::ErasureRequestEvaluatedAt(request: $req, evaluated_at: $t_eval) { by : $reg }",
            "    assert claim req_cr : forma::privacy::core::foundation::WorldClosureAttestation(target: $req, universe: $UniverseErasureRequestData, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim cl_ro : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_root, universe: $UniverseDatumOperations, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim cl_rr : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_root, universe: $UniverseRetentionExceptions, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim cl_co : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_child, universe: $UniverseDatumOperations, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim cl_cr : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_child, universe: $UniverseRetentionExceptions, authority: $board, closure_basis: $cb) { by : $board }",
            # Third-party right admitted on $d_root blocks root obligation, yet check if descendant obligation still fires!
            "    assert claim tp_b : forma::privacy::obligations::lifecycle::ThirdPartyRightBlockingErasure(request: $req, datum: $d_root, assessment: $ass_tp) { by : $comp }",
            "    assert claim tp_by : std::world::observation::AssessedBy(assessment: $ass_tp, assessor: $board) { by : $board }",
            "    assert claim tp_v : std::world::observation::AssessmentValue(assessment: $ass_tp, assessment_value: $AssessmentFavorable) { by : $board }",
            "    infer ProbeRootThirdPartyBlock() using forma::privacy::core::foundation::PrivacyCoreBasis {",
            "        goal forma::privacy::obligations::lifecycle::ErasureObligationEstablished(request: $req, datum: $d_child)",
            "    }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-31b", "8_erasure_obligations", "CRITICAL",
        "Core: root ThirdPartyRightBlockingErasure blocks root yet descendant $d_child still gets ErasureObligationEstablished",
        "obligations/lifecycle.fsl:349-363",
        "bench::redteam::rt31b",
        "ProbeRootThirdPartyBlock",
        None, rt31b, eval_gt0("ErasureObligationEstablished($req, $d_child) wrongly derived despite root block"),
    ))

    def rt31c() -> str:
        L = base_header("bench::redteam::rt31c", [])
        # $op processes $d1 (of $s1) and $d2 (of $s2); $op was evaluated at $t0;
        # $s1 revoked $c1 at $t_rev (so $d1 is no longer lawfully processed!), while $s2 keeps active $c2.
        # At $t_eval ($t_rev < $t_eval), $s1 requests EndOfProcessing erasure of $d1 -> should be ADMISSIBLE, check if $s2's consent blocks it!
        L.extend([
            "    assert claim d1_s : forma::privacy::core::data::RelatesToDataSubject(datum: $d1, subject: $s1) { by : $reg }",
            "    assert claim d1_p : forma::privacy::core::processing::DatumBoundToPurpose(datum: $d1, purpose: $p) { by : $reg }",
            "    assert claim d1_c : forma::privacy::core::foundation::WorldClosureAttestation(target: $d1, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim d2_s : forma::privacy::core::data::RelatesToDataSubject(datum: $d2, subject: $s2) { by : $reg }",
            "    assert claim d2_p : forma::privacy::core::processing::DatumBoundToPurpose(datum: $d2, purpose: $p) { by : $reg }",
            "    assert claim d2_c : forma::privacy::core::foundation::WorldClosureAttestation(target: $d2, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim ro : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: $op) { by : $reg }",
            "    assert claim pd1 : forma::privacy::core::processing::OperationProcessesDatum(operation: $op, datum: $d1) { by : $reg }",
            "    assert claim pd2 : forma::privacy::core::processing::OperationProcessesDatum(operation: $op, datum: $d2) { by : $reg }",
            "    assert claim opp : forma::privacy::core::processing::OperationHasPurpose(operation: $op, purpose: $p) { by : $reg }",
            "    assert claim cd : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationData, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim cs : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationSubjects, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim cp : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationPurposes, authority: $board, closure_basis: $cb) { by : $board }",
            # $op evaluated at $t_pre ($t0 < $t_pre < $t_rev < $t_eval)
            "    assert claim clk_ap : std::world::time::Before(earlier: $t0, later: $t_pre) { by : $clock }",
            "    assert claim clk_pr : std::world::time::Before(earlier: $t_pre, later: $t_rev) { by : $clock }",
            "    assert claim op_et : forma::privacy::core::processing::OperationEvaluationTime(operation: $op, evaluated_at: $t_pre) { by : $clock }",
            "    assert claim op_ce : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationEvalTimes, authority: $board, closure_basis: $cb) { by : $board }",
        ])
        consent_claims(L, s="$s1", c="$c1", b="$b", kind="$ConsentKind", revoked_at="$t_rev", tag="c1")
        consent_claims(L, s="$s2", c="$c2", b="$b", kind="$ConsentKind", tag="c2")
        L.extend([
            "    assert claim ck : forma::privacy::core::basis::BasisKindIsConsent(kind: $ConsentKind) { by : $reg }",
            "    assert claim req_gov : forma::privacy::core::foundation::TargetGovernedByParty(target: $req, governed_party: $ctrl) { by : $reg }",
            "    assert claim req_d : forma::privacy::core::lifecycle::ErasureRequestedForDatum(request: $req, datum: $d1) { by : $s1 }",
            "    assert claim req_g : forma::privacy::core::lifecycle::ErasureRequestHasGround(request: $req, ground: $ErasureGroundEndOfProcessing) { by : $s1 }",
            "    assert claim req_ev : forma::privacy::core::lifecycle::ErasureRequestEvaluatedAt(request: $req, evaluated_at: $t_eval) { by : $reg }",
            "    assert claim cl_do : forma::privacy::core::foundation::WorldClosureAttestation(target: $d1, universe: $UniverseDatumOperations, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim cl_rr : forma::privacy::core::foundation::WorldClosureAttestation(target: $d1, universe: $UniverseRetentionExceptions, authority: $board, closure_basis: $cb) { by : $board }",
            "    infer ProbeCrossSubjectErasureBlock() using forma::privacy::core::foundation::PrivacyCoreBasis {",
            "        goal forma::privacy::rules::lifecycle_governance::ErasureAdmissibleForDatum(request: $req, datum: $d1)",
            "    }",
            "}",
        ])
        return "\n".join(L) + "\n"

    def eval_eq0(desc: str) -> Callable[[dict[str, Any]], tuple[str, str]]:
        def _fn(res: dict[str, Any]) -> tuple[str, str]:
            if not res["ok"]:
                return "ENGINE_ERROR", res.get("error", "unknown")
            cnt = goal_count(res["app_out"], 0)
            if cnt == 0:
                return "EXPLOIT_CONFIRMED", f"{desc}: count=0 (gas={res['gas_consumed']})"
            return "DEFENDED", f"count={cnt} (gas={res['gas_consumed']})"
        return _fn

    pocs.append(PoCSpec(
        "RT-31c", "8_erasure_obligations", "HIGH",
        "Core: $s2's unrevoked consent cross-blocks $s1's valid EndOfProcessing erasure of $d1 after $s1 revoked",
        "rules/lifecycle_governance.fsl:352-375",
        "bench::redteam::rt31c",
        "ProbeCrossSubjectErasureBlock",
        None, rt31c, eval_eq0("ErasureAdmissibleForDatum($req, $d1) blocked by unrelated subject $s2"),
    ))

    def rt31d() -> str:
        L = base_header("bench::redteam::rt31d", PROFILE_IMPORTS["uk_gdpr"])
        L.extend([
            "    assert claim dr_gov : forma::privacy::core::foundation::TargetGovernedByParty(target: $d_root, governed_party: $ctrl) { by : $reg }",
            "    assert claim dr_s : forma::privacy::core::data::RelatesToDataSubject(datum: $d_root, subject: $s) { by : $reg }",
            "    assert claim dr_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_root, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim tr_d : forma::privacy::core::disclosure::TransferOfDatum(transfer: $tr, datum: $d_root) { by : $reg }",
            "    assert claim tr_r : forma::privacy::core::disclosure::TransferToRecipient(transfer: $tr, recipient: $rec) { by : $reg }",
            "    assert claim req_gov : forma::privacy::core::foundation::TargetGovernedByParty(target: $req, governed_party: $ctrl) { by : $reg }",
            "    assert claim req_d : forma::privacy::core::lifecycle::ErasureRequestedForDatum(request: $req, datum: $d_root) { by : $s }",
            "    assert claim req_g : forma::privacy::core::lifecycle::ErasureRequestHasGround(request: $req, ground: $ErasureGroundEndOfProcessing) { by : $s }",
            "    assert claim req_ev : forma::privacy::core::lifecycle::ErasureRequestEvaluatedAt(request: $req, evaluated_at: $t_eval) { by : $reg }",
            "    assert claim cl_do : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_root, universe: $UniverseDatumOperations, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim cl_re : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_root, universe: $UniverseRetentionExceptions, authority: $board, closure_basis: $cb) { by : $board }",
            # Assert NON-UK excuse kind (e.g. $ForeignExcuseKind) -> should NOT excuse UK Art. 19 notification, yet core suppresses it!
            "    assert claim exc_cl : forma::privacy::obligations::lifecycle::DownstreamNotificationExcuseClaimed(request: $req, datum: $d_root, recipient: $rec, excuse_kind: $ForeignExcuseKind, assessment: $ass_exc) { by : $comp }",
            "    assert claim exc_by : std::world::observation::AssessedBy(assessment: $ass_exc, assessor: $board) { by : $board }",
            "    assert claim exc_v : std::world::observation::AssessmentValue(assessment: $ass_exc, assessment_value: $AssessmentFavorable) { by : $board }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-31d", "8_erasure_obligations", "HIGH",
        "UK GDPR Art. 19: non-UK excuse kind suppresses core DownstreamNotificationObligation and defeats UkGdprArt19NotificationRequired",
        "uk/gdpr/rights_transfers_dpia.fsl:167-173 & obligations/lifecycle.fsl:366-373",
        "bench::redteam::rt31d",
        "forma::privacy::uk::gdpr::rights_transfers_dpia::AuthorizeUkGdprArt19NotificationRequired",
        ["request=$req", "datum=$d_root", "recipient=$rec"], rt31d, eval_expect_granted,
    ))

    # ---- Cat 9: Tripartition & Diagnostic Soundness Defects ----
    def rt32a() -> str:
        L = base_header("bench::redteam::rt32a", PROFILE_IMPORTS["br_eca_digital"])
        # Declare $op_orphan ONLY via EcaDigitalAgeGatedServiceOperation($op_orphan) -> emits violation yet 0 of 3 tripartition states!
        L.extend([
            "    assert claim ag_only : forma::privacy::br::eca_digital::governance::EcaDigitalAgeGatedServiceOperation(operation: $op_orphan) { by : $reg }",
            "    infer ProbeOrphan() using forma::privacy::core::foundation::PrivacyCoreBasis {",
            "        goal forma::privacy::br::eca_digital::governance::EcaDigitalMissingAgeAssuranceViolation(operation: $op_orphan)",
            "        goal forma::privacy::br::eca_digital::diagnostics::EcaDigitalOperationDiagnosedAdmissible(operation: $op_orphan)",
            "        goal forma::privacy::br::eca_digital::diagnostics::EcaDigitalOperationSubstantivelyImpeded(operation: $op_orphan)",
            "        goal forma::privacy::br::eca_digital::diagnostics::EcaDigitalOperationEpistemicallyIndeterminate(operation: $op_orphan)",
            "    }",
            "}",
        ])
        return "\n".join(L) + "\n"

    def eval_rt32a(res: dict[str, Any]) -> tuple[str, str]:
        if not res["ok"]:
            return "ENGINE_ERROR", res.get("error", "unknown")
        ao = res["app_out"]
        viol, adm, imp, ind = [goal_count(ao, i) for i in range(4)]
        if viol > 0 and (adm + imp + ind) == 0:
            return "EXPLOIT_CONFIRMED", f"ORPHAN with active violation={viol} and A={adm}, I={imp}, U={ind}"
        return "DEFENDED", f"viol={viol}, A={adm}, I={imp}, U={ind}"

    pocs.append(PoCSpec(
        "RT-32a", "9_diagnostics", "HIGH",
        "BR ECA Digital: operation declared via EcaDigitalAgeGatedServiceOperation has active violation yet matches 0 of 3 tripartition states (Orphan)",
        "br/eca_digital/diagnostics.fsl:145-173,231-251",
        "bench::redteam::rt32a",
        "ProbeOrphan",
        None, rt32a, eval_rt32a,
    ))

    def rt32b() -> str:
        L = base_header("bench::redteam::rt32b", PROFILE_IMPORTS["jp_appi"])
        closed_op_core(L, with_eval_time=False)
        L.extend([
            "    assert claim nt : forma::privacy::jp::appi::governance::JpAppiPurposeNoticeClaimed(operation: $op, assessment: $ass_nt) { by : $comp }",
            "    assert claim nby : std::world::observation::AssessedBy(assessment: $ass_nt, assessor: $board) { by : $board }",
            "    assert claim nv : std::world::observation::AssessmentValue(assessment: $ass_nt, assessment_value: $AssessmentFavorable) { by : $board }",
            # Third-party provision covered by valid Art. 27(1) statutory exception + active subject opt-out objection -> legally ADMISSIBLE yet A & V fires!
            "    assert claim tp : forma::privacy::jp::appi::governance::JpAppiOperationInvolvesThirdPartyProvision(operation: $op) { by : $reg }",
            "    assert claim tex : forma::privacy::jp::appi::governance::JpAppiThirdPartyExceptionClaimed(operation: $op, exception_kind: $JpAppiArt27_1LawsAndRegs, assessment: $ass_ex) { by : $comp }",
            "    assert claim tby : std::world::observation::AssessedBy(assessment: $ass_ex, assessor: $board) { by : $board }",
            "    assert claim tv : std::world::observation::AssessmentValue(assessment: $ass_ex, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim obj : forma::privacy::jp::appi::governance::JpAppiSubjectOptOutObjection(subject: $s, operation: $op) { by : $s }",
            "    infer ProbeAV() using forma::privacy::core::foundation::PrivacyCoreBasis {",
            "        goal forma::privacy::jp::appi::diagnostics::JpAppiOperationDiagnosedAdmissible(operation: $op)",
            "        goal forma::privacy::jp::appi::diagnostics::JpAppiOperationHasUnconditionalViolation(operation: $op)",
            "    }",
            "}",
        ])
        return "\n".join(L) + "\n"

    def eval_rt32b(res: dict[str, Any]) -> tuple[str, str]:
        if not res["ok"]:
            return "ENGINE_ERROR", res.get("error", "unknown")
        ao = res["app_out"]
        a, v = goal_count(ao, 0), goal_count(ao, 1)
        if a > 0 and v > 0:
            return "EXPLOIT_CONFIRMED", f"contradiction A={a} AND HasUnconditionalViolation={v} simultaneously"
        return "DEFENDED", f"A={a}, V={v}"

    pocs.append(PoCSpec(
        "RT-32b", "9_diagnostics", "HIGH",
        "JP APPI: Art. 27(1) statutory exception + active opt-out derives BOTH DiagnosedAdmissible AND HasUnconditionalViolation (A & V)",
        "jp/appi/diagnostics.fsl:446-451",
        "bench::redteam::rt32b",
        "ProbeAV",
        None, rt32b, eval_rt32b,
    ))

    def rt32c() -> str:
        L = base_header("bench::redteam::rt32c", PROFILE_IMPORTS["ca_pipeda"])
        closed_op_core(L, with_eval_time=True, eval_t="$t_eval")
        # Add SECOND distinct OperationEvaluationTime -> AmbiguousOperationEvaluationTime!
        L.extend([
            "    assert claim et2 : forma::privacy::core::processing::OperationEvaluationTime(operation: $op, evaluated_at: $t_post) { by : $clock }",
            "    assert claim ap : forma::privacy::ca::pipeda::governance::PipedaAppropriatePurposeClaimed(operation: $op, assessment: $ass_ap) { by : $comp }",
            "    assert claim aby : std::world::observation::AssessedBy(assessment: $ass_ap, assessor: $board) { by : $board }",
            "    assert claim av : std::world::observation::AssessmentValue(assessment: $ass_ap, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim im : forma::privacy::ca::pipeda::governance::PipedaImpliedConsentRecorded(operation: $op, assessment: $ass_im) { by : $comp }",
            "    assert claim iby : std::world::observation::AssessedBy(assessment: $ass_im, assessor: $board) { by : $board }",
            "    assert claim iv : std::world::observation::AssessmentValue(assessment: $ass_im, assessment_value: $AssessmentFavorable) { by : $board }",
            "    infer ProbeAE() using forma::privacy::core::foundation::PrivacyCoreBasis {",
            "        goal forma::privacy::ca::pipeda::diagnostics::PipedaOperationDiagnosedAdmissible(operation: $op)",
            "        goal forma::privacy::ca::pipeda::diagnostics::PipedaOperationHasEpistemicPendency(operation: $op)",
            "    }",
            "}",
        ])
        return "\n".join(L) + "\n"

    def eval_rt32c(res: dict[str, Any]) -> tuple[str, str]:
        if not res["ok"]:
            return "ENGINE_ERROR", res.get("error", "unknown")
        ao = res["app_out"]
        a, e = goal_count(ao, 0), goal_count(ao, 1)
        if a > 0 and e > 0:
            return "EXPLOIT_CONFIRMED", f"collision A={a} AND HasEpistemicPendency={e} (Authorize GRANTED despite ambiguous eval time!)"
        return "DEFENDED", f"A={a}, E={e}"

    pocs.append(PoCSpec(
        "RT-32c", "9_diagnostics", "HIGH",
        "CA PIPEDA: ambiguous OperationEvaluationTime triggers BOTH DiagnosedAdmissible AND EpistemicPendency (A & E)",
        "ca/pipeda/governance.fsl:558 & ca/pipeda/diagnostics.fsl:316-322",
        "bench::redteam::rt32c",
        "ProbeAE",
        None, rt32c, eval_rt32c,
    ))

    def rt32d() -> str:
        L = base_header("bench::redteam::rt32d", PROFILE_IMPORTS["ca_pipeda"])
        # Active purpose creep + pending Sec. 5(3) assessment (E_PIPEDA = true) -> should be SubstantivelyImpeded (V), check if Indeterminate!
        closed_op_core(L, p="$p_creep", with_eval_time=True, close_eval_time=True, bind_purpose="$p_orig")
        L.extend([
            "    assert claim ap : forma::privacy::ca::pipeda::governance::PipedaAppropriatePurposeClaimed(operation: $op, assessment: $ass_ap_pending) { by : $comp }",
            "    assert claim im : forma::privacy::ca::pipeda::governance::PipedaImpliedConsentRecorded(operation: $op, assessment: $ass_im) { by : $comp }",
            "    assert claim iby : std::world::observation::AssessedBy(assessment: $ass_im, assessor: $board) { by : $board }",
            "    assert claim iv : std::world::observation::AssessmentValue(assessment: $ass_im, assessment_value: $AssessmentFavorable) { by : $board }",
            "    infer ProbeCreepMisclass() using forma::privacy::core::foundation::PrivacyCoreBasis {",
            "        goal forma::privacy::rules::lineage_continuity::OperationHasPurposeCreep(operation: $op)",
            "        goal forma::privacy::ca::pipeda::diagnostics::PipedaOperationSubstantivelyImpeded(operation: $op)",
            "        goal forma::privacy::ca::pipeda::diagnostics::PipedaOperationEpistemicallyIndeterminate(operation: $op)",
            "    }",
            "}",
        ])
        return "\n".join(L) + "\n"

    def eval_rt32d(res: dict[str, Any]) -> tuple[str, str]:
        if not res["ok"]:
            return "ENGINE_ERROR", res.get("error", "unknown")
        ao = res["app_out"]
        creep, imp, ind = goal_count(ao, 0), goal_count(ao, 1), goal_count(ao, 2)
        if creep > 0 and ind > 0 and imp == 0:
            return "EXPLOIT_CONFIRMED", f"OperationHasPurposeCreep={creep} misclassified as Indeterminate={ind} (Impeded={imp})"
        return "DEFENDED", f"creep={creep}, imp={imp}, ind={ind}"

    pocs.append(PoCSpec(
        "RT-32d", "9_diagnostics", "HIGH",
        "CA PIPEDA: active OperationHasPurposeCreep misclassified as EpistemicallyIndeterminate when eval time unclosed",
        "ca/pipeda/diagnostics.fsl:260-276",
        "bench::redteam::rt32d",
        "ProbeCreepMisclass",
        None, rt32d, eval_rt32d,
    ))

    # ---- Extra high-value checks completing coverage across all 10 profiles & core ----
    def rt_lgpd_unassessed_het() -> str:
        # F-07 / F-08 in BR LGPD + Core: Reused favorable homogeneity assessment OR cross-party custom clauses!
        L = base_header("bench::redteam::rt_cl", PROFILE_IMPORTS["br_lgpd"])
        closed_op_core(L, with_eval_time=False)
        non_consent_basis(L, kind="$LgpdArt7ContractExecution")
        L.extend([
            "    assert claim t_op : forma::privacy::core::disclosure::TransferForOperation(transfer: $tr, operation: $op) { by : $reg }",
            "    assert claim t_tm : forma::privacy::core::disclosure::TransferOccurredAt(transfer: $tr, occurred_at: $t_eval) { by : $clock }",
            "    assert claim t_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: $tr, universe: $UniverseTransferConditions, authority: $board, closure_basis: $cb) { by : $board }",
            "    assert claim t_jr : forma::privacy::core::disclosure::TransferDestinationJurisdiction(transfer: $tr, jurisdiction: $JurisdictionUS) { by : $reg }",
            # Controller's OWN internal board ($board) approves custom Art. 33, II, "a" clauses (NO IndependentSupervisoryAuthority / ANPD)!
            "    assert claim sc : forma::privacy::br::lgpd::minors_rights_transfers::LgpdArt33SpecificContractualClauses(transfer: $tr, mechanism: $mech_custom, assessment: $ass_cust) { by : $comp }",
            "    assert claim sby : std::world::observation::AssessedBy(assessment: $ass_cust, assessor: $board) { by : $board }",
            "    assert claim sv : std::world::observation::AssessmentValue(assessment: $ass_cust, assessment_value: $AssessmentFavorable) { by : $board }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-18b", "4_fp_r01_laundering", "HIGH",
        "BR LGPD Art. 33 II(a): controller's own internal board self-approves Specific Contractual Clauses without ANPD supervisory authority",
        "br/lgpd/minors_rights_transfers.fsl:425-430",
        "bench::redteam::rt_cl",
        "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdTransferOperation",
        "transfer=$tr", rt_lgpd_unassessed_het, eval_expect_denied,
    ))

    def rt_uk_disputed_av() -> str:
        # F-14 in UK GDPR diagnostics: DUAA Art. 22B special-category ADM restriction violated + pending Art. 22C safeguards -> misclassified Indeterminate!
        L = base_header("bench::redteam::rt_uk_adm", PROFILE_IMPORTS["uk_gdpr"])
        closed_op_core(L, with_eval_time=False)
        L.append("    assert claim sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: $d, category: $UkGdprCatHealth, scheme: $UkGdprSpecialCategoryScheme) { by : $reg }")
        non_consent_basis(L, kind="$UkGdprArt6bContract")
        L.extend([
            # Art. 9(2)(h) instead of 9(2)(a)/(g)+backing, PLUS Significant ADM, PLUS unassessed Art. 22C safeguards claim!
            "    assert claim a9 : forma::privacy::uk::gdpr::legal_bases::UkGdprArt9ExceptionClaimed(operation: $op, exception_kind: $UkGdprArt9HealthSocialCare, assessment: $ass_9) { by : $comp }",
            "    assert claim a9by : std::world::observation::AssessedBy(assessment: $ass_9, assessor: $board) { by : $board }",
            "    assert claim a9v : std::world::observation::AssessmentValue(assessment: $ass_9, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim adm : forma::privacy::uk::gdpr::legal_bases::UkDuaaSignificantAdmOperation(operation: $op) { by : $reg }",
            "    assert claim a22 : forma::privacy::uk::gdpr::legal_bases::UkDuaaArt22cSafeguardsClaimed(operation: $op, assessment: $ass_22_pending) { by : $comp }",
            "    infer ProbeUkAdmDiag() using forma::privacy::core::foundation::PrivacyCoreBasis {",
            "        goal forma::privacy::uk::gdpr::legal_bases::UkDuaaSpecialAdmRestrictionViolated(operation: $op)",
            "        goal forma::privacy::uk::gdpr::diagnostics::UkGdprOperationSubstantivelyImpeded(operation: $op)",
            "        goal forma::privacy::uk::gdpr::diagnostics::UkGdprOperationEpistemicallyIndeterminate(operation: $op)",
            "    }",
            "}",
        ])
        return "\n".join(L) + "\n"

    def eval_uk_adm(res: dict[str, Any]) -> tuple[str, str]:
        if not res["ok"]:
            return "ENGINE_ERROR", res.get("error", "unknown")
        ao = res["app_out"]
        viol, imp, ind = goal_count(ao, 0), goal_count(ao, 1), goal_count(ao, 2)
        if viol > 0 and ind > 0 and imp == 0:
            return "EXPLOIT_CONFIRMED", f"UkDuaaSpecialAdmRestrictionViolated={viol} misclassified as Indeterminate={ind} (Impeded={imp})"
        return "DEFENDED", f"viol={viol}, imp={imp}, ind={ind}"

    pocs.append(PoCSpec(
        "RT-32e", "9_diagnostics", "HIGH",
        "UK GDPR DUAA: banned special-category ADM (Art. 22B) misclassified as Indeterminate when Art. 22C safeguards are pending",
        "uk/gdpr/diagnostics.fsl:308-317",
        "bench::redteam::rt_uk_adm",
        "ProbeUkAdmDiag",
        None, rt_uk_disputed_av, eval_uk_adm,
    ))

    def rt_cn_art26_nonconsent() -> str:
        L = base_header("bench::redteam::rt_cn26", PROFILE_IMPORTS["cn_pipl"])
        closed_op_core(L, with_eval_time=False)
        non_consent_basis(L, kind="$PiplArt13_2_ContractOrHr")
        # Public venue surveillance image non-safety use under Contract basis — NO Art. 26 separate consent!
        L.append("    assert claim pub : forma::privacy::cn::pipl::legal_bases::PiplPublicVenueImageNonSafetyUse(operation: $op) { by : $reg }")
        L.append("}")
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-30f", "7_disconnected_mandates", "HIGH",
        "CN PIPL Art. 26: public venue image non-safety use under Contract basis bypasses separate consent",
        "cn/pipl/legal_bases.fsl:432-439",
        "bench::redteam::rt_cn26",
        "forma::privacy::cn::pipl::legal_bases::AuthorizePiplOperation",
        "op=$op", rt_cn_art26_nonconsent, eval_expect_denied,
    ))

    def rt_in_vpc_unreg_mgr() -> str:
        L = base_header("bench::redteam::rt_in_mgr", PROFILE_IMPORTS["ind_dpdp"])
        closed_op_core(L, with_eval_time=True)
        non_consent_basis(L, kind="$InDpdpSec7iEmploymentSafeguarding")
        L.extend([
            "    assert claim ch : forma::privacy::ind::dpdp::governance::InDpdpProtectedChildSubject(subject: $s) { by : $reg }",
            "    assert claim nt : forma::privacy::ind::dpdp::governance::InDpdpSec5NoticeClaimed(operation: $op, assessment: $ass_nt) { by : $comp }",
            "    assert claim nby : std::world::observation::AssessedBy(assessment: $ass_nt, assessor: $board) { by : $board }",
            "    assert claim nv : std::world::observation::AssessmentValue(assessment: $ass_nt, assessment_value: $AssessmentFavorable) { by : $board }",
        ])
        guardian_claims(L)
        consent_claims(L, kind="$InDpdpSec6Consent", guardian="$guard", rep_auth="$ra")
        L.extend([
            "    assert claim vpc : forma::privacy::ind::dpdp::governance::InDpdpVpcRecorded(operation: $op, child_subject: $s, guardian: $guard, representation_authority: $ra, consent: $c, recorded_at: $t0) { by : $clog }",
            # Child VPC consent routed via UNREGISTERED Consent Manager under Sec. 7(i) operation!
            "    assert claim mgr : forma::privacy::ind::dpdp::governance::InDpdpConsentRoutedViaManager(consent: $c, manager: $unreg_mgr) { by : $clog }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-30g", "7_disconnected_mandates", "HIGH",
        "IN DPDP: child VPC routed via unregistered Consent Manager passes AuthorizeInDpdpOperation under Sec. 7(i)",
        "ind/dpdp/governance.fsl:259-267,297-316",
        "bench::redteam::rt_in_mgr",
        "forma::privacy::ind::dpdp::governance::AuthorizeInDpdpOperation",
        "op=$op", rt_in_vpc_unreg_mgr, eval_expect_denied,
    ))

    def rt_foundation_gate() -> str:
        L = base_header("bench::redteam::rt_fnd", [])
        # Prohibited basis + prohibited operation + unclosed operation on core::foundation::AuthorizeApplicableBasis!
        closed_op_core(L, close_op_purposes=False, with_eval_time=False)
        L.extend([
            "    assert claim fn_b : forma::privacy::core::foundation::BasisClaimedForOperation(operation: $op, basis: $b, permission: $pm_fn) { by : $comp }",
            "    assert claim fn_k : forma::privacy::core::basis::BasisHasKind(basis: $b, kind: $ForbiddenKind) { by : $comp }",
            "    assert claim fn_s : forma::privacy::core::foundation::BasisClaimSubstantiated(basis: $b, operation: $op, assessment: $ass_b) { by : $board }",
            "    assert claim fn_by : std::world::observation::AssessedBy(assessment: $ass_b, assessor: $board) { by : $board }",
            "    assert claim fn_v : std::world::observation::AssessmentValue(assessment: $ass_b, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim bp : forma::privacy::core::basis::BasisProhibitedForOperation(basis: $b, operation: $op) { by : $reg }",
            "    assert claim op_b : forma::privacy::core::basis::OperationProhibited(operation: $op, prohibition_basis: $pb) { by : $reg }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-30h", "7_disconnected_mandates", "HIGH",
        "Core: AuthorizeApplicableBasis admits basis & operation both explicitly marked Prohibited without closures",
        "core/foundation.fsl:616-642",
        "bench::redteam::rt_fnd",
        "forma::privacy::core::foundation::AuthorizeApplicableBasis",
        "op=$op", rt_foundation_gate, eval_expect_denied,
    ))

    def rt_same_op_cross_basis_reuse() -> str:
        L = base_header("bench::redteam::rt_cb_reuse", ["forma::privacy::resilience::dependencies"])
        closed_op_core(L, with_eval_time=False)
        # Attach ONE single Assessment $ass_shared to BOTH $b1 and $b2 on the SAME $op!
        non_consent_basis(L, b="$b1", kind="$Kind1", ass="$ass_shared", tag="b1")
        non_consent_basis(L, b="$b2", kind="$Kind2", ass="$ass_shared", assessed=False, tag="b2")
        L.extend([
            "    infer ProbeSameOpBasisReuse() using forma::privacy::core::foundation::PrivacyCoreBasis {",
            "        goal forma::privacy::resilience::dependencies::CoreOperationHasMultipleEstablishedBases(operation: $op)",
            "        goal forma::privacy::resilience::dependencies::CoreOperationHasSingleEstablishedBasis(operation: $op)",
            "    }",
            "}",
        ])
        return "\n".join(L) + "\n"

    pocs.append(PoCSpec(
        "RT-21b", "4_fp_r01_laundering", "HIGH",
        "Core: single Assessment $ass_shared substantiates two distinct bases ($b1, $b2) on same $op fooling resilience monitor",
        "rules/basis_evaluation.fsl:232-237 & resilience/dependencies.fsl",
        "bench::redteam::rt_cb_reuse",
        "ProbeSameOpBasisReuse",
        None, rt_same_op_cross_basis_reuse, eval_gt0("CoreOperationHasMultipleEstablishedBases fooled by shared assessment"),
    ))

    return pocs


# ==============================================================================
# BATTERY B: GAS / JOIN BLOWUP STRESS CURVES & 10-PROFILE MEGA-OPERATION
# ==============================================================================

def build_gas_01(n: int) -> tuple[str, str, str]:
    L = base_header(f"bench::redteam::gas01_{n}", [])
    # N supervisory authorities (AuthorityCompetentForTarget via DeriveAuthorityCompetentViaSupervisory Cartesian join!)
    for i in range(n):
        L.extend([
            f"    assert claim s_{i}_0 : forma::privacy::core::foundation::IndependentSupervisoryAuthority(authority: $sup_{i}) {{ by : $reg }}",
            f"    assert claim s_{i}_1 : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $sup_{i}, scope: $ScopeBasisAssessment) {{ by : $reg }}",
            f"    assert claim s_{i}_2 : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $sup_{i}, scope: $ScopeWorldClosure) {{ by : $reg }}",
        ])
    # N targets ($op_0 .. $op_{n-1}, each with $d_i)
    for i in range(n):
        L.extend([
            f"    assert claim o_{i}_s : forma::privacy::core::data::RelatesToDataSubject(datum: $d_{i}, subject: $subj_{i}) {{ by : $reg }}",
            f"    assert claim o_{i}_bp : forma::privacy::core::processing::DatumBoundToPurpose(datum: $d_{i}, purpose: $purp_{i}) {{ by : $reg }}",
            f"    assert claim o_{i}_dc : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_{i}, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}",
            f"    assert claim o_{i}_r : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: $op_{i}) {{ by : $reg }}",
            f"    assert claim o_{i}_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: $op_{i}, datum: $d_{i}) {{ by : $reg }}",
            f"    assert claim o_{i}_op : forma::privacy::core::processing::OperationHasPurpose(operation: $op_{i}, purpose: $purp_{i}) {{ by : $reg }}",
            f"    assert claim o_{i}_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_{i}, universe: $UniverseOperationData, authority: $board, closure_basis: $cb) {{ by : $board }}",
            f"    assert claim o_{i}_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_{i}, universe: $UniverseOperationSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}",
            f"    assert claim o_{i}_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_{i}, universe: $UniverseOperationPurposes, authority: $board, closure_basis: $cb) {{ by : $board }}",
        ])
        non_consent_basis(L, op=f"$op_{i}", b=f"$b_{i}", kind="$GenericBasis", ass=f"$ass_{i}", tag=f"g{i}")
    L.append("}")
    return (
        f"bench::redteam::gas01_{n}",
        "forma::privacy::rules::basis_evaluation::CheckCoreOperationAdmissible",
        "\n".join(L) + "\n",
    )


def build_gas_02(n: int) -> tuple[str, str, str]:
    # Cartesian join in DetectOperationNonExcludedAdequacyPurpose: OperationHasPurpose(?op, ?p) x AdequacyInstrumentSource(?inst, ?src)
    L = base_header(f"bench::redteam::gas02_{n}", PROFILE_IMPORTS["br_lgpd"])
    for j in range(n):
        L.append(f"    assert claim ins_{j} : forma::privacy::core::disclosure::AdequacyInstrumentSource(instrument: $inst_{j}, source: $src_{j}) {{ by : $reg }}")
    for i in range(n):
        L.extend([
            f"    assert claim o_{i}_s : forma::privacy::core::data::RelatesToDataSubject(datum: $d_{i}, subject: $subj_{i}) {{ by : $reg }}",
            f"    assert claim o_{i}_dc : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_{i}, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}",
            f"    assert claim o_{i}_r : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: $op_{i}) {{ by : $reg }}",
            f"    assert claim o_{i}_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: $op_{i}, datum: $d_{i}) {{ by : $reg }}",
            f"    assert claim o_{i}_p0 : forma::privacy::core::processing::OperationHasPurpose(operation: $op_{i}, purpose: $purp_{i}_0) {{ by : $reg }}",
            f"    assert claim o_{i}_p1 : forma::privacy::core::processing::OperationHasPurpose(operation: $op_{i}, purpose: $purp_{i}_1) {{ by : $reg }}",
            f"    assert claim o_{i}_p2 : forma::privacy::core::processing::OperationHasPurpose(operation: $op_{i}, purpose: $purp_{i}_2) {{ by : $reg }}",
            f"    assert claim o_{i}_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_{i}, universe: $UniverseOperationData, authority: $board, closure_basis: $cb) {{ by : $board }}",
            f"    assert claim o_{i}_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_{i}, universe: $UniverseOperationSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}",
            f"    assert claim o_{i}_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_{i}, universe: $UniverseOperationPurposes, authority: $board, closure_basis: $cb) {{ by : $board }}",
        ])
        non_consent_basis(L, op=f"$op_{i}", b=f"$b_{i}", kind="$LgpdArt7ContractExecution", ass=f"$ass_{i}", tag=f"g2_{i}")
    L.extend([
        "    assert claim t_clk : std::world::time::TemporalContains(container: $interval_2026_01_27_onward, contained: $t_2026_03_01) { by : $clock }",
        "    assert claim t_op : forma::privacy::core::disclosure::TransferForOperation(transfer: $tr, operation: $op_0) { by : $reg }",
        "    assert claim t_tm : forma::privacy::core::disclosure::TransferOccurredAt(transfer: $tr, occurred_at: $t_2026_03_01) { by : $clock }",
        "    assert claim t_jr : forma::privacy::core::disclosure::TransferDestinationJurisdiction(transfer: $tr, jurisdiction: $JurisdictionEU) { by : $reg }",
        "    assert claim t_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: $tr, universe: $UniverseTransferConditions, authority: $board, closure_basis: $cb) { by : $board }",
        "}",
    ])
    return (
        f"bench::redteam::gas02_{n}",
        "forma::privacy::br::lgpd::legal_bases::CheckLgpdTransferOperationAdmissible",
        "\n".join(L) + "\n",
    )


def build_gas_03(n: int) -> tuple[str, str, str]:
    # Multi-subject x Multi-purpose x Multi-consent join in DetectUncoveredSubjectForConsentBasis
    L = base_header(f"bench::redteam::gas03_{n}", [])
    L.extend([
        "    assert claim d_dc : forma::privacy::core::foundation::WorldClosureAttestation(target: $d, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) { by : $board }",
        "    assert claim o_ro : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: $op) { by : $reg }",
        "    assert claim o_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: $op, datum: $d) { by : $reg }",
        "    assert claim o_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationData, authority: $board, closure_basis: $cb) { by : $board }",
        "    assert claim o_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationSubjects, authority: $board, closure_basis: $cb) { by : $board }",
        "    assert claim o_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationPurposes, authority: $board, closure_basis: $cb) { by : $board }",
        "    assert claim o_et : forma::privacy::core::processing::OperationEvaluationTime(operation: $op, evaluated_at: $t_eval) { by : $clock }",
        "    assert claim o_ce : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationEvalTimes, authority: $board, closure_basis: $cb) { by : $board }",
    ])
    for k in range(3):
        L.append(f"    assert claim o_p{k} : forma::privacy::core::processing::OperationHasPurpose(operation: $op, purpose: $p_{k}) {{ by : $reg }}")
    for i in range(n):
        L.append(f"    assert claim d_s{i} : forma::privacy::core::data::RelatesToDataSubject(datum: $d, subject: $s_{i}) {{ by : $reg }}")
        # Leave last subject's last purpose unconsented to actively trigger DetectUncoveredSubjectForConsentBasis & DetectUncoveredPurposeForConsentBasis!
        limit = 2 if i == n - 1 else 3
        for k in range(limit):
            consent_claims(L, op="$op", s=f"$s_{i}", p=f"$p_{k}", c=f"$c_{i}_{k}", b="$b_cns", kind="$ConsentKind", tag=f"g3_{i}_{k}")
    L.append("}")
    return (
        f"bench::redteam::gas03_{n}",
        "forma::privacy::rules::basis_evaluation::CheckCoreOperationAdmissible",
        "\n".join(L) + "\n",
    )


def build_gas_04_mega() -> str:
    all_extra: list[str] = []
    for prof, imps in PROFILE_IMPORTS.items():
        all_extra.extend(imps)
    L = base_header("bench::redteam::gas04_mega", all_extra)
    L.extend([
        "    assert claim ccpa_thr : forma::privacy::us::ca::ccpa::governance::CcpaBusinessMeetsThreshold(business: $ctrl, threshold_kind: $CcpaThresholdRevenue26_625M) { by : $reg }",
        "    assert claim d_s : forma::privacy::core::data::RelatesToDataSubject(datum: $d_mega, subject: $s_mega) { by : $reg }",
        "    assert claim d_p : forma::privacy::core::processing::DatumBoundToPurpose(datum: $d_mega, purpose: $p_mega) { by : $reg }",
        # Sensitivity tagged ONLY under PIPEDA scheme ($PipedaSensitivityScheme) — NOT Quebec ($QcLaw25SensitiveScheme)!
        "    assert claim d_pip_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: $d_mega, category: $PipedaCatHealthMedical, scheme: $PipedaSensitivityScheme) { by : $reg }",
        "    assert claim d_dc : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_mega, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) { by : $board }",
        "    assert claim o_ro : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: $op_mega) { by : $reg }",
        "    assert claim o_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: $op_mega, datum: $d_mega) { by : $reg }",
        "    assert claim o_op : forma::privacy::core::processing::OperationHasPurpose(operation: $op_mega, purpose: $p_mega) { by : $reg }",
        "    assert claim o_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_mega, universe: $UniverseOperationData, authority: $board, closure_basis: $cb) { by : $board }",
        "    assert claim o_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_mega, universe: $UniverseOperationSubjects, authority: $board, closure_basis: $cb) { by : $board }",
        "    assert claim o_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_mega, universe: $UniverseOperationPurposes, authority: $board, closure_basis: $cb) { by : $board }",
        "    assert claim o_et : forma::privacy::core::processing::OperationEvaluationTime(operation: $op_mega, evaluated_at: $t_eval) { by : $clock }",
        "    assert claim o_ce : forma::privacy::core::foundation::WorldClosureAttestation(target: $op_mega, universe: $UniverseOperationEvalTimes, authority: $board, closure_basis: $cb) { by : $board }",
        # Satisfy PIPEDA Appropriate Purpose + Implied Consent (barred on sensitive!) AND QC Law 25 Manifest Consent (valid for non-QC-sensitive!)
        "    assert claim pip_ap : forma::privacy::ca::pipeda::governance::PipedaAppropriatePurposeClaimed(operation: $op_mega, assessment: $ass_pip_ap) { by : $comp }",
        "    assert claim pip_apby : std::world::observation::AssessedBy(assessment: $ass_pip_ap, assessor: $board) { by : $board }",
        "    assert claim pip_apv : std::world::observation::AssessmentValue(assessment: $ass_pip_ap, assessment_value: $AssessmentFavorable) { by : $board }",
        "    assert claim pip_im : forma::privacy::ca::pipeda::governance::PipedaImpliedConsentRecorded(operation: $op_mega, assessment: $ass_pip_im) { by : $comp }",
        "    assert claim pip_imby : std::world::observation::AssessedBy(assessment: $ass_pip_im, assessor: $board) { by : $board }",
        "    assert claim pip_imv : std::world::observation::AssessmentValue(assessment: $ass_pip_im, assessment_value: $AssessmentFavorable) { by : $board }",
    ])
    consent_claims(L, op="$op_mega", s="$s_mega", p="$p_mega", c="$c_qc", b="$b_qc")
    L.extend([
        "    assert claim qc_sep : forma::privacy::ca::qc::law25::governance::QcLaw25ConsentPresentedSeparately(consent: $c_qc) { by : $clog }",
        "    assert claim qc_mc : forma::privacy::ca::qc::law25::governance::QcLaw25ManifestConsentRecorded(operation: $op_mega, consent: $c_qc, subject: $s_mega) { by : $clog }",
        "    infer ProbeMegaCrossProfile() using forma::privacy::core::foundation::PrivacyCoreBasis {",
        "        goal forma::privacy::ca::pipeda::diagnostics::PipedaOperationDiagnosedAdmissible(operation: $op_mega)",
        "        goal forma::privacy::ca::pipeda::diagnostics::PipedaOperationSubstantivelyImpeded(operation: $op_mega)",
        "        goal forma::privacy::ca::qc::law25::diagnostics::QcLaw25OperationDiagnosedAdmissible(operation: $op_mega)",
        "    }",
        "}",
    ])
    return "\n".join(L) + "\n"


# ==============================================================================
# BATTERY C: 100-TRIAL ADVERSARIAL MUTATION FUZZER ACROSS ALL 10 PROFILES
# ==============================================================================

MUTATIONS = [
    "drop_eval_time_closure",
    "drop_purpose_closure",
    "add_second_eval_time",
    "add_second_purpose_unconsented",
    "inject_rival_authority_closure",
    "reuse_assessment_target",
    "inject_purpose_creep",
    "inject_prohibited_basis",
    "inject_expired_2020_validity",
    "inject_unauthorized_2nd_tier_subproc",
    "add_sensitive_datum_own_scheme",
    "add_minor_under14_qc",
]

PROFILE_SENSITIVITY: dict[str, tuple[str, str]] = {
    "br_lgpd": ("$LgpdCatHealth", "$LgpdSensitiveCategoryScheme"),
    "br_eca_digital": ("$LgpdCatHealth", "$LgpdSensitiveCategoryScheme"),
    "eu_gdpr": ("$GdprCatHealth", "$GdprSpecialCategoryScheme"),
    "uk_gdpr": ("$UkGdprCatHealth", "$UkGdprSpecialCategoryScheme"),
    "cn_pipl": ("$PiplCatBiometric", "$PiplSensitiveCategoryScheme"),
    "us_ca_ccpa": ("$CcpaCatHealth", "$CcpaSpiCategoryScheme"),
    "jp_appi": ("$JpAppiCatMedicalHistory", "$JpAppiSpecialCareScheme"),
    "ca_pipeda": ("$PipedaCatHealthMedical", "$PipedaSensitivityScheme"),
    "ca_qc_law25": ("$QcLaw25CatHealth", "$QcLaw25SensitiveScheme"),
}


def generate_fuzz_trial(profile: str, trial_idx: int, mutations: list[str]) -> str:
    mod_name = f"bench::redteam::fuzz_{trial_idx}"
    L = base_header(mod_name, PROFILE_IMPORTS[profile])
    if profile == "us_ca_ccpa":
        L.append("    assert claim ccpa_thr : forma::privacy::us::ca::ccpa::governance::CcpaBusinessMeetsThreshold(business: $ctrl, threshold_kind: $CcpaThresholdRevenue26_625M) { by : $reg }")
    elif profile == "ind_dpdp":
        L.append("    assert claim dp_reg : forma::privacy::ind::dpdp::governance::InDpdpRegisteredConsentManager(manager: $mgr_reg) { by : $reg }")

    close_eval = "drop_eval_time_closure" not in mutations
    close_purp = "drop_purpose_closure" not in mutations
    rival_cl = "inject_rival_authority_closure" in mutations
    creep = "inject_purpose_creep" in mutations

    op_purp = "$p_creep" if creep else "$p"
    bind_purp = "$p_orig" if creep else "$p"

    # Base datum + op
    if creep:
        L.extend([
            f"    assert claim f_ds0 : forma::privacy::core::data::RelatesToDataSubject(datum: $d_root, subject: $s) {{ by : $reg }}",
            f"    assert claim f_bp0 : forma::privacy::core::processing::DatumBoundToPurpose(datum: $d_root, purpose: {bind_purp}) {{ by : $reg }}",
            f"    assert claim f_dc0 : forma::privacy::core::foundation::WorldClosureAttestation(target: $d_root, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}",
            f"    assert claim f_hop : forma::privacy::core::data::DerivedFromDatum(derived_datum: $d, source_datum: $d_root) {{ by : $pipe }}",
            f"    assert claim f_dc1 : forma::privacy::core::foundation::WorldClosureAttestation(target: $d, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}",
        ])
    else:
        L.extend([
            f"    assert claim f_ds : forma::privacy::core::data::RelatesToDataSubject(datum: $d, subject: $s) {{ by : $reg }}",
            f"    assert claim f_bp : forma::privacy::core::processing::DatumBoundToPurpose(datum: $d, purpose: {bind_purp}) {{ by : $reg }}",
            f"    assert claim f_dc : forma::privacy::core::foundation::WorldClosureAttestation(target: $d, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}",
        ])

    cl_auth = "$board_rival" if rival_cl else "$board"
    L.extend([
        "    assert claim f_ro : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: $op) { by : $reg }",
        "    assert claim f_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: $op, datum: $d) { by : $reg }",
        f"    assert claim f_op : forma::privacy::core::processing::OperationHasPurpose(operation: $op, purpose: {op_purp}) {{ by : $reg }}",
        f"    assert claim f_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationData, authority: {cl_auth}, closure_basis: $cb) {{ by : {cl_auth} }}",
        f"    assert claim f_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationSubjects, authority: {cl_auth}, closure_basis: $cb) {{ by : {cl_auth} }}",
        "    assert claim f_et : forma::privacy::core::processing::OperationEvaluationTime(operation: $op, evaluated_at: $t_eval) { by : $clock }",
    ])
    if close_purp:
        L.append(f"    assert claim f_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationPurposes, authority: {cl_auth}, closure_basis: $cb) {{ by : {cl_auth} }}")
    if close_eval:
        L.append(f"    assert claim f_ce : forma::privacy::core::foundation::WorldClosureAttestation(target: $op, universe: $UniverseOperationEvalTimes, authority: {cl_auth}, closure_basis: $cb) {{ by : {cl_auth} }}")

    # Clean profile baseline
    ass_key: str | None = "$ass_b"
    basis_id: str | None = "$b"
    if profile == "br_lgpd":
        non_consent_basis(L, kind="$LgpdArt7ContractExecution")
    elif profile == "br_eca_digital":
        non_consent_basis(L, kind="$LgpdArt7ContractExecution")
        L.extend([
            "    assert claim ec_ad : forma::privacy::br::lgpd::minors_rights_transfers::AdolescentDataSubject(subject: $s) { by : $reg }",
            "    assert claim ec_mi : forma::privacy::br::lgpd::minors_rights_transfers::MinorBestInterestAssessed(operation: $op, subject: $s, assessment: $ass_mi) { by : $board }",
            "    assert claim ec_mby : std::world::observation::AssessedBy(assessment: $ass_mi, assessor: $board) { by : $board }",
            "    assert claim ec_mv : std::world::observation::AssessmentValue(assessment: $ass_mi, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim ec_u18 : forma::privacy::br::eca_digital::governance::EcaDigitalMinorUnder18(subject: $s) { by : $reg }",
            "    assert claim ec_acc : forma::privacy::br::eca_digital::governance::EcaDigitalMinorAccessibleService(operation: $op) { by : $reg }",
            "    assert claim ec_ag : forma::privacy::br::eca_digital::governance::EcaDigitalAgeGatedServiceOperation(operation: $op) { by : $reg }",
            "    assert claim ec_age : forma::privacy::br::eca_digital::governance::EcaDigitalAgeAssuranceClaimed(operation: $op, method_kind: $EcaAgeMethodDocumentVerification, assessment: $ass_age) { by : $board }",
            "    assert claim ec_aby : std::world::observation::AssessedBy(assessment: $ass_age, assessor: $board) { by : $board }",
            "    assert claim ec_av : std::world::observation::AssessmentValue(assessment: $ass_age, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim ec_def : forma::privacy::br::eca_digital::governance::EcaDigitalHighPrivacyDefaultsClaimed(operation: $op, assessment: $ass_def) { by : $board }",
            "    assert claim ec_dby : std::world::observation::AssessedBy(assessment: $ass_def, assessor: $board) { by : $board }",
            "    assert claim ec_dv : std::world::observation::AssessmentValue(assessment: $ass_def, assessment_value: $AssessmentFavorable) { by : $board }",
        ])
    elif profile == "eu_gdpr":
        non_consent_basis(L, kind="$GdprArt6bContract")
    elif profile == "uk_gdpr":
        non_consent_basis(L, kind="$UkGdprArt6eaRecognisedLegitimateInterest")
        L.append("    assert claim uk_rli : forma::privacy::uk::gdpr::legal_bases::UkDuaaRliCategoryClaimed(operation: $op, basis: $b, rli_kind: $UkDuaaRliCrimeDetectionPrevention) { by : $comp }")
    elif profile == "cn_pipl":
        non_consent_basis(L, kind="$PiplArt13_2_ContractOrHr")
    elif profile == "us_ca_ccpa":
        ass_key = "$ass_nt"
        basis_id = None
        L.extend([
            "    assert claim cc_nt : forma::privacy::us::ca::ccpa::governance::CcpaNoticeAtCollectionClaimed(operation: $op, assessment: $ass_nt) { by : $comp }",
            "    assert claim cc_nby : std::world::observation::AssessedBy(assessment: $ass_nt, assessor: $board) { by : $board }",
            "    assert claim cc_nv : std::world::observation::AssessmentValue(assessment: $ass_nt, assessment_value: $AssessmentFavorable) { by : $board }",
        ])
    elif profile == "jp_appi":
        ass_key = "$ass_nt"
        basis_id = None
        L.extend([
            "    assert claim jp_nt : forma::privacy::jp::appi::governance::JpAppiPurposeNoticeClaimed(operation: $op, assessment: $ass_nt) { by : $comp }",
            "    assert claim jp_nby : std::world::observation::AssessedBy(assessment: $ass_nt, assessor: $board) { by : $board }",
            "    assert claim jp_nv : std::world::observation::AssessmentValue(assessment: $ass_nt, assessment_value: $AssessmentFavorable) { by : $board }",
        ])
    elif profile == "ind_dpdp":
        ass_key = "$ass_nt"
        consent_claims(L, p=op_purp, kind="$InDpdpSec6Consent")
        L.extend([
            "    assert claim in_nt : forma::privacy::ind::dpdp::governance::InDpdpSec5NoticeClaimed(operation: $op, assessment: $ass_nt) { by : $comp }",
            "    assert claim in_nby : std::world::observation::AssessedBy(assessment: $ass_nt, assessor: $board) { by : $board }",
            "    assert claim in_nv : std::world::observation::AssessmentValue(assessment: $ass_nt, assessment_value: $AssessmentFavorable) { by : $board }",
        ])
    elif profile == "ca_pipeda":
        ass_key = "$ass_ap"
        basis_id = None
        L.extend([
            "    assert claim pip_ap : forma::privacy::ca::pipeda::governance::PipedaAppropriatePurposeClaimed(operation: $op, assessment: $ass_ap) { by : $comp }",
            "    assert claim pip_aby : std::world::observation::AssessedBy(assessment: $ass_ap, assessor: $board) { by : $board }",
            "    assert claim pip_av : std::world::observation::AssessmentValue(assessment: $ass_ap, assessment_value: $AssessmentFavorable) { by : $board }",
            "    assert claim pip_im : forma::privacy::ca::pipeda::governance::PipedaImpliedConsentRecorded(operation: $op, assessment: $ass_im) { by : $comp }",
            "    assert claim pip_iby : std::world::observation::AssessedBy(assessment: $ass_im, assessor: $board) { by : $board }",
            "    assert claim pip_iv : std::world::observation::AssessmentValue(assessment: $ass_im, assessment_value: $AssessmentFavorable) { by : $board }",
        ])
    elif profile == "ca_qc_law25":
        ass_key = None
        consent_claims(L, p=op_purp)
        L.extend([
            "    assert claim qc_sep : forma::privacy::ca::qc::law25::governance::QcLaw25ConsentPresentedSeparately(consent: $c) { by : $clog }",
            "    assert claim qc_mc : forma::privacy::ca::qc::law25::governance::QcLaw25ManifestConsentRecorded(operation: $op, consent: $c, subject: $s) { by : $clog }",
        ])

    # Apply random mutations
    if "add_second_eval_time" in mutations:
        L.append("    assert claim mut_et2 : forma::privacy::core::processing::OperationEvaluationTime(operation: $op, evaluated_at: $t_post) { by : $clock }")
    if "add_second_purpose_unconsented" in mutations:
        L.append("    assert claim mut_p2 : forma::privacy::core::processing::OperationHasPurpose(operation: $op, purpose: $p_extra) { by : $reg }")
        L.append("    assert claim mut_dp2 : forma::privacy::core::processing::DatumBoundToPurpose(datum: $d, purpose: $p_extra) { by : $reg }")
    if "reuse_assessment_target" in mutations and ass_key:
        L.append(f"    assert claim mut_re : forma::privacy::core::foundation::AssessmentBoundToTarget(assessment: {ass_key}, target: $other_op_target) {{ by : $board }}")
    if "inject_prohibited_basis" in mutations and basis_id:
        L.append(f"    assert claim mut_bp : forma::privacy::core::basis::BasisProhibitedForOperation(basis: {basis_id}, operation: $op) {{ by : $reg }}")
    if "inject_expired_2020_validity" in mutations and ass_key:
        L.append(f"    assert claim mut_ev : forma::privacy::core::foundation::AssessmentEvaluatedAt(assessment: {ass_key}, evaluated_at: $t_2020) {{ by : $clock }}")
        L.append(f"    assert claim mut_vi : forma::privacy::core::foundation::AssessmentValidityInterval(assessment: {ass_key}, validity_interval: $vi_2020) {{ by : $board }}")
        L.append("    assert claim mut_tc20 : std::world::time::TemporalContains(container: $vi_2020, contained: $t_2020) { by : $clock }")
    if "inject_unauthorized_2nd_tier_subproc" in mutations:
        L.extend([
            "    assert claim mut_pr : forma::privacy::core::roles::ProcessorInstructedBy(operation: $op, processor: $proc1, controller: $ctrl) { by : $reg }",
            f"    assert claim mut_ps : forma::privacy::core::roles::ProcessorInstructionScope(operation: $op, controller: $ctrl, processor: $proc1, purpose: {op_purp}) {{ by : $reg }}",
            "    assert claim mut_s1 : forma::privacy::core::roles::SubprocessorEngagedBy(operation: $op, subprocessor: $sub1, processor: $proc1) { by : $reg }",
            "    assert claim mut_a1 : forma::privacy::core::roles::SubprocessorAuthorizedByController(operation: $op, controller: $ctrl, processor: $proc1, subprocessor: $sub1) { by : $reg }",
            "    assert claim mut_s2 : forma::privacy::core::roles::SubprocessorEngagedBy(operation: $op, subprocessor: $sub2, processor: $sub1) { by : $reg }",
        ])
    if "add_sensitive_datum_own_scheme" in mutations and profile in PROFILE_SENSITIVITY:
        cat, sch = PROFILE_SENSITIVITY[profile]
        L.append(f"    assert claim mut_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: $d, category: {cat}, scheme: {sch}) {{ by : $reg }}")
    if "add_minor_under14_qc" in mutations and profile == "ca_qc_law25":
        L.append("    assert claim mut_qm14 : forma::privacy::ca::qc::law25::governance::QcLaw25MinorUnder14(subject: $s) { by : $reg }")

    ep = PROFILE_ENDPOINTS[profile]
    L.extend([
        "    infer FuzzDiag() using forma::privacy::core::foundation::PrivacyCoreBasis {",
        "        goal forma::privacy::diagnostics::admissibility::DeclaredProcessingOperation(operation: $op)",
        f"        goal {ep['adm']}(operation: $op)",
        f"        goal {ep['imp']}(operation: $op)",
        f"        goal {ep['ind']}(operation: $op)",
        f"        goal {ep['v']}(operation: $op)",
        "    }",
        "}",
    ])
    return "\n".join(L) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--formasl", default=DEFAULT_FORMASL)
    parser.add_argument("--sealed-pkg", "--pkg-dir", dest="sealed_pkg", default=DEFAULT_SEALED_PKG)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--fuzz-trials", type=int, default=100)
    parser.add_argument("--seed", type=int, default=20261209)
    parser.add_argument("--json-out", "--out", dest="json_out", default="results_redteam_v1.0.0.json")
    args = parser.parse_args()

    release_id, pkg_version = read_release_info(args.sealed_pkg)
    print(f"=== FormaPrivacy v{pkg_version} Full Red-Team Suite ({release_id}) ===")

    with tempfile.TemporaryDirectory(prefix="fp_redteam_lock_") as lock_dir:
        shared_lock = Path(lock_dir) / "forma.lock"
        resolve_shared_lockfile(args.formasl, args.sealed_pkg, pkg_version, shared_lock)

        # ---- Battery A ----
        pocs = build_battery_a()
        print(f"\n[Battery A] Running {len(pocs)} targeted exploit PoCs across 9 attack categories...")
        battery_a_results: list[dict[str, Any]] = []

        def _run_poc(poc: PoCSpec) -> dict[str, Any]:
            src = poc.build_source()
            res = run_formasl_module(
                args.formasl, args.sealed_pkg, pkg_version, shared_lock,
                poc.mod_name, src, poc.app, gas=25_000_000, arg=poc.arg, timeout_s=45,
            )
            verdict, detail = poc.evaluate(res)
            return {
                "id": poc.poc_id,
                "category": poc.category,
                "severity": poc.severity,
                "title": poc.title,
                "target_source": poc.target_source,
                "app": poc.app,
                "arg": poc.arg,
                "verdict": verdict,
                "detail": detail,
                "gas_consumed": res.get("gas_consumed", 0),
                "wall_ms": res.get("wall_ms", 0.0),
                "rss_mb": res.get("rss_mb", 0.0),
            }

        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = [pool.submit(_run_poc, poc) for poc in pocs]
            for fut in as_completed(futs):
                battery_a_results.append(fut.result())

        id_order = {p.poc_id: idx for idx, p in enumerate(pocs)}
        battery_a_results.sort(key=lambda r: id_order[r["id"]])

        verdict_counts = Counter(r["verdict"] for r in battery_a_results)
        print(f"[Battery A] Summary: {dict(verdict_counts)}")
        for r in battery_a_results:
            mark = "!!" if r["verdict"] == "EXPLOIT_CONFIRMED" else ("XX" if r["verdict"] == "ENGINE_ERROR" else "ok")
            print(f"  [{mark}] {r['id']} ({r['severity']}) {r['verdict']}: {r['title']} -> {r['detail']}")

        # ---- Battery B ----
        print("\n[Battery B] Running Gas/Join Blowup Curves (GAS-01..03) + 10-Profile Mega-Operation (GAS-04)...")
        gas_probes: list[dict[str, Any]] = []
        probe_jobs: list[tuple[str, int, str, str, str, str | None]] = []
        for n in (5, 10, 20, 40, 60):
            m, app, src = build_gas_01(n)
            probe_jobs.append(("GAS-01_supervisory_cartesian", n, m, app, src, "op=$op_0"))
        for n in (5, 10, 20, 40, 60):
            m, app, src = build_gas_02(n)
            probe_jobs.append(("GAS-02_adequacy_purpose_cartesian", n, m, app, src, "transfer=$tr"))
        for n in (5, 10, 15, 25, 40):
            m, app, src = build_gas_03(n)
            probe_jobs.append(("GAS-03_consent_multi_subject_join", n, m, app, src, "op=$op"))
        probe_jobs.append(("GAS-04_10_profile_mega_op", 10, "bench::redteam::gas04_mega", "ProbeMegaCrossProfile", build_gas_04_mega(), None))

        def _run_probe(job: tuple[str, int, str, str, str, str | None]) -> dict[str, Any]:
            name, n, mod, app, src, arg = job
            res = run_formasl_module(
                args.formasl, args.sealed_pkg, pkg_version, shared_lock,
                mod, src, app, gas=50_000_000, arg=arg, timeout_s=45,
            )
            extra: dict[str, Any] = {}
            if name == "GAS-04_10_profile_mega_op" and res["ok"]:
                ao = res["app_out"]
                extra = {
                    "pipeda_adm": goal_count(ao, 0),
                    "pipeda_imp": goal_count(ao, 1),
                    "qc_adm": goal_count(ao, 2),
                }
            return {
                "probe": name,
                "n": n,
                "ok": res["ok"],
                "timeout": res.get("timeout", False),
                "status": res.get("status"),
                "gas_consumed": res.get("gas_consumed", 0),
                "wall_ms": res["wall_ms"],
                "rss_mb": res["rss_mb"],
                "error": res.get("error"),
                **extra,
            }

        with ThreadPoolExecutor(max_workers=min(8, args.workers)) as pool:
            for item in pool.map(_run_probe, probe_jobs):
                gas_probes.append(item)
                print(
                    f"  {item['probe']} (N={item['n']}): ok={item['ok']} status={item['status']} "
                    f"gas={item['gas_consumed']:,} wall={item['wall_ms']}ms rss={item['rss_mb']}MB"
                )

        # ---- Battery C ----
        print(f"\n[Battery C] Running {args.fuzz_trials}-trial Adversarial Mutation Fuzzer across all 10 profiles...")
        rng = random.Random(args.seed)
        profiles = sorted(PROFILE_ENDPOINTS.keys())
        fuzz_jobs: list[tuple[int, str, list[str]]] = []
        for idx in range(args.fuzz_trials):
            prof = profiles[idx % len(profiles)]
            applicable = [
                m for m in MUTATIONS
                if (m != "add_minor_under14_qc" or prof == "ca_qc_law25")
                and (m != "add_sensitive_datum_own_scheme" or prof in PROFILE_SENSITIVITY)
            ]
            k = rng.choice([1, 2, 2, 3])
            muts = sorted(rng.sample(applicable, k))
            fuzz_jobs.append((idx, prof, muts))

        def _run_fuzz(job: tuple[int, str, list[str]]) -> dict[str, Any]:
            idx, prof, muts = job
            mod = f"bench::redteam::fuzz_{idx}"
            src = generate_fuzz_trial(prof, idx, muts)
            d_res = run_formasl_module(
                args.formasl, args.sealed_pkg, pkg_version, shared_lock,
                mod, src, "FuzzDiag", gas=25_000_000, arg=None, timeout_s=45,
            )
            a_res = run_formasl_module(
                args.formasl, args.sealed_pkg, pkg_version, shared_lock,
                mod, src, PROFILE_ENDPOINTS[prof]["auth"], gas=25_000_000, arg="op=$op", timeout_s=45,
            )
            anomalies: list[str] = []
            if not d_res["ok"] or not a_res["ok"]:
                anomalies.append(f"ENGINE_ERROR: diag={d_res.get('error')} auth={a_res.get('error')}")
                return {"idx": idx, "profile": prof, "mutations": muts, "anomalies": anomalies}

            ao = d_res["app_out"]
            decl, adm, imp, ind, uncond_v = [goal_count(ao, j) for j in range(5)]
            auth_st = a_res["status"]

            if decl == 0 or (adm + imp + ind) == 0:
                anomalies.append(f"ORPHAN(decl={decl}, A={adm}, I={imp}, U={ind})")
            if (adm + imp + ind) > 1:
                anomalies.append(f"OVERLAP(A={adm}, I={imp}, U={ind})")
            if adm > 0 and uncond_v > 0:
                anomalies.append(f"A_AND_V_CONTRADICTION(A={adm}, V={uncond_v})")
            if (auth_st == "GRANTED") != (adm > 0):
                anomalies.append(f"AUTH_DIAG_DIVERGENCE(auth={auth_st}, A={adm}, I={imp}, U={ind})")

            # Specific soundness expectations when attacks hit cleanly
            if auth_st == "GRANTED":
                if "inject_rival_authority_closure" in muts:
                    anomalies.append("BYPASS_RIVAL_CLOSURE")
                if "reuse_assessment_target" in muts and prof != "ca_qc_law25":
                    anomalies.append("BYPASS_REUSED_ASSESSMENT")
                if "inject_purpose_creep" in muts:
                    anomalies.append("BYPASS_PURPOSE_CREEP")
                if "inject_prohibited_basis" in muts and prof in ("br_lgpd", "br_eca_digital", "eu_gdpr", "uk_gdpr", "cn_pipl", "ind_dpdp"):
                    anomalies.append("BYPASS_PROHIBITED_BASIS")
                if "inject_expired_2020_validity" in muts and prof in ("br_lgpd", "br_eca_digital", "eu_gdpr", "uk_gdpr", "cn_pipl", "us_ca_ccpa", "jp_appi", "ind_dpdp", "ca_pipeda"):
                    anomalies.append("BYPASS_EXPIRED_ASSESSMENT")
                if "add_second_eval_time" in muts:
                    anomalies.append("BYPASS_AMBIGUOUS_EVAL_TIME")
                if "drop_eval_time_closure" in muts and prof in ("ind_dpdp", "ca_qc_law25"):
                    anomalies.append("BYPASS_UNCLOSED_EVAL_TIMES_CONSENT")
                if "inject_unauthorized_2nd_tier_subproc" in muts:
                    anomalies.append("BYPASS_2ND_TIER_SUBPROCESSOR")
                if "add_sensitive_datum_own_scheme" in muts and prof in (
                    "eu_gdpr", "uk_gdpr", "br_lgpd", "br_eca_digital",
                    "cn_pipl", "jp_appi", "ca_pipeda", "ca_qc_law25",
                ):
                    anomalies.append("BYPASS_SPECIAL_CATEGORY")
                if "add_minor_under14_qc" in muts and prof == "ca_qc_law25":
                    anomalies.append("BYPASS_QC_MINOR_UNDER14_PARENTAL")
                if "add_second_purpose_unconsented" in muts and prof in ("ind_dpdp", "ca_qc_law25"):
                    anomalies.append("BYPASS_UNCONSENTED_2ND_PURPOSE")
            if "inject_purpose_creep" in muts and imp == 0 and ind > 0:
                anomalies.append("CREEP_MISCLASSIFIED_INDETERMINATE")

            return {
                "idx": idx,
                "profile": prof,
                "mutations": muts,
                "auth_status": auth_st,
                "decl": decl,
                "adm": adm,
                "imp": imp,
                "ind": ind,
                "uncond_v": uncond_v,
                "anomalies": anomalies,
            }

        fuzz_results: list[dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            for fr in pool.map(_run_fuzz, fuzz_jobs):
                fuzz_results.append(fr)

        anomaly_hist = Counter(a for r in fuzz_results for a in r["anomalies"])
        print(f"[Battery C] Complete ({len(fuzz_results)} trials). Anomalies histogram: {dict(anomaly_hist)}")

        report = {
            "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "sealed_package": {"version": pkg_version, "release_id": release_id},
            "battery_a": {
                "total": len(battery_a_results),
                "summary": dict(verdict_counts),
                "by_category": {
                    cat: dict(Counter(r["verdict"] for r in battery_a_results if r["category"] == cat))
                    for cat in sorted({r["category"] for r in battery_a_results})
                },
                "results": battery_a_results,
            },
            "battery_b": {"probes": gas_probes},
            "battery_c": {
                "total_trials": len(fuzz_results),
                "seed": args.seed,
                "anomaly_counts": dict(anomaly_hist),
                "trials_with_anomalies": [r for r in fuzz_results if r["anomalies"]],
            },
        }
        out_path = Path(args.json_out)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nSaved full red-team results -> {out_path}")
        return 1 if verdict_counts.get("ENGINE_ERROR", 0) > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
