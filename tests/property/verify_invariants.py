#!/usr/bin/env python3
"""Randomized property-based invariant verifier for forma.privacy (5 invariants)."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import contextlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib


DEFAULT_FORMASL = os.environ.get("FORMASL_BIN", "formasl")
DEFAULT_PRIVACY_PATH = os.environ.get("REPO_ROOT", os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


@contextlib.contextmanager
def resolve_privacy_dep(privacy_path: str, formasl: str):
    """Yield (sealed_release_dir, exact_version) from a sealed dir or ephemeral stage of workspace root."""
    abs_path = os.path.abspath(privacy_path)
    release_json = os.path.join(abs_path, "forma.release.json")
    manifest_toml = os.path.join(abs_path, "forma.toml")
    if os.path.exists(release_json):
        with open(release_json, "r", encoding="utf-8") as f:
            meta = json.load(f)
        version = (
            meta.get("core", {}).get("version")
            or meta.get("package", {}).get("version")
            or meta.get("version")
        )
        if not version:
            raise RuntimeError(f"Could not read package version from {release_json}")
        yield abs_path, str(version)
        return
    if os.path.exists(manifest_toml):
        with open(manifest_toml, "rb") as f:
            meta = tomllib.load(f)
        version = str(meta["package"]["version"])
        with open(manifest_toml, "r", encoding="utf-8") as f:
            raw_toml = f.read()
        raw_toml = re.split(r"(?m)^\[workspace\]", raw_toml, maxsplit=1)[0]
        with tempfile.TemporaryDirectory() as stage:
            shutil.copytree(os.path.join(abs_path, "sources"), os.path.join(stage, "sources"))
            os.makedirs(os.path.join(stage, "tests"), exist_ok=True)
            with open(os.path.join(stage, "forma.toml"), "w", encoding="utf-8") as f:
                f.write(raw_toml)
            subprocess.run([formasl, "deps"], cwd=stage, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            seal = subprocess.run([formasl, "package", "seal"], cwd=stage, check=True, capture_output=True, text=True)
            sealed_dir = seal.stdout.strip().splitlines()[-1].strip()
            yield sealed_dir, version
        return
    raise RuntimeError(f"Neither forma.release.json nor forma.toml found in {abs_path}")


def setup_temp_package(tmp_dir: str, ref_name: str, priv_path: str, priv_ver: str, root_mod: str, formasl: str) -> str:
    """Create a temporary FormaSL consumer package and run `formasl deps` once."""
    os.makedirs(os.path.join(tmp_dir, "sources"), exist_ok=True)
    manifest = os.path.join(tmp_dir, "forma.toml")
    with open(manifest, "w", encoding="utf-8") as f:
        f.write(
            f'''format = 1

[package]
reference = "{ref_name}"
version = "0.1.0"
source-roots = ["sources"]
test-source-roots = []
default-target = "all"

[dependencies.privacy]
package = "forma.privacy"
path = "{priv_path}"
exact = "{priv_ver}"

[targets.all]
roots = ["{root_mod}"]
'''
        )
    # Write a minimal valid module before `deps`
    with open(os.path.join(tmp_dir, "sources", "trial.fsl"), "w", encoding="utf-8") as f:
        f.write(f"module {root_mod} {{\n    import forma::privacy::core::foundation\n}}\n")
    subprocess.run(
        [formasl, "deps", "--manifest-path", manifest],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    return manifest


def write_trial_source(tmp_dir: str, content: str) -> None:
    """Overwrite trial.fsl in an existing prepared temp package."""
    with open(os.path.join(tmp_dir, "sources", "trial.fsl"), "w", encoding="utf-8") as f:
        f.write(content)


def run_app(
    formasl: str,
    manifest: str,
    app: str,
    gas: int,
    arg: str | None = None,
) -> dict:
    """Invoke `formasl run --format json --schema-revision 1` for a single application."""
    cmd = [
        formasl,
        "run",
        "--manifest-path",
        manifest,
        "--target",
        "all",
        "--app",
        app,
        "--gas",
        str(gas),
        "--format",
        "json",
        "--schema-revision",
        "1",
    ]
    if arg is not None:
        cmd.extend(["--arg", arg])
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if not proc.stdout.strip():
        raise RuntimeError(f"Empty stdout from {' '.join(cmd)} (rc={proc.returncode}): {proc.stderr}")
    data = json.loads(proc.stdout)
    apps = data["outcome"]["applications"]
    if not apps:
        raise RuntimeError(f"No applications in output for {app}: {proc.stdout}")
    return apps[0]


def goal_count(app_out: dict, index: int = 0) -> int:
    """Extract match count from JSON goal at index."""
    g = app_out["goals"][index]
    if "count" in g:
        return int(g["count"])
    return len(g.get("matches", g.get("results", g.get("bindings", []))))


def header_lines(mod_name: str, extra_imports: list[str] | None = None) -> list[str]:
    lines = [
        f"module {mod_name} {{",
        "    import std::world::party",
        "    import std::world::observation",
        "    import std::world::time",
        "    import std::world::space",
        "    import forma::privacy::core::foundation",
        "    import forma::privacy::core::roles",
        "    import forma::privacy::core::data",
        "    import forma::privacy::core::processing",
        "    import forma::privacy::core::basis",
        "    import forma::privacy::core::disclosure",
        "    import forma::privacy::rules::lineage_continuity",
        "    import forma::privacy::rules::basis_evaluation",
        "    import forma::privacy::rules::lifecycle_governance",
        "    import forma::privacy::diagnostics::admissibility",
        "    import forma::privacy::br::lgpd::sources",
        "    import forma::privacy::br::lgpd::legal_bases",
        "    import forma::privacy::br::lgpd::diagnostics",
    ]
    if extra_imports:
        for imp in extra_imports:
            lines.append(f"    import {imp}")
    lines.append("")
    return lines


def footer_tripartition_infer(op_atom: str) -> list[str]:
    return [
        "",
        "    infer DiagTripartition() using forma::privacy::core::foundation::PrivacyCoreBasis {",
        f"        goal forma::privacy::br::lgpd::diagnostics::LgpdOperationDiagnosedAdmissible(operation: {op_atom})",
        f"        goal forma::privacy::br::lgpd::diagnostics::LgpdOperationSubstantivelyImpeded(operation: {op_atom})",
        f"        goal forma::privacy::br::lgpd::diagnostics::LgpdOperationEpistemicallyIndeterminate(operation: {op_atom})",
        "    }",
    ]


def footer_gdpr_tripartition_infer(op_atom: str) -> list[str]:
    return [
        "",
        "    infer DiagGdprTripartition() using forma::privacy::core::foundation::PrivacyCoreBasis {",
        f"        goal forma::privacy::eu::gdpr::diagnostics::GdprOperationDiagnosedAdmissible(operation: {op_atom})",
        f"        goal forma::privacy::eu::gdpr::diagnostics::GdprOperationSubstantivelyImpeded(operation: {op_atom})",
        f"        goal forma::privacy::eu::gdpr::diagnostics::GdprOperationEpistemicallyIndeterminate(operation: {op_atom})",
        "    }",
    ]


def footer_pipl_tripartition_infer(op_atom: str) -> list[str]:
    return [
        "",
        "    infer DiagPiplTripartition() using forma::privacy::core::foundation::PrivacyCoreBasis {",
        f"        goal forma::privacy::cn::pipl::diagnostics::PiplOperationDiagnosedAdmissible(operation: {op_atom})",
        f"        goal forma::privacy::cn::pipl::diagnostics::PiplOperationSubstantivelyImpeded(operation: {op_atom})",
        f"        goal forma::privacy::cn::pipl::diagnostics::PiplOperationEpistemicallyIndeterminate(operation: {op_atom})",
        "    }",
    ]


def footer_ccpa_tripartition_infer(op_atom: str) -> list[str]:
    return [
        "",
        "    infer DiagCcpaTripartition() using forma::privacy::core::foundation::PrivacyCoreBasis {",
        f"        goal forma::privacy::us::ca::ccpa::diagnostics::CcpaOperationDiagnosedAdmissible(operation: {op_atom})",
        f"        goal forma::privacy::us::ca::ccpa::diagnostics::CcpaOperationSubstantivelyImpeded(operation: {op_atom})",
        f"        goal forma::privacy::us::ca::ccpa::diagnostics::CcpaOperationEpistemicallyIndeterminate(operation: {op_atom})",
        "    }",
    ]


def generate_valid_lgpd_claims(
    rng: random.Random,
    suffix: str,
    use_consent: bool | None = None,
    drop_closures: set[str] | None = None,
    omit_standing: bool = False,
    foreign_standing: bool = False,
    wrong_scope: str | None = None,
    revoke_scope: str | None = None,
    use_supervisory: bool | None = None,
) -> tuple[list[str], dict[str, str]]:
    """Generate randomized valid (or specifically fault-injected) LGPD operation claims."""
    if use_consent is None:
        use_consent = rng.choice([False, True])
    if use_supervisory is None:
        use_supervisory = rng.choice([False, False, True])
    drop_closures = drop_closures or set()

    op = f"$op_{suffix}"
    ctrl = f"$ctrl_{suffix}"
    other_ctrl = f"$other_ctrl_{suffix}"
    board = f"$board_{suffix}"
    basis = f"$basis_{suffix}"
    perm = f"$perm_{suffix}"
    ass = f"$ass_{suffix}"
    purp = f"$purp_{suffix}"
    consent = f"$consent_{suffix}"
    t_grant = f"$t_grant_{suffix}"
    t_eval = f"$t_eval_{suffix}"

    n_data = rng.randint(1, 2)
    n_subjs = rng.randint(1, 3)

    lines = [
        f"    assert claim role_ctrl_{suffix} : forma::privacy::core::foundation::RoleDesignatesController(privacy_role: $role_controller) {{ by : $reg }}",
    ]

    basis_scope = wrong_scope if wrong_scope == "basis" else "$ScopeBasisAssessment"
    closure_scope = wrong_scope if wrong_scope == "closure" else "$ScopeWorldClosure"
    if wrong_scope == "basis":
        basis_scope = rng.choice(["$ScopeMinorBestInterest", "$ScopeAnonymization", "$ScopeIncidentRisk"])
    if wrong_scope == "closure":
        closure_scope = rng.choice(["$ScopeMinorBestInterest", "$ScopeReidentification", "$ScopePurposeCompatibility"])

    lines.append(
        f"    assert claim auth_b_{suffix} : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: {board}, scope: {basis_scope}) {{ by : $reg }}"
    )
    lines.append(
        f"    assert claim auth_c_{suffix} : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: {board}, scope: {closure_scope}) {{ by : $reg }}"
    )

    if not omit_standing:
        if foreign_standing:
            lines.append(
                f"    assert claim auth_st_{suffix} : forma::privacy::core::foundation::AuthorityStandingForParty(authority: {board}, governed_party: {other_ctrl}) {{ by : $reg }}"
            )
        elif use_supervisory:
            lines.append(
                f"    assert claim auth_st_{suffix} : forma::privacy::core::foundation::IndependentSupervisoryAuthority(authority: {board}) {{ by : $reg }}"
            )
        else:
            lines.append(
                f"    assert claim auth_st_{suffix} : forma::privacy::core::foundation::AuthorityStandingForParty(authority: {board}, governed_party: {ctrl}) {{ by : $reg }}"
            )

    if revoke_scope is not None:
        lines.append(
            f"    assert claim auth_rev_{suffix} : forma::privacy::core::foundation::AuthorityCompetenceRevoked(authority: {board}, scope: {revoke_scope}) {{ by : $reg }}"
        )

    data_atoms = [f"$d_{suffix}_{di}" for di in range(n_data)]
    subj_atoms = [f"$s_{suffix}_{si}" for si in range(n_subjs)]

    for di, d in enumerate(data_atoms):
        lines.append(
            f"    assert claim d_pb_{suffix}_{di} : forma::privacy::core::processing::DatumBoundToPurpose(datum: {d}, purpose: {purp}) {{ by : $reg }}"
        )
        if "$UniverseDatumSubjects" not in drop_closures:
            lines.append(
                f"    assert claim d_cl_{suffix}_{di} : forma::privacy::core::foundation::WorldClosureAttestation(target: {d}, universe: $UniverseDatumSubjects, authority: {board}, closure_basis: $cb_{suffix}_d{di}) {{ by : {board} }}"
            )
        for si, s in enumerate(subj_atoms):
            lines.append(
                f"    assert claim d_sb_{suffix}_{di}_{si} : forma::privacy::core::data::RelatesToDataSubject(datum: {d}, subject: {s}) {{ by : $reg }}"
            )
        lines.append(
            f"    assert claim op_d_{suffix}_{di} : forma::privacy::core::processing::OperationProcessesDatum(operation: {op}, datum: {d}) {{ by : $reg }}"
        )

    lines.append(
        f"    assert claim op_r_{suffix} : forma::privacy::core::foundation::ScopedPrivacyRole(holder: {ctrl}, privacy_role: $role_controller, operation: {op}) {{ by : $reg }}"
    )
    lines.append(
        f"    assert claim op_p_{suffix} : forma::privacy::core::processing::OperationHasPurpose(operation: {op}, purpose: {purp}) {{ by : $reg }}"
    )

    for cname, uni in [
        ("od", "$UniverseOperationData"),
        ("os", "$UniverseOperationSubjects"),
        ("op", "$UniverseOperationPurposes"),
    ]:
        if uni not in drop_closures:
            lines.append(
                f"    assert claim op_c_{cname}_{suffix} : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: {uni}, authority: {board}, closure_basis: $cb_{suffix}_{cname}) {{ by : {board} }}"
            )

    lines.append(
        f"    assert claim op_b_{suffix} : forma::privacy::core::foundation::BasisClaimedForOperation(operation: {op}, basis: {basis}, permission: {perm}) {{ by : $comp }}"
    )

    if use_consent:
        lines.append(
            f"    assert claim op_k_{suffix} : forma::privacy::core::basis::BasisHasKind(basis: {basis}, kind: $LgpdArt7Consent) {{ by : $comp }}"
        )
        for si, s in enumerate(subj_atoms):
            c_atom = consent if si == 0 else f"$consent_{suffix}_{si}"
            lines.append(
                f"    assert claim op_cg_{suffix}_{si} : forma::privacy::core::basis::ConsentGrantedBySubject(consent: {c_atom}, subject: {s}, basis: {basis}, purpose: {purp}, granted_at: {t_grant}) {{ by : $comp }}"
            )
            lines.append(
                f"    assert claim op_cs_{suffix}_{si} : forma::privacy::core::basis::ConsentScopedToOperation(consent: {c_atom}, operation: {op}) {{ by : $comp }}"
            )
        lines.append(
            f"    assert claim op_et_{suffix} : forma::privacy::core::processing::OperationEvaluationTime(operation: {op}, evaluated_at: {t_eval}) {{ by : $time_reg }}"
        )
        if "$UniverseOperationEvalTimes" not in drop_closures:
            lines.append(
                f"    assert claim op_cet_{suffix} : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationEvalTimes, authority: {board}, closure_basis: $cb_{suffix}_et) {{ by : {board} }}"
            )
        lines.append(
            f"    assert claim op_tb_{suffix} : std::world::time::Before(earlier: {t_grant}, later: {t_eval}) {{ by : $time_reg }}"
        )
    else:
        kind = rng.choice([
            "$LgpdArt7LegalObligation",
            "$LgpdArt7ContractExecution",
            "$LgpdArt7LegitimateInterest",
        ])
        lines.append(
            f"    assert claim op_k_{suffix} : forma::privacy::core::basis::BasisHasKind(basis: {basis}, kind: {kind}) {{ by : $comp }}"
        )
        lines.append(
            f"    assert claim op_s_{suffix} : forma::privacy::core::basis::BasisSupportedByAssessment(basis: {basis}, operation: {op}, assessment: {ass}) {{ by : {board} }}"
        )
        lines.append(
            f"    assert claim op_by_{suffix} : std::world::observation::AssessedBy(assessment: {ass}, assessor: {board}) {{ by : {board} }}"
        )
        lines.append(
            f"    assert claim op_v_{suffix} : std::world::observation::AssessmentValue(assessment: {ass}, assessment_value: $AssessmentFavorable) {{ by : {board} }}"
        )

    meta = {
        "op": op,
        "ctrl": ctrl,
        "board": board,
        "basis": basis,
        "ass": ass,
        "purp": purp,
        "datum0": data_atoms[0],
        "subj0": subj_atoms[0],
        "consent0": consent,
        "t_grant": t_grant,
        "t_eval": t_eval,
        "use_consent": "1" if use_consent else "0",
    }
    return lines, meta


def verify_no_self_attestation(formasl: str, priv_path: str, priv_ver: str, seed: int, trials: int) -> tuple[bool, str]:
    """Invariant 1: no admission without party-situated standing, valid scope, unrevoked competence, and no rival datum closure."""
    rng = random.Random(f"{seed}:no_self_attestation")
    mod = "prop::inv1::self_attestation"
    with tempfile.TemporaryDirectory() as d:
        manifest = setup_temp_package(d, "prop.inv1", priv_path, priv_ver, mod, formasl)
        for t in range(trials):
            mode = rng.choice([
                "missing_standing",
                "foreign_standing",
                "wrong_basis_scope",
                "wrong_closure_scope",
                "revoked_basis",
                "revoked_closure",
                "cross_org_datum_closure",
            ])
            kwargs: dict = {"use_supervisory": False}
            extra_claims: list[str] = []
            if mode == "missing_standing":
                kwargs["omit_standing"] = True
            elif mode == "foreign_standing":
                kwargs["foreign_standing"] = True
            elif mode == "wrong_basis_scope":
                kwargs["wrong_scope"] = "basis"
                kwargs["use_consent"] = False
            elif mode == "wrong_closure_scope":
                kwargs["wrong_scope"] = "closure"
            elif mode == "revoked_basis":
                kwargs["revoke_scope"] = "$ScopeBasisAssessment"
                kwargs["use_consent"] = False
            elif mode == "revoked_closure":
                kwargs["revoke_scope"] = "$ScopeWorldClosure"
            elif mode == "cross_org_datum_closure":
                kwargs["drop_closures"] = {"$UniverseDatumSubjects"}

            claims, meta = generate_valid_lgpd_claims(rng, f"t{t}", **kwargs)
            if mode == "cross_org_datum_closure":
                rival_board = f"$rival_board_{t}"
                rival_ctrl = f"$rival_ctrl_{t}"
                extra_claims = [
                    f"    assert claim rb_cl_{t} : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: {rival_board}, scope: $ScopeWorldClosure) {{ by : $reg }}",
                    f"    assert claim rb_st_{t} : forma::privacy::core::foundation::AuthorityStandingForParty(authority: {rival_board}, governed_party: {rival_ctrl}) {{ by : $reg }}",
                    f"    assert claim rb_dc_{t} : forma::privacy::core::foundation::WorldClosureAttestation(target: {meta['datum0']}, universe: $UniverseDatumSubjects, authority: {rival_board}, closure_basis: $rcb_{t}) {{ by : {rival_board} }}",
                ]
            fsl = "\n".join(header_lines(mod) + claims + extra_claims + footer_tripartition_infer(meta["op"]) + ["}"])
            write_trial_source(d, fsl)

            auth = run_app(formasl, manifest, "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation", 500_000, arg=f"op={meta['op']}")
            if auth["status"] != "DENIED":
                return False, f"trial={t} mode={mode}: expected DENIED, got {auth['status']}"

            diag = run_app(formasl, manifest, "DiagTripartition", 500_000)
            if diag["status"] != "FIXPOINT_REACHED":
                return False, f"trial={t} mode={mode}: diag status={diag['status']}"
            counts = [goal_count(diag, i) for i in range(3)]
            if counts[0] != 0 or sum(counts) != 1:
                return False, f"trial={t} mode={mode}: expected tripartition (0,*,*) summing to 1, got {counts}"
    return True, f"{trials}/{trials} passed"


def generate_valid_gdpr_claims(
    rng: random.Random,
    suffix: str,
    drop_closures: set[str] | None = None,
) -> tuple[list[str], dict[str, str]]:
    """Generate randomized valid (or open-world) EU GDPR Art. 6(1) claims."""
    drop_closures = drop_closures or set()
    op = f"$eop_{suffix}"
    ctrl = f"$ectrl_{suffix}"
    board = f"$eboard_{suffix}"
    basis = f"$ebasis_{suffix}"
    perm = f"$eperm_{suffix}"
    ass = f"$eass_{suffix}"
    purp = f"$epurp_{suffix}"
    datum = f"$ed_{suffix}"
    subj = f"$es_{suffix}"
    kind = rng.choice(["$GdprArt6bContract", "$GdprArt6cLegalObligation", "$GdprArt6fLegitimateInterests"])

    lines = [
        f"    assert claim erc_{suffix} : forma::privacy::core::foundation::RoleDesignatesController(privacy_role: $role_controller) {{ by : $reg }}",
        f"    assert claim eab_{suffix} : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: {board}, scope: $ScopeBasisAssessment) {{ by : $reg }}",
        f"    assert claim eac_{suffix} : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: {board}, scope: $ScopeWorldClosure) {{ by : $reg }}",
        f"    assert claim eas_{suffix} : forma::privacy::core::foundation::AuthorityStandingForParty(authority: {board}, governed_party: {ctrl}) {{ by : $reg }}",
        f"    assert claim eds_{suffix} : forma::privacy::core::data::RelatesToDataSubject(datum: {datum}, subject: {subj}) {{ by : $reg }}",
        f"    assert claim edp_{suffix} : forma::privacy::core::processing::DatumBoundToPurpose(datum: {datum}, purpose: {purp}) {{ by : $reg }}",
        f"    assert claim eor_{suffix} : forma::privacy::core::foundation::ScopedPrivacyRole(holder: {ctrl}, privacy_role: $role_controller, operation: {op}) {{ by : $reg }}",
        f"    assert claim eod_{suffix} : forma::privacy::core::processing::OperationProcessesDatum(operation: {op}, datum: {datum}) {{ by : $reg }}",
        f"    assert claim eopu_{suffix} : forma::privacy::core::processing::OperationHasPurpose(operation: {op}, purpose: {purp}) {{ by : $reg }}",
        f"    assert claim eob_{suffix} : forma::privacy::core::foundation::BasisClaimedForOperation(operation: {op}, basis: {basis}, permission: {perm}) {{ by : $comp }}",
        f"    assert claim eok_{suffix} : forma::privacy::core::basis::BasisHasKind(basis: {basis}, kind: {kind}) {{ by : $comp }}",
        f"    assert claim eos_{suffix} : forma::privacy::core::basis::BasisSupportedByAssessment(basis: {basis}, operation: {op}, assessment: {ass}) {{ by : {board} }}",
        f"    assert claim eoby_{suffix} : std::world::observation::AssessedBy(assessment: {ass}, assessor: {board}) {{ by : {board} }}",
        f"    assert claim eov_{suffix} : std::world::observation::AssessmentValue(assessment: {ass}, assessment_value: $AssessmentFavorable) {{ by : {board} }}",
    ]
    if "$UniverseDatumSubjects" not in drop_closures:
        lines.append(
            f"    assert claim edc_{suffix} : forma::privacy::core::foundation::WorldClosureAttestation(target: {datum}, universe: $UniverseDatumSubjects, authority: {board}, closure_basis: $ecbd_{suffix}) {{ by : {board} }}"
        )
    for cname, uni in [
        ("od", "$UniverseOperationData"),
        ("os", "$UniverseOperationSubjects"),
        ("op", "$UniverseOperationPurposes"),
    ]:
        if uni not in drop_closures:
            lines.append(
                f"    assert claim eoc_{cname}_{suffix} : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: {uni}, authority: {board}, closure_basis: $ecbo_{cname}_{suffix}) {{ by : {board} }}"
            )
    return lines, {"op": op, "ctrl": ctrl, "board": board, "basis": basis, "datum": datum, "subj": subj, "purp": purp}


def generate_valid_pipl_transfer_claims(
    rng: random.Random,
    suffix: str,
    drop_transfer_closure: bool = False,
    drop_op_closures: set[str] | None = None,
) -> tuple[list[str], dict[str, str]]:
    """Generate randomized valid (or open-transfer / open-op) PIPL Art. 13(2) + Cap. III claims."""
    drop_op_closures = drop_op_closures or set()
    op = f"$pop_{suffix}"
    tr = f"$ptr_{suffix}"
    ctrl = f"$pctrl_{suffix}"
    board = f"$pboard_{suffix}"
    basis = f"$pbasis_{suffix}"
    perm = f"$pperm_{suffix}"
    ass = f"$pass_{suffix}"
    purp = f"$ppurp_{suffix}"
    datum = f"$pd_{suffix}"
    subj = f"$ps_{suffix}"
    t_tx = f"$pt_tx_{suffix}"
    mech = f"$pmech_{suffix}"

    lines = [
        f"    assert claim prc_{suffix} : forma::privacy::core::foundation::RoleDesignatesController(privacy_role: $role_controller) {{ by : $reg }}",
        f"    assert claim pab_{suffix} : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: {board}, scope: $ScopeBasisAssessment) {{ by : $reg }}",
        f"    assert claim pac_{suffix} : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: {board}, scope: $ScopeWorldClosure) {{ by : $reg }}",
        f"    assert claim pas_{suffix} : forma::privacy::core::foundation::AuthorityStandingForParty(authority: {board}, governed_party: {ctrl}) {{ by : $reg }}",
        f"    assert claim pds_{suffix} : forma::privacy::core::data::RelatesToDataSubject(datum: {datum}, subject: {subj}) {{ by : $reg }}",
        f"    assert claim pdp_{suffix} : forma::privacy::core::processing::DatumBoundToPurpose(datum: {datum}, purpose: {purp}) {{ by : $reg }}",
        f"    assert claim por_{suffix} : forma::privacy::core::foundation::ScopedPrivacyRole(holder: {ctrl}, privacy_role: $role_controller, operation: {op}) {{ by : $reg }}",
        f"    assert claim pod_{suffix} : forma::privacy::core::processing::OperationProcessesDatum(operation: {op}, datum: {datum}) {{ by : $reg }}",
        f"    assert claim popu_{suffix} : forma::privacy::core::processing::OperationHasPurpose(operation: {op}, purpose: {purp}) {{ by : $reg }}",
        f"    assert claim pob_{suffix} : forma::privacy::core::foundation::BasisClaimedForOperation(operation: {op}, basis: {basis}, permission: {perm}) {{ by : $comp }}",
        f"    assert claim pok_{suffix} : forma::privacy::core::basis::BasisHasKind(basis: {basis}, kind: $PiplArt13_2_ContractOrHr) {{ by : $comp }}",
        f"    assert claim pos_{suffix} : forma::privacy::core::basis::BasisSupportedByAssessment(basis: {basis}, operation: {op}, assessment: {ass}) {{ by : {board} }}",
        f"    assert claim poby_{suffix} : std::world::observation::AssessedBy(assessment: {ass}, assessor: {board}) {{ by : {board} }}",
        f"    assert claim pov_{suffix} : std::world::observation::AssessmentValue(assessment: {ass}, assessment_value: $AssessmentFavorable) {{ by : {board} }}",
        f"    assert claim ptrf_{suffix} : forma::privacy::core::disclosure::TransferForOperation(transfer: {tr}, operation: {op}) {{ by : $reg }}",
        f"    assert claim ptrt_{suffix} : forma::privacy::core::disclosure::TransferOccurredAt(transfer: {tr}, occurred_at: {t_tx}) {{ by : $tlog }}",
        f"    assert claim ptrn_{suffix} : forma::privacy::cn::pipl::rights_transfers_pipia::PiplTransferArt39NoticeProvided(transfer: {tr}) {{ by : $comp }}",
        f"    assert claim pia_{suffix} : forma::privacy::obligations::lifecycle::ImpactAssessmentCompletedClaimed(operation: {op}, assessment: $pass_ia_{suffix}) {{ by : $comp }}",
        f"    assert claim piaby_{suffix} : std::world::observation::AssessedBy(assessment: $pass_ia_{suffix}, assessor: {board}) {{ by : {board} }}",
        f"    assert claim piav_{suffix} : std::world::observation::AssessmentValue(assessment: $pass_ia_{suffix}, assessment_value: $AssessmentFavorable) {{ by : {board} }}",
    ]
    if "$UniverseDatumSubjects" not in drop_op_closures:
        lines.append(
            f"    assert claim pdc_{suffix} : forma::privacy::core::foundation::WorldClosureAttestation(target: {datum}, universe: $UniverseDatumSubjects, authority: {board}, closure_basis: $pcbd_{suffix}) {{ by : {board} }}"
        )
    for cname, uni in [
        ("od", "$UniverseOperationData"),
        ("os", "$UniverseOperationSubjects"),
        ("op", "$UniverseOperationPurposes"),
    ]:
        if uni not in drop_op_closures:
            lines.append(
                f"    assert claim poc_{cname}_{suffix} : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: {uni}, authority: {board}, closure_basis: $pcbo_{cname}_{suffix}) {{ by : {board} }}"
            )
    if rng.choice([True, False]) or not drop_transfer_closure:
        lines.append(
            f"    assert claim ptrm_{suffix} : forma::privacy::cn::pipl::rights_transfers_pipia::PiplCacStandardContractFiled(transfer: {tr}, mechanism: {mech}) {{ by : $comp }}"
        )
    else:
        lines.append(
            f"    assert claim ptrm_{suffix} : forma::privacy::cn::pipl::rights_transfers_pipia::PiplCacCertificationObtained(transfer: {tr}, mechanism: {mech}) {{ by : $comp }}"
        )
    if not drop_transfer_closure:
        lines.append(
            f"    assert claim ptrc_{suffix} : forma::privacy::core::foundation::WorldClosureAttestation(target: {tr}, universe: $UniverseTransferConditions, authority: {board}, closure_basis: $pcbtr_{suffix}) {{ by : {board} }}"
        )
    return lines, {"op": op, "tr": tr, "mech": mech, "board": board, "basis": basis, "datum": datum}


def generate_valid_ccpa_claims(
    rng: random.Random,
    suffix: str,
    sale_or_sharing: bool = True,
    drop_closures: set[str] | None = None,
    omit_eval_time: bool = False,
) -> tuple[list[str], dict[str, str]]:
    """Generate randomized valid (or open-world) CCPA/CPRA operation claims."""
    drop_closures = drop_closures or set()
    op = f"$cop_{suffix}"
    biz = f"$cbiz_{suffix}"
    board = f"$cboard_{suffix}"
    ass = f"$cass_{suffix}"
    purp = f"$cpurp_{suffix}"
    datum = f"$cd_{suffix}"
    subj = f"$cs_{suffix}"
    t0 = f"$ct0_{suffix}"
    t_eval = f"$ct_eval_{suffix}"

    lines = [
        f"    assert claim crc_{suffix} : forma::privacy::core::foundation::RoleDesignatesController(privacy_role: $role_controller) {{ by : $reg }}",
        f"    assert claim cthr_{suffix} : forma::privacy::us::ca::ccpa::governance::CcpaBusinessMeetsThreshold(business: {biz}, threshold_kind: $CcpaThresholdRevenue26_625M) {{ by : $reg }}",
        f"    assert claim cab_{suffix} : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: {board}, scope: $ScopeBasisAssessment) {{ by : $reg }}",
        f"    assert claim cac_{suffix} : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: {board}, scope: $ScopeWorldClosure) {{ by : $reg }}",
        f"    assert claim cas_{suffix} : forma::privacy::core::foundation::AuthorityStandingForParty(authority: {board}, governed_party: {biz}) {{ by : $reg }}",
        f"    assert claim cds_{suffix} : forma::privacy::core::data::RelatesToDataSubject(datum: {datum}, subject: {subj}) {{ by : $reg }}",
        f"    assert claim cdp_{suffix} : forma::privacy::core::processing::DatumBoundToPurpose(datum: {datum}, purpose: {purp}) {{ by : $reg }}",
        f"    assert claim cor_{suffix} : forma::privacy::core::foundation::ScopedPrivacyRole(holder: {biz}, privacy_role: $role_controller, operation: {op}) {{ by : $reg }}",
        f"    assert claim cod_{suffix} : forma::privacy::core::processing::OperationProcessesDatum(operation: {op}, datum: {datum}) {{ by : $reg }}",
        f"    assert claim copu_{suffix} : forma::privacy::core::processing::OperationHasPurpose(operation: {op}, purpose: {purp}) {{ by : $reg }}",
    ]
    if not omit_eval_time:
        lines.append(
            f"    assert claim coet_{suffix} : forma::privacy::core::processing::OperationEvaluationTime(operation: {op}, evaluated_at: {t_eval}) {{ by : $clock }}"
        )
    lines.extend([
        f"    assert claim cnt_{suffix} : forma::privacy::us::ca::ccpa::governance::CcpaNoticeAtCollectionClaimed(operation: {op}, assessment: {ass}) {{ by : $comp }}",
        f"    assert claim cby_{suffix} : std::world::observation::AssessedBy(assessment: {ass}, assessor: {board}) {{ by : {board} }}",
        f"    assert claim cv_{suffix} : std::world::observation::AssessmentValue(assessment: {ass}, assessment_value: $AssessmentFavorable) {{ by : {board} }}",
        f"    assert claim ctb_{suffix} : std::world::time::Before(earlier: {t0}, later: {t_eval}) {{ by : $clock }}",
    ])
    if "$UniverseDatumSubjects" not in drop_closures:
        lines.append(
            f"    assert claim cdc_{suffix} : forma::privacy::core::foundation::WorldClosureAttestation(target: {datum}, universe: $UniverseDatumSubjects, authority: {board}, closure_basis: $ccbd_{suffix}) {{ by : {board} }}"
        )
    for cname, uni in [
        ("od", "$UniverseOperationData"),
        ("os", "$UniverseOperationSubjects"),
        ("op", "$UniverseOperationPurposes"),
        ("oe", "$UniverseOperationEvalTimes"),
    ]:
        if uni not in drop_closures:
            lines.append(
                f"    assert claim coc_{cname}_{suffix} : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: {uni}, authority: {board}, closure_basis: $ccbo_{cname}_{suffix}) {{ by : {board} }}"
            )
    if sale_or_sharing:
        rel = rng.choice(["CcpaOperationInvolvesSale", "CcpaOperationInvolvesSharing"])
        lines.append(
            f"    assert claim css_{suffix} : forma::privacy::us::ca::ccpa::governance::{rel}(operation: {op}) {{ by : $reg }}"
        )
    return lines, {"op": op, "biz": biz, "subj": subj, "board": board, "ass": ass, "t0": t0, "t_eval": t_eval}


def verify_open_world_refusal(formasl: str, priv_path: str, priv_ver: str, seed: int, trials: int) -> tuple[bool, str]:
    """Invariant 2: dropping any canonical world closure (LGPD/PIPL/CCPA/transfer) forces DENIED."""
    rng = random.Random(f"{seed}:open_world_refusal")
    mod = "prop::inv2::open_world"
    with tempfile.TemporaryDirectory() as d:
        manifest = setup_temp_package(d, "prop.inv2", priv_path, priv_ver, mod, formasl)
        for t in range(trials):
            if t % 5 == 3:
                claims, meta = generate_valid_lgpd_claims(rng, f"t{t}", use_consent=False)
                tr = f"$tr_open_{t}"
                tr_claims = [
                    f"    assert claim ow_tr_f_{t} : forma::privacy::core::disclosure::TransferForOperation(transfer: {tr}, operation: {meta['op']}) {{ by : $reg }}",
                    f"    assert claim ow_tr_t_{t} : forma::privacy::core::disclosure::TransferOccurredAt(transfer: {tr}, occurred_at: $t_2026_03_01) {{ by : $tlog }}",
                    f"    assert claim ow_tr_j_{t} : forma::privacy::core::disclosure::TransferDestinationJurisdiction(transfer: {tr}, jurisdiction: $JurisdictionUS) {{ by : $reg }}",
                    f"    assert claim ow_tr_a_{t} : forma::privacy::br::anpd::cd_19_2024::Anpd19SccAdopted(transfer: {tr}, mechanism: $scc_{t}) {{ by : $legal }}",
                    f"    assert claim ow_tr_i_{t} : forma::privacy::br::anpd::cd_19_2024::Anpd19SccIntegralAnnexIIAttested(transfer: {tr}, mechanism: $scc_{t}) {{ by : $legal }}",
                ]
                fsl = "\n".join(
                    header_lines(
                        mod,
                        extra_imports=[
                            "forma::privacy::br::lgpd::minors_rights_transfers",
                            "forma::privacy::br::anpd::cd_19_2024",
                        ],
                    )
                    + claims
                    + tr_claims
                    + ["}"]
                )
                write_trial_source(d, fsl)
                auth_tr = run_app(formasl, manifest, "forma::privacy::br::anpd::cd_19_2024::AuthorizeAnpdTransferCompliance", 500_000, arg=f"transfer={tr}")
                auth_mech = run_app(formasl, manifest, "forma::privacy::br::lgpd::minors_rights_transfers::AuthorizeLgpdTransferMechanism", 500_000, arg=f"transfer={tr}")
                if auth_tr["status"] != "DENIED" or auth_mech["status"] != "DENIED":
                    return False, f"trial={t} scc without $UniverseTransferConditions: expected DENIED/DENIED, got {auth_tr['status']}/{auth_mech['status']}"
                continue

            if t % 5 == 4:
                sub = (t // 5) % 4
                if sub == 0:
                    claims, meta = generate_valid_pipl_transfer_claims(rng, f"t{t}", drop_transfer_closure=True)
                    fsl = "\n".join(
                        header_lines(
                            mod,
                            extra_imports=[
                                "forma::privacy::obligations::lifecycle",
                                "forma::privacy::cn::pipl::sources",
                                "forma::privacy::cn::pipl::legal_bases",
                                "forma::privacy::cn::pipl::rights_transfers_pipia",
                            ],
                        )
                        + claims
                        + ["}"]
                    )
                    write_trial_source(d, fsl)
                    auth_cn = run_app(
                        formasl,
                        manifest,
                        "forma::privacy::cn::pipl::rights_transfers_pipia::AuthorizePiplTransferOperation",
                        500_000,
                        arg=f"transfer={meta['tr']}",
                    )
                    if auth_cn["status"] != "DENIED":
                        return False, f"trial={t} pipl open transfer closure: expected DENIED, got {auth_cn['status']}"
                elif sub == 1:
                    ca_fault = rng.choice([
                        "$UniverseOperationData",
                        "$UniverseOperationPurposes",
                        "$UniverseOperationSubjects",
                        "$UniverseOperationEvalTimes",
                        "$UniverseDatumSubjects",
                        "omit_eval_time",
                    ])
                    if ca_fault == "omit_eval_time":
                        claims, meta = generate_valid_ccpa_claims(rng, f"t{t}", omit_eval_time=True)
                    else:
                        claims, meta = generate_valid_ccpa_claims(rng, f"t{t}", drop_closures={ca_fault})
                    fsl = "\n".join(
                        header_lines(
                            mod,
                            extra_imports=[
                                "forma::privacy::us::ca::ccpa::sources",
                                "forma::privacy::us::ca::ccpa::governance",
                                "forma::privacy::us::ca::ccpa::diagnostics",
                            ],
                        )
                        + claims
                        + footer_ccpa_tripartition_infer(meta["op"])
                        + ["}"]
                    )
                    write_trial_source(d, fsl)
                    auth_ca = run_app(
                        formasl,
                        manifest,
                        "forma::privacy::us::ca::ccpa::governance::AuthorizeCcpaOperation",
                        500_000,
                        arg=f"op={meta['op']}",
                    )
                    if auth_ca["status"] != "DENIED":
                        return False, f"trial={t} ccpa open world {ca_fault}: expected DENIED, got {auth_ca['status']}"
                    diag_ca = run_app(formasl, manifest, "DiagCcpaTripartition", 750_000)
                    counts = [goal_count(diag_ca, i) for i in range(3)]
                    if counts != [0, 0, 1]:
                        return False, f"trial={t} ccpa open world {ca_fault}: expected [0, 0, 1], got {counts}"
                elif sub == 2:
                    eu_fault = rng.choice([
                        "$UniverseOperationData",
                        "$UniverseOperationSubjects",
                        "$UniverseOperationPurposes",
                        "$UniverseDatumSubjects",
                    ])
                    claims, meta = generate_valid_gdpr_claims(rng, f"t{t}", drop_closures={eu_fault})
                    fsl = "\n".join(
                        header_lines(
                            mod,
                            extra_imports=[
                                "forma::privacy::eu::gdpr::sources",
                                "forma::privacy::eu::gdpr::legal_bases",
                                "forma::privacy::eu::gdpr::diagnostics",
                            ],
                        )
                        + claims
                        + footer_gdpr_tripartition_infer(meta["op"])
                        + ["}"]
                    )
                    write_trial_source(d, fsl)
                    auth_eu = run_app(
                        formasl,
                        manifest,
                        "forma::privacy::eu::gdpr::legal_bases::AuthorizeGdprOperation",
                        500_000,
                        arg=f"op={meta['op']}",
                    )
                    if auth_eu["status"] != "DENIED":
                        return False, f"trial={t} gdpr open world {eu_fault}: expected DENIED, got {auth_eu['status']}"
                    diag_eu = run_app(formasl, manifest, "DiagGdprTripartition", 750_000)
                    counts = [goal_count(diag_eu, i) for i in range(3)]
                    if counts != [0, 0, 1]:
                        return False, f"trial={t} gdpr open world {eu_fault}: expected [0, 0, 1], got {counts}"
                else:
                    cn_fault = rng.choice([
                        "$UniverseOperationData",
                        "$UniverseOperationSubjects",
                        "$UniverseOperationPurposes",
                        "$UniverseDatumSubjects",
                    ])
                    claims, meta = generate_valid_pipl_transfer_claims(rng, f"t{t}", drop_op_closures={cn_fault})
                    fsl = "\n".join(
                        header_lines(
                            mod,
                            extra_imports=[
                                "forma::privacy::obligations::lifecycle",
                                "forma::privacy::cn::pipl::sources",
                                "forma::privacy::cn::pipl::legal_bases",
                                "forma::privacy::cn::pipl::rights_transfers_pipia",
                                "forma::privacy::cn::pipl::diagnostics",
                            ],
                        )
                        + claims
                        + footer_pipl_tripartition_infer(meta["op"])
                        + ["}"]
                    )
                    write_trial_source(d, fsl)
                    auth_cn_op = run_app(
                        formasl,
                        manifest,
                        "forma::privacy::cn::pipl::legal_bases::AuthorizePiplOperation",
                        500_000,
                        arg=f"op={meta['op']}",
                    )
                    if auth_cn_op["status"] != "DENIED":
                        return False, f"trial={t} pipl op open world {cn_fault}: expected DENIED, got {auth_cn_op['status']}"
                    diag_cn = run_app(formasl, manifest, "DiagPiplTripartition", 750_000)
                    counts = [goal_count(diag_cn, i) for i in range(3)]
                    if counts != [0, 0, 1]:
                        return False, f"trial={t} pipl op open world {cn_fault}: expected [0, 0, 1], got {counts}"
                continue

            use_consent = rng.choice([False, True])
            pool = ["$UniverseOperationData", "$UniverseOperationSubjects", "$UniverseOperationPurposes", "$UniverseDatumSubjects"]
            if use_consent:
                pool.append("$UniverseOperationEvalTimes")
            k = rng.randint(1, len(pool))
            dropped = set(rng.sample(pool, k))

            claims, meta = generate_valid_lgpd_claims(rng, f"t{t}", use_consent=use_consent, drop_closures=dropped)
            fsl = "\n".join(header_lines(mod) + claims + footer_tripartition_infer(meta["op"]) + ["}"])
            write_trial_source(d, fsl)

            auth = run_app(formasl, manifest, "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation", 500_000, arg=f"op={meta['op']}")
            if auth["status"] != "DENIED":
                return False, f"trial={t} dropped={sorted(dropped)}: expected DENIED, got {auth['status']}"

            diag = run_app(formasl, manifest, "DiagTripartition", 500_000)
            if diag["status"] != "FIXPOINT_REACHED":
                return False, f"trial={t} dropped={sorted(dropped)}: diag status={diag['status']}"
            counts = [goal_count(diag, i) for i in range(3)]
            if counts != [0, 0, 1]:
                return False, f"trial={t} dropped={sorted(dropped)}: expected [0, 0, 1], got {counts}"
    return True, f"{trials}/{trials} passed"


def verify_precautionary_monotonicity(formasl: str, priv_path: str, priv_ver: str, seed: int, trials: int) -> tuple[bool, str]:
    """Invariant 3: adding adverse facts (LGPD/CCPA/PIPL) strictly moves GRANTED -> DENIED and never reverts."""
    rng = random.Random(f"{seed}:precautionary_monotonicity")
    mod = "prop::inv3::monotonicity"
    with tempfile.TemporaryDirectory() as d:
        manifest = setup_temp_package(d, "prop.inv3", priv_path, priv_ver, mod, formasl)
        for t in range(trials):
            if t % 5 == 3:
                # CCPA Sale/Sharing GPC & manual opt-out monotonicity + tripartition [1,0,0] -> [0,1,0]
                base_claims, meta = generate_valid_ccpa_claims(rng, f"ca{t}", sale_or_sharing=True)
                ccpa_imports = [
                    "forma::privacy::us::ca::ccpa::sources",
                    "forma::privacy::us::ca::ccpa::governance",
                    "forma::privacy::us::ca::ccpa::diagnostics",
                ]
                write_trial_source(d, "\n".join(header_lines(mod, extra_imports=ccpa_imports) + base_claims + footer_ccpa_tripartition_infer(meta["op"]) + ["}"]))
                base_auth = run_app(formasl, manifest, "forma::privacy::us::ca::ccpa::governance::AuthorizeCcpaOperation", 500_000, arg=f"op={meta['op']}")
                if base_auth["status"] != "GRANTED":
                    return False, f"trial={t} ccpa baseline expected GRANTED, got {base_auth['status']}"
                base_diag_ca = run_app(formasl, manifest, "DiagCcpaTripartition", 750_000)
                if [goal_count(base_diag_ca, i) for i in range(3)] != [1, 0, 0]:
                    return False, f"trial={t} ccpa baseline tripartition expected [1,0,0], got {[goal_count(base_diag_ca, i) for i in range(3)]}"

                mode_ca = rng.choice(["gpc", "manual_optout", "expired_notice"])
                if mode_ca == "gpc":
                    extra_ca = [
                        f"    assert claim ca_gpc_{t} : forma::privacy::us::ca::ccpa::governance::CcpaGpcSignalActiveForSubject(subject: {meta['subj']}, operation: {meta['op']}) {{ by : $browser_sig }}"
                    ]
                elif mode_ca == "manual_optout":
                    extra_ca = [
                        f"    assert claim ca_oo_{t} : forma::privacy::us::ca::ccpa::governance::CcpaConsumerOptedOutOfSaleSharing(subject: {meta['subj']}, business: {meta['biz']}, opted_out_at: {meta['t0']}) {{ by : $clog }}"
                    ]
                else:
                    extra_ca = [
                        f"    assert claim ca_nvi_{t} : forma::privacy::core::foundation::AssessmentValidityInterval(assessment: {meta['ass']}, validity_interval: $vi_ca_expired_{t}) {{ by : $reg }}"
                    ]
                write_trial_source(d, "\n".join(header_lines(mod, extra_imports=ccpa_imports) + base_claims + extra_ca + footer_ccpa_tripartition_infer(meta["op"]) + ["}"]))
                pert_auth = run_app(formasl, manifest, "forma::privacy::us::ca::ccpa::governance::AuthorizeCcpaOperation", 500_000, arg=f"op={meta['op']}")
                if pert_auth["status"] != "DENIED":
                    return False, f"trial={t} ccpa mode={mode_ca}: expected DENIED, got {pert_auth['status']}"
                pert_diag_ca = run_app(formasl, manifest, "DiagCcpaTripartition", 750_000)
                if [goal_count(pert_diag_ca, i) for i in range(3)] != [0, 1, 0]:
                    return False, f"trial={t} ccpa mode={mode_ca} tripartition expected [0,1,0], got {[goal_count(pert_diag_ca, i) for i in range(3)]}"
                continue

            if t % 5 == 4:
                if (t // 5) % 2 == 0:
                    # PIPL transfer & operation monotonicity + tripartition [1,0,0] -> [0,1,0]
                    base_claims, meta = generate_valid_pipl_transfer_claims(rng, f"cn{t}", drop_transfer_closure=False)
                    pipl_imports = [
                        "forma::privacy::obligations::lifecycle",
                        "forma::privacy::cn::pipl::sources",
                        "forma::privacy::cn::pipl::legal_bases",
                        "forma::privacy::cn::pipl::rights_transfers_pipia",
                        "forma::privacy::cn::pipl::diagnostics",
                    ]
                    write_trial_source(d, "\n".join(header_lines(mod, extra_imports=pipl_imports) + base_claims + footer_pipl_tripartition_infer(meta["op"]) + ["}"]))
                    base_auth = run_app(formasl, manifest, "forma::privacy::cn::pipl::rights_transfers_pipia::AuthorizePiplTransferOperation", 500_000, arg=f"transfer={meta['tr']}")
                    if base_auth["status"] != "GRANTED":
                        return False, f"trial={t} pipl baseline expected GRANTED, got {base_auth['status']}"
                    base_diag_cn = run_app(formasl, manifest, "DiagPiplTripartition", 750_000)
                    if [goal_count(base_diag_cn, i) for i in range(3)] != [1, 0, 0]:
                        return False, f"trial={t} pipl baseline tripartition expected [1,0,0], got {[goal_count(base_diag_cn, i) for i in range(3)]}"

                    mode_cn = rng.choice(["ciio", "important_data", "threshold", "modified_scc", "revoked_mech", "op_prohibited", "purpose_creep"])
                    if mode_cn == "ciio":
                        extra_cn = [f"    assert claim cn_esc_{t} : forma::privacy::cn::pipl::rights_transfers_pipia::PiplTransferOriginatorIsCIIO(transfer: {meta['tr']}) {{ by : $reg }}"]
                    elif mode_cn == "important_data":
                        extra_cn = [f"    assert claim cn_esc_{t} : forma::privacy::cn::pipl::rights_transfers_pipia::PiplTransferInvolvesImportantData(transfer: {meta['tr']}) {{ by : $reg }}"]
                    elif mode_cn == "threshold":
                        extra_cn = [f"    assert claim cn_esc_{t} : forma::privacy::cn::pipl::rights_transfers_pipia::PiplTransferReachesSecurityAssessmentThreshold(transfer: {meta['tr']}) {{ by : $reg }}"]
                    elif mode_cn == "modified_scc":
                        extra_cn = [f"    assert claim cn_esc_{t} : forma::privacy::cn::pipl::rights_transfers_pipia::PiplCacStandardContractModified(transfer: {meta['tr']}, mechanism: {meta['mech']}) {{ by : {meta['board']} }}"]
                    elif mode_cn == "revoked_mech":
                        extra_cn = [f"    assert claim cn_esc_{t} : forma::privacy::cn::pipl::rights_transfers_pipia::PiplTransferMechanismRevokedOrExpired(transfer: {meta['tr']}, mechanism: {meta['mech']}) {{ by : $reg }}"]
                    elif mode_cn == "op_prohibited":
                        extra_cn = [f"    assert claim cn_esc_{t} : forma::privacy::core::basis::OperationProhibited(operation: {meta['op']}, prohibition_basis: $cn_proh_{t}) {{ by : $cac }}"]
                    else:
                        extra_cn = [f"    assert claim cn_esc_{t} : forma::privacy::core::processing::OperationHasPurpose(operation: {meta['op']}, purpose: $cn_creep_{t}) {{ by : $reg }}"]
                    write_trial_source(d, "\n".join(header_lines(mod, extra_imports=pipl_imports) + base_claims + extra_cn + footer_pipl_tripartition_infer(meta["op"]) + ["}"]))
                    pert_auth = run_app(formasl, manifest, "forma::privacy::cn::pipl::rights_transfers_pipia::AuthorizePiplTransferOperation", 500_000, arg=f"transfer={meta['tr']}")
                    if pert_auth["status"] != "DENIED":
                        return False, f"trial={t} pipl mode={mode_cn}: expected DENIED, got {pert_auth['status']}"
                    if mode_cn in {"op_prohibited", "purpose_creep"}:
                        pert_diag_cn = run_app(formasl, manifest, "DiagPiplTripartition", 750_000)
                        if [goal_count(pert_diag_cn, i) for i in range(3)] != [0, 1, 0]:
                            return False, f"trial={t} pipl mode={mode_cn} tripartition expected [0,1,0], got {[goal_count(pert_diag_cn, i) for i in range(3)]}"
                else:
                    # EU GDPR monotonicity + tripartition [1,0,0] -> [0,1,0]
                    base_claims, meta = generate_valid_gdpr_claims(rng, f"eu{t}")
                    eu_imports = [
                        "forma::privacy::eu::gdpr::sources",
                        "forma::privacy::eu::gdpr::legal_bases",
                        "forma::privacy::eu::gdpr::diagnostics",
                    ]
                    write_trial_source(d, "\n".join(header_lines(mod, extra_imports=eu_imports) + base_claims + footer_gdpr_tripartition_infer(meta["op"]) + ["}"]))
                    base_auth = run_app(formasl, manifest, "forma::privacy::eu::gdpr::legal_bases::AuthorizeGdprOperation", 500_000, arg=f"op={meta['op']}")
                    if base_auth["status"] != "GRANTED":
                        return False, f"trial={t} gdpr baseline expected GRANTED, got {base_auth['status']}"
                    base_diag_eu = run_app(formasl, manifest, "DiagGdprTripartition", 750_000)
                    if [goal_count(base_diag_eu, i) for i in range(3)] != [1, 0, 0]:
                        return False, f"trial={t} gdpr baseline tripartition expected [1,0,0], got {[goal_count(base_diag_eu, i) for i in range(3)]}"

                    mode_eu = rng.choice(["basis_prohibited", "op_prohibited", "purpose_creep", "missing_art9"])
                    if mode_eu == "basis_prohibited":
                        extra_eu = [f"    assert claim eu_m_{t} : forma::privacy::core::basis::BasisProhibitedForOperation(basis: {meta['basis']}, operation: {meta['op']}) {{ by : $edpb }}"]
                    elif mode_eu == "op_prohibited":
                        extra_eu = [f"    assert claim eu_m_{t} : forma::privacy::core::basis::OperationProhibited(operation: {meta['op']}, prohibition_basis: $eu_proh_{t}) {{ by : $edpb }}"]
                    elif mode_eu == "purpose_creep":
                        extra_eu = [f"    assert claim eu_m_{t} : forma::privacy::core::processing::OperationHasPurpose(operation: {meta['op']}, purpose: $eu_creep_{t}) {{ by : $reg }}"]
                    else:
                        extra_eu = [f"    assert claim eu_m_{t} : forma::privacy::core::data::DatumSensitivityInScheme(datum: {meta['datum']}, category: $GdprCatHealth, scheme: $GdprSpecialCategoryScheme) {{ by : $reg }}"]
                    write_trial_source(d, "\n".join(header_lines(mod, extra_imports=eu_imports) + base_claims + extra_eu + footer_gdpr_tripartition_infer(meta["op"]) + ["}"]))
                    pert_auth = run_app(formasl, manifest, "forma::privacy::eu::gdpr::legal_bases::AuthorizeGdprOperation", 500_000, arg=f"op={meta['op']}")
                    if pert_auth["status"] != "DENIED":
                        return False, f"trial={t} gdpr mode={mode_eu}: expected DENIED, got {pert_auth['status']}"
                    pert_diag_eu = run_app(formasl, manifest, "DiagGdprTripartition", 750_000)
                    if [goal_count(pert_diag_eu, i) for i in range(3)] != [0, 1, 0]:
                        return False, f"trial={t} gdpr mode={mode_eu} tripartition expected [0,1,0], got {[goal_count(pert_diag_eu, i) for i in range(3)]}"
                continue

            use_consent = rng.choice([False, True])
            base_claims, meta = generate_valid_lgpd_claims(rng, f"t{t}", use_consent=use_consent)
            base_fsl = "\n".join(header_lines(mod) + base_claims + footer_tripartition_infer(meta["op"]) + ["}"])
            write_trial_source(d, base_fsl)

            base_auth = run_app(formasl, manifest, "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation", 500_000, arg=f"op={meta['op']}")
            if base_auth["status"] != "GRANTED":
                return False, f"trial={t} baseline expected GRANTED, got {base_auth['status']}"

            # Build adverse perturbation
            pert_choices = [
                "basis_disputed",
                "basis_prohibited",
                "operation_prohibited",
                "purpose_creep",
                "sensitive_smuggle",
            ]
            if not use_consent:
                pert_choices.extend(["unfavorable_conflict", "inconclusive_conflict"])
            else:
                pert_choices.append("consent_revoked")

            pert = rng.choice(pert_choices)
            extra = []
            op = meta["op"]
            board = meta["board"]
            basis = meta["basis"]
            if pert == "unfavorable_conflict":
                ass2 = f"$ass2_{t}"
                extra = [
                    f"    assert claim p_{t}_s : forma::privacy::core::basis::BasisSupportedByAssessment(basis: {basis}, operation: {op}, assessment: {ass2}) {{ by : {board} }}",
                    f"    assert claim p_{t}_by : std::world::observation::AssessedBy(assessment: {ass2}, assessor: {board}) {{ by : {board} }}",
                    f"    assert claim p_{t}_v : std::world::observation::AssessmentValue(assessment: {ass2}, assessment_value: $AssessmentUnfavorable) {{ by : {board} }}",
                ]
            elif pert == "inconclusive_conflict":
                ass2 = f"$ass2_{t}"
                extra = [
                    f"    assert claim p_{t}_s : forma::privacy::core::basis::BasisSupportedByAssessment(basis: {basis}, operation: {op}, assessment: {ass2}) {{ by : {board} }}",
                    f"    assert claim p_{t}_by : std::world::observation::AssessedBy(assessment: {ass2}, assessor: {board}) {{ by : {board} }}",
                    f"    assert claim p_{t}_v : std::world::observation::AssessmentValue(assessment: {ass2}, assessment_value: $AssessmentInconclusive) {{ by : {board} }}",
                ]
            elif pert == "basis_disputed":
                extra = [
                    f"    assert claim p_{t}_bd : forma::privacy::core::basis::BasisDisputedClaim(basis: {basis}, operation: {op}) {{ by : $auditor }}",
                ]
            elif pert == "basis_prohibited":
                extra = [
                    f"    assert claim p_{t}_bp : forma::privacy::core::basis::BasisProhibitedForOperation(basis: {basis}, operation: {op}) {{ by : $anpd }}",
                ]
            elif pert == "operation_prohibited":
                extra = [
                    f"    assert claim p_{t}_op : forma::privacy::core::basis::OperationProhibited(operation: {op}, prohibition_basis: $proh_statute_{t}) {{ by : $anpd }}",
                ]
            elif pert == "purpose_creep":
                extra = [
                    f"    assert claim p_{t}_pc : forma::privacy::core::processing::OperationHasPurpose(operation: {op}, purpose: $purp_creep_{t}) {{ by : $reg }}",
                ]
            elif pert == "sensitive_smuggle":
                extra = [
                    f"    assert claim p_{t}_sens : forma::privacy::core::data::DatumSensitivityInScheme(datum: {meta['datum0']}, category: $LgpdCategoryHealth, scheme: $LgpdSensitiveCategoryScheme) {{ by : $reg }}",
                    f"    assert claim p_{t}_sb : forma::privacy::core::foundation::BasisClaimedForOperation(operation: {op}, basis: $b_li_{t}, permission: $pm_li_{t}) {{ by : $comp }}",
                    f"    assert claim p_{t}_sk : forma::privacy::core::basis::BasisHasKind(basis: $b_li_{t}, kind: $LgpdArt7LegitimateInterest) {{ by : $comp }}",
                ]
            elif pert == "consent_revoked":
                t_rev = f"$t_rev_{t}"
                extra = [
                    f"    assert claim p_{t}_cr : forma::privacy::core::basis::ConsentRevoked(consent: {meta['consent0']}, subject: {meta['subj0']}, revoked_at: {t_rev}) {{ by : {meta['subj0']} }}",
                    f"    assert claim p_{t}_cb : std::world::time::Before(earlier: {t_rev}, later: {meta['t_eval']}) {{ by : $time_reg }}",
                ]

            pert_fsl = "\n".join(header_lines(mod) + base_claims + extra + footer_tripartition_infer(op) + ["}"])
            write_trial_source(d, pert_fsl)

            pert_auth = run_app(formasl, manifest, "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation", 500_000, arg=f"op={op}")
            if pert_auth["status"] != "DENIED":
                return False, f"trial={t} pert={pert}: expected DENIED after adverse injection, got {pert_auth['status']}"

            diag = run_app(formasl, manifest, "DiagTripartition", 500_000)
            counts = [goal_count(diag, i) for i in range(3)]
            if counts[0] != 0 or sum(counts) != 1:
                return False, f"trial={t} pert={pert}: expected tripartition [0,*,*] summing to 1, got {counts}"

            # Even if an unassessed/extra benign claim is subsequently added, DENIED cannot flip back to GRANTED
            if pert in {"operation_prohibited", "purpose_creep", "sensitive_smuggle"}:
                extra2 = [
                    f"    assert claim p_{t}_eb : forma::privacy::core::foundation::BasisClaimedForOperation(operation: {op}, basis: $b_extra_{t}, permission: $pm_extra_{t}) {{ by : $comp }}",
                    f"    assert claim p_{t}_ek : forma::privacy::core::basis::BasisHasKind(basis: $b_extra_{t}, kind: $LgpdArt7ContractExecution) {{ by : $comp }}",
                    f"    assert claim p_{t}_es : forma::privacy::core::basis::BasisSupportedByAssessment(basis: $b_extra_{t}, operation: {op}, assessment: $ass_extra_{t}) {{ by : {board} }}",
                    f"    assert claim p_{t}_ey : std::world::observation::AssessedBy(assessment: $ass_extra_{t}, assessor: {board}) {{ by : {board} }}",
                    f"    assert claim p_{t}_ev : std::world::observation::AssessmentValue(assessment: $ass_extra_{t}, assessment_value: $AssessmentFavorable) {{ by : {board} }}",
                ]
                pert2_fsl = "\n".join(header_lines(mod) + base_claims + extra + extra2 + footer_tripartition_infer(op) + ["}"])
                write_trial_source(d, pert2_fsl)
                pert2_auth = run_app(formasl, manifest, "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation", 500_000, arg=f"op={op}")
                if pert2_auth["status"] != "DENIED":
                    return False, f"trial={t} pert={pert}+extra: reverted to {pert2_auth['status']}"

    return True, f"{trials}/{trials} passed"


def verify_scenario_baseline_isolation(formasl: str, priv_path: str, priv_ver: str, seed: int, trials: int) -> tuple[bool, str]:
    """Invariant 4: masking $AnpdRes32Instrument in scenario never leaks back into baseline authority."""
    rng = random.Random(f"{seed}:scenario_isolation")
    mod = "prop::inv4::scenario_iso"
    with tempfile.TemporaryDirectory() as d:
        manifest = setup_temp_package(d, "prop.inv4", priv_path, priv_ver, mod, formasl)
        for t in range(trials):
            jur = rng.choice([
                "$JurisdictionEU",
                "$JurisdictionEU_Institutions_Reg2018_1725",
                "$JurisdictionEEA_Iceland",
                "$JurisdictionEEA_Liechtenstein",
                "$JurisdictionEEA_Norway",
            ])
            ctrl = f"$sctrl_{t}"
            board = f"$sboard_{t}"
            op = f"sop_{t}"
            tr = f"str_{t}"
            d_atom = f"$sd_{t}"
            s_atom = f"$ss_{t}"
            purp = f"$spurp_{t}"
            basis = f"$sbasis_{t}"
            ass = f"$sass_{t}"
            t_tx = f"$st_tx_{t}"
            basis_kind = rng.choice(["$LgpdArt7LegalObligation", "$LgpdArt7ContractExecution"])

            lines = header_lines(
                mod,
                extra_imports=[
                    "forma::privacy::br::lgpd::minors_rights_transfers",
                    "forma::privacy::br::anpd::cd_19_2024",
                    "forma::privacy::br::anpd::cd_32_2026",
                ],
            ) + [
                f"    assert claim rc_{t} : forma::privacy::core::foundation::RoleDesignatesController(privacy_role: $role_controller) {{ by : $reg }}",
                f"    assert claim ab_{t} : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: {board}, scope: $ScopeBasisAssessment) {{ by : $reg }}",
                f"    assert claim ac_{t} : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: {board}, scope: $ScopeWorldClosure) {{ by : $reg }}",
                f"    assert claim ast_{t} : forma::privacy::core::foundation::AuthorityStandingForParty(authority: {board}, governed_party: {ctrl}) {{ by : $reg }}",
                f"    assert claim tt_{t} : std::world::time::TemporalContains(container: $interval_2026_01_27_onward, contained: {t_tx}) {{ by : $time_reg }}",
                f"    assert claim ds_{t} : forma::privacy::core::data::RelatesToDataSubject(datum: {d_atom}, subject: {s_atom}) {{ by : $reg }}",
                f"    assert claim dp_{t} : forma::privacy::core::processing::DatumBoundToPurpose(datum: {d_atom}, purpose: {purp}) {{ by : $reg }}",
                f"    assert claim dc_{t} : forma::privacy::core::foundation::WorldClosureAttestation(target: {d_atom}, universe: $UniverseDatumSubjects, authority: {board}, closure_basis: $scbd_{t}) {{ by : {board} }}",
                f"    assert claim or_{t} : forma::privacy::core::foundation::ScopedPrivacyRole(holder: {ctrl}, privacy_role: $role_controller, operation: ${op}) {{ by : $reg }}",
                f"    assert claim od_{t} : forma::privacy::core::processing::OperationProcessesDatum(operation: ${op}, datum: {d_atom}) {{ by : $reg }}",
                f"    assert claim opu_{t} : forma::privacy::core::processing::OperationHasPurpose(operation: ${op}, purpose: {purp}) {{ by : $reg }}",
                f"    assert claim ocd_{t} : forma::privacy::core::foundation::WorldClosureAttestation(target: ${op}, universe: $UniverseOperationData, authority: {board}, closure_basis: $scbod_{t}) {{ by : {board} }}",
                f"    assert claim ocs_{t} : forma::privacy::core::foundation::WorldClosureAttestation(target: ${op}, universe: $UniverseOperationSubjects, authority: {board}, closure_basis: $scbos_{t}) {{ by : {board} }}",
                f"    assert claim ocp_{t} : forma::privacy::core::foundation::WorldClosureAttestation(target: ${op}, universe: $UniverseOperationPurposes, authority: {board}, closure_basis: $scbop_{t}) {{ by : {board} }}",
                f"    assert claim ob_{t} : forma::privacy::core::foundation::BasisClaimedForOperation(operation: ${op}, basis: {basis}, permission: $spm_{t}) {{ by : $comp }}",
                f"    assert claim ok_{t} : forma::privacy::core::basis::BasisHasKind(basis: {basis}, kind: {basis_kind}) {{ by : $comp }}",
                f"    assert claim os_{t} : forma::privacy::core::basis::BasisSupportedByAssessment(basis: {basis}, operation: ${op}, assessment: {ass}) {{ by : {board} }}",
                f"    assert claim oby_{t} : std::world::observation::AssessedBy(assessment: {ass}, assessor: {board}) {{ by : {board} }}",
                f"    assert claim ov_{t} : std::world::observation::AssessmentValue(assessment: {ass}, assessment_value: $AssessmentFavorable) {{ by : {board} }}",
                f"    assert claim trf_{t} : forma::privacy::core::disclosure::TransferForOperation(transfer: ${tr}, operation: ${op}) {{ by : $reg }}",
                f"    assert claim trt_{t} : forma::privacy::core::disclosure::TransferOccurredAt(transfer: ${tr}, occurred_at: {t_tx}) {{ by : $tlog }}",
                f"    assert claim trc_{t} : forma::privacy::core::foundation::WorldClosureAttestation(target: ${tr}, universe: $UniverseTransferConditions, authority: {board}, closure_basis: $scbtr_{t}) {{ by : {board} }}",
                f"    assert claim trj_{t} : forma::privacy::core::disclosure::TransferDestinationJurisdiction(transfer: ${tr}, jurisdiction: {jur}) {{ by : $reg }}",
                "",
                "    infer BaseTransferAuth() using forma::privacy::core::foundation::PrivacyCoreBasis {",
                f'        goal forma::privacy::br::lgpd::legal_bases::LgpdTransferOperationAdmissible(transfer: "{tr}", operation: ?op, controller: ?c, basis: ?b)',
                "    }",
                "    authorize AuthorizeBaseTransfer() using forma::privacy::br::anpd::cd_19_2024::AnpdTransferCompliancePolicy {",
                "        authority : forma::privacy::br::anpd::cd_19_2024::Anpd19Context",
                "        lgpd_transfer_admissible : $BaseTransferAuth",
                "    }",
                "    scenario SimulateMask($base: forma::privacy::core::disclosure::AdequacyInstrument) using forma::privacy::br::anpd::cd_32_2026::Anpd32Context from $base {",
                f"        assume $anpd32_suspended_{t}",
                "        mask $AnpdRes32Instrument under forma::privacy::br::anpd::cd_32_2026::Anpd32Context",
                "        let $sim = AuthorizeBaseTransfer()",
                "        case $sim {",
                "            denied => let $recheck_other = BaseTransferAuth()",
                "        }",
                "    }",
                "}",
            ]
            write_trial_source(d, "\n".join(lines))

            before = run_app(formasl, manifest, "AuthorizeBaseTransfer", 500_000)
            before_param = run_app(formasl, manifest, "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdTransferOperation", 500_000, arg=f"transfer=${tr}")
            scen = run_app(formasl, manifest, "SimulateMask", 500_000)
            after = run_app(formasl, manifest, "AuthorizeBaseTransfer", 500_000)
            after_param = run_app(formasl, manifest, "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdTransferOperation", 500_000, arg=f"transfer=${tr}")

            if before["status"] != "GRANTED" or before_param["status"] != "GRANTED":
                return False, f"trial={t} jur={jur}: baseline before expected GRANTED, got {before['status']} / {before_param['status']}"
            if scen["status"] != "INSTANTIATED":
                return False, f"trial={t} jur={jur}: scenario expected INSTANTIATED, got {scen['status']}"
            if after["status"] != "GRANTED" or after_param["status"] != "GRANTED":
                return False, f"trial={t} jur={jur}: baseline after expected GRANTED, got {after['status']} / {after_param['status']}"

    return True, f"{trials}/{trials} passed"


def verify_computational_orthogonality(formasl: str, priv_path: str, priv_ver: str, seed: int, trials: int) -> tuple[bool, str]:
    """Invariant 5: OUT_OF_GAS yields UNRESOLVED on authorize and 0 matches on infer; sufficient gas matches reference."""
    rng = random.Random(f"{seed}:computational_orthogonality")
    mod = "prop::inv5::gas_orthogonality"
    with tempfile.TemporaryDirectory() as d:
        manifest = setup_temp_package(d, "prop.inv5", priv_path, priv_ver, mod, formasl)
        for t in range(trials):
            want_valid = rng.choice([True, False])
            if want_valid:
                claims, meta = generate_valid_lgpd_claims(rng, f"t{t}")
            else:
                claims, meta = generate_valid_lgpd_claims(rng, f"t{t}", drop_closures={"$UniverseOperationPurposes"})

            fsl = "\n".join(header_lines(mod) + claims + ["}"])
            write_trial_source(d, fsl)

            full_auth = run_app(formasl, manifest, "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation", 1_000_000, arg=f"op={meta['op']}")
            full_inf = run_app(formasl, manifest, "forma::privacy::br::lgpd::diagnostics::CheckLgpdOperationAdmissibleDiag", 1_000_000, arg=f"op={meta['op']}")
            expected_auth = "GRANTED" if want_valid else "DENIED"
            if full_auth["status"] != expected_auth:
                return False, f"trial={t}: full-gas auth expected {expected_auth}, got {full_auth['status']}"

            for gas_budget in (1, 100, 500):
                a = run_app(formasl, manifest, "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation", gas_budget, arg=f"op={meta['op']}")
                ev = a["evidence"][0]
                if not ev["derivation_complete"]:
                    if a["status"] != "UNRESOLVED":
                        return False, f"trial={t} gas={gas_budget}: incomplete derivation produced {a['status']} instead of UNRESOLVED"
                else:
                    if a["status"] != expected_auth:
                        return False, f"trial={t} gas={gas_budget}: complete derivation mismatched reference {expected_auth} vs {a['status']}"

                inf = run_app(formasl, manifest, "forma::privacy::br::lgpd::diagnostics::CheckLgpdOperationAdmissibleDiag", gas_budget, arg=f"op={meta['op']}")
                if inf["status"] == "OUT_OF_GAS":
                    if goal_count(inf, 0) != 0:
                        return False, f"trial={t} gas={gas_budget}: OUT_OF_GAS infer returned matches"
                elif inf["status"] == "FIXPOINT_REACHED":
                    if goal_count(inf, 0) != goal_count(full_inf, 0):
                        return False, f"trial={t} gas={gas_budget}: FIXPOINT_REACHED count mismatch"
                else:
                    return False, f"trial={t} gas={gas_budget}: unexpected infer status {inf['status']}"

    return True, f"{trials}/{trials} passed"


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify FormaPrivacy 5 core security invariants via property testing.")
    parser.add_argument("--formasl", default=DEFAULT_FORMASL, help="Path to formasl binary")
    parser.add_argument("--privacy-path", default=DEFAULT_PRIVACY_PATH, help="Path to forma.privacy root or sealed release")
    parser.add_argument("--seed", type=int, default=20261205, help="Deterministic PRNG seed")
    parser.add_argument("--trials", type=int, default=20, help="Randomized trials per invariant")
    parser.add_argument("--workers", type=int, default=5, help="Parallel worker threads across invariants")
    args = parser.parse_args()

    with resolve_privacy_dep(args.privacy_path, args.formasl) as (priv_path, priv_ver):
        checks = [
            ("1. No Self-Attestation", verify_no_self_attestation),
            ("2. Open-World Refusal", verify_open_world_refusal),
            ("3. Precautionary Monotonicity", verify_precautionary_monotonicity),
            ("4. Scenario Baseline Isolation", verify_scenario_baseline_isolation),
            ("5. Computational Orthogonality (OUT_OF_GAS)", verify_computational_orthogonality),
        ]

        results: dict[str, tuple[bool, str]] = {}
        with ThreadPoolExecutor(max_workers=max(1, min(args.workers, len(checks)))) as pool:
            fut_map = {
                pool.submit(fn, args.formasl, priv_path, priv_ver, args.seed, args.trials): label
                for label, fn in checks
            }
            for fut in as_completed(fut_map):
                label = fut_map[fut]
                try:
                    results[label] = fut.result()
                except Exception as exc:  # noqa: BLE001
                    results[label] = (False, f"exception: {exc}")

    passed = 0
    total_trials = 0
    print(f"FormaPrivacy Property Invariant Harness (seed={args.seed}, trials_per_invariant={args.trials}, privacy={priv_ver})")
    for label, _ in checks:
        ok, msg = results[label]
        tag = "PASS" if ok else "FAIL"
        print(f"  [{tag}] {label}: {msg}")
        if ok:
            passed += 1
            total_trials += args.trials

    print(f"Summary: {passed}/{len(checks)} invariants passed ({total_trials}/{len(checks) * args.trials} randomized trials)")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
