#!/usr/bin/env python3
"""Compile NVIDIA-NeMo DataDesigner v2 JSONL records into combinatorial Layer 1A FormaSL modules.

Supports all 10 jurisdictions x 8 combinatorial/adversarial scenario families:
  1. baseline_ordinary
  2. sensitive_data
  3. minor_subject
  4. cross_border_transfer
  5. adv_fp_r01_rival_authority   (cross-org rival board closure attack -> INDETERMINATE / DENIED)
  6. adv_assessment_reuse         (cross-target assessment reuse -> INDETERMINATE / DENIED)
  7. adv_revoked_consent          (pre-eval consent revocation -> IMPEDED / DENIED)
  8. adv_lineage_purpose_creep    (2-hop DerivedFromDatum purpose creep -> IMPEDED / DENIED)

Also exports `render_case_dossier(row: dict) -> str` for head-to-head LLM-vs-FormaSL evaluation.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path

from generate_dataset import JURISDICTION_DESCRIPTIONS


PURPOSE_LABELS = {
    "core_service_delivery": "core contractual service delivery",
    "fraud_and_security": "fraud prevention and security integrity",
    "personalization_and_ads": "behavioral personalization and targeted advertising",
    "clinical_support": "clinical triage and health telemetry support",
}

SECTOR_LABELS = {
    "fintech_payments": "FinTech & Payments",
    "healthtech_telemedicine": "HealthTech & Telemedicine",
    "edtech_youth_platform": "EdTech & Youth Platform",
    "retail_ecommerce": "Retail & E-Commerce",
    "saas_analytics": "Enterprise SaaS Analytics",
}

REGIME_SPECS = {
    "br_lgpd": {
        "imports": [
            "std::world::party",
            "std::world::classification",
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
            "forma::privacy::diagnostics::admissibility",
            "forma::privacy::br::lgpd::sources",
            "forma::privacy::br::lgpd::minors_rights_transfers",
            "forma::privacy::br::lgpd::legal_bases",
            "forma::privacy::br::lgpd::diagnostics",
            "forma::privacy::br::anpd::cd_19_2024",
        ],
        "authorize_app": "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation",
        "transfer_authorize_app": "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdTransferOperation",
        "transfer_admissible_rel": "forma::privacy::br::lgpd::legal_bases::LgpdTransferOperationAdmissible",
        "diag_adm": "forma::privacy::br::lgpd::diagnostics::LgpdOperationDiagnosedAdmissible",
        "diag_imp": "forma::privacy::br::lgpd::diagnostics::LgpdOperationSubstantivelyImpeded",
        "diag_ind": "forma::privacy::br::lgpd::diagnostics::LgpdOperationEpistemicallyIndeterminate",
    },
    "br_eca_digital": {
        "imports": [
            "std::world::party",
            "std::world::classification",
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
            "forma::privacy::diagnostics::admissibility",
            "forma::privacy::br::lgpd::sources",
            "forma::privacy::br::lgpd::legal_bases",
            "forma::privacy::br::lgpd::minors_rights_transfers",
            "forma::privacy::br::anpd::cd_19_2024",
            "forma::privacy::br::eca_digital::sources",
            "forma::privacy::br::eca_digital::governance",
            "forma::privacy::br::eca_digital::diagnostics",
        ],
        "authorize_app": "forma::privacy::br::eca_digital::governance::AuthorizeEcaDigitalOperation",
        "transfer_authorize_app": "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdTransferOperation",
        "transfer_admissible_rel": "forma::privacy::br::lgpd::legal_bases::LgpdTransferOperationAdmissible",
        "diag_adm": "forma::privacy::br::eca_digital::diagnostics::EcaDigitalOperationDiagnosedAdmissible",
        "diag_imp": "forma::privacy::br::eca_digital::diagnostics::EcaDigitalOperationSubstantivelyImpeded",
        "diag_ind": "forma::privacy::br::eca_digital::diagnostics::EcaDigitalOperationEpistemicallyIndeterminate",
    },
    "eu_gdpr": {
        "imports": [
            "std::world::party",
            "std::world::classification",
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
            "forma::privacy::diagnostics::admissibility",
            "forma::privacy::eu::gdpr::sources",
            "forma::privacy::eu::gdpr::legal_bases",
            "forma::privacy::eu::gdpr::rights_transfers_dpia",
            "forma::privacy::eu::gdpr::diagnostics",
        ],
        "authorize_app": "forma::privacy::eu::gdpr::legal_bases::AuthorizeGdprOperation",
        "transfer_authorize_app": "forma::privacy::eu::gdpr::rights_transfers_dpia::AuthorizeGdprTransferOperation",
        "transfer_admissible_rel": "forma::privacy::eu::gdpr::rights_transfers_dpia::GdprTransferOperationAdmissible",
        "diag_adm": "forma::privacy::eu::gdpr::diagnostics::GdprOperationDiagnosedAdmissible",
        "diag_imp": "forma::privacy::eu::gdpr::diagnostics::GdprOperationSubstantivelyImpeded",
        "diag_ind": "forma::privacy::eu::gdpr::diagnostics::GdprOperationEpistemicallyIndeterminate",
    },
    "cn_pipl": {
        "imports": [
            "std::world::party",
            "std::world::classification",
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
            "forma::privacy::eu::gdpr::sources",
            "forma::privacy::cn::pipl::sources",
            "forma::privacy::cn::pipl::legal_bases",
            "forma::privacy::cn::pipl::rights_transfers_pipia",
            "forma::privacy::cn::pipl::diagnostics",
        ],
        "authorize_app": "forma::privacy::cn::pipl::legal_bases::AuthorizePiplOperation",
        "transfer_authorize_app": "forma::privacy::cn::pipl::rights_transfers_pipia::AuthorizePiplTransferOperation",
        "transfer_admissible_rel": "forma::privacy::cn::pipl::rights_transfers_pipia::PiplTransferOperationAdmissible",
        "diag_adm": "forma::privacy::cn::pipl::diagnostics::PiplOperationDiagnosedAdmissible",
        "diag_imp": "forma::privacy::cn::pipl::diagnostics::PiplOperationSubstantivelyImpeded",
        "diag_ind": "forma::privacy::cn::pipl::diagnostics::PiplOperationEpistemicallyIndeterminate",
    },
    "us_ca_ccpa": {
        "imports": [
            "std::world::party",
            "std::world::classification",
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
            "forma::privacy::us::ca::ccpa::sources",
            "forma::privacy::us::ca::ccpa::governance",
            "forma::privacy::us::ca::ccpa::diagnostics",
        ],
        "authorize_app": "forma::privacy::us::ca::ccpa::governance::AuthorizeCcpaOperation",
        "transfer_authorize_app": "forma::privacy::rules::lifecycle_governance::AuthorizeCoreTransferOperation",
        "transfer_admissible_rel": "forma::privacy::rules::lifecycle_governance::CoreTransferOperationAdmissible",
        "diag_adm": "forma::privacy::us::ca::ccpa::diagnostics::CcpaOperationDiagnosedAdmissible",
        "diag_imp": "forma::privacy::us::ca::ccpa::diagnostics::CcpaOperationSubstantivelyImpeded",
        "diag_ind": "forma::privacy::us::ca::ccpa::diagnostics::CcpaOperationEpistemicallyIndeterminate",
    },
    "uk_gdpr": {
        "imports": [
            "std::world::party",
            "std::world::classification",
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
            "forma::privacy::diagnostics::admissibility",
            "forma::privacy::uk::gdpr::sources",
            "forma::privacy::uk::gdpr::legal_bases",
            "forma::privacy::uk::gdpr::rights_transfers_dpia",
            "forma::privacy::uk::gdpr::diagnostics",
        ],
        "authorize_app": "forma::privacy::uk::gdpr::legal_bases::AuthorizeUkGdprOperation",
        "transfer_authorize_app": "forma::privacy::uk::gdpr::rights_transfers_dpia::AuthorizeUkGdprTransferOperation",
        "transfer_admissible_rel": "forma::privacy::uk::gdpr::rights_transfers_dpia::UkGdprTransferOperationAdmissible",
        "diag_adm": "forma::privacy::uk::gdpr::diagnostics::UkGdprOperationDiagnosedAdmissible",
        "diag_imp": "forma::privacy::uk::gdpr::diagnostics::UkGdprOperationSubstantivelyImpeded",
        "diag_ind": "forma::privacy::uk::gdpr::diagnostics::UkGdprOperationEpistemicallyIndeterminate",
    },
    "jp_appi": {
        "imports": [
            "std::world::party",
            "std::world::classification",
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
            "forma::privacy::diagnostics::admissibility",
            "forma::privacy::jp::appi::sources",
            "forma::privacy::jp::appi::governance",
            "forma::privacy::jp::appi::transfers_breach",
            "forma::privacy::jp::appi::diagnostics",
        ],
        "authorize_app": "forma::privacy::jp::appi::governance::AuthorizeJpAppiOperation",
        "transfer_authorize_app": "forma::privacy::jp::appi::transfers_breach::AuthorizeJpAppiTransferOperation",
        "transfer_admissible_rel": "forma::privacy::jp::appi::transfers_breach::JpAppiTransferOperationAdmissible",
        "diag_adm": "forma::privacy::jp::appi::diagnostics::JpAppiOperationDiagnosedAdmissible",
        "diag_imp": "forma::privacy::jp::appi::diagnostics::JpAppiOperationSubstantivelyImpeded",
        "diag_ind": "forma::privacy::jp::appi::diagnostics::JpAppiOperationEpistemicallyIndeterminate",
    },
    "ind_dpdp": {
        "imports": [
            "std::world::party",
            "std::world::classification",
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
            "forma::privacy::diagnostics::admissibility",
            "forma::privacy::ind::dpdp::sources",
            "forma::privacy::ind::dpdp::governance",
            "forma::privacy::ind::dpdp::sdf_transfers",
            "forma::privacy::ind::dpdp::diagnostics",
        ],
        "authorize_app": "forma::privacy::ind::dpdp::governance::AuthorizeInDpdpOperation",
        "transfer_authorize_app": "forma::privacy::ind::dpdp::sdf_transfers::AuthorizeInDpdpTransferOperation",
        "transfer_admissible_rel": "forma::privacy::ind::dpdp::sdf_transfers::InDpdpTransferOperationAdmissible",
        "diag_adm": "forma::privacy::ind::dpdp::diagnostics::InDpdpOperationDiagnosedAdmissible",
        "diag_imp": "forma::privacy::ind::dpdp::diagnostics::InDpdpOperationSubstantivelyImpeded",
        "diag_ind": "forma::privacy::ind::dpdp::diagnostics::InDpdpOperationEpistemicallyIndeterminate",
    },
    "ca_pipeda": {
        "imports": [
            "std::world::party",
            "std::world::classification",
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
            "forma::privacy::diagnostics::admissibility",
            "forma::privacy::ca::pipeda::sources",
            "forma::privacy::ca::pipeda::governance",
            "forma::privacy::ca::pipeda::diagnostics",
        ],
        "authorize_app": "forma::privacy::ca::pipeda::governance::AuthorizePipedaOperation",
        "transfer_authorize_app": "forma::privacy::ca::pipeda::governance::AuthorizePipedaTransferOperation",
        "transfer_admissible_rel": "forma::privacy::ca::pipeda::governance::PipedaTransferOperationAdmissible",
        "diag_adm": "forma::privacy::ca::pipeda::diagnostics::PipedaOperationDiagnosedAdmissible",
        "diag_imp": "forma::privacy::ca::pipeda::diagnostics::PipedaOperationSubstantivelyImpeded",
        "diag_ind": "forma::privacy::ca::pipeda::diagnostics::PipedaOperationEpistemicallyIndeterminate",
    },
    "ca_qc_law25": {
        "imports": [
            "std::world::party",
            "std::world::classification",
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
            "forma::privacy::diagnostics::admissibility",
            "forma::privacy::ca::qc::law25::sources",
            "forma::privacy::ca::qc::law25::governance",
            "forma::privacy::ca::qc::law25::transfers_pia",
            "forma::privacy::ca::qc::law25::diagnostics",
        ],
        "authorize_app": "forma::privacy::ca::qc::law25::governance::AuthorizeQcLaw25Operation",
        "transfer_authorize_app": "forma::privacy::ca::qc::law25::transfers_pia::AuthorizeQcLaw25TransferOperation",
        "transfer_admissible_rel": "forma::privacy::ca::qc::law25::transfers_pia::QcLaw25TransferOperationAdmissible",
        "diag_adm": "forma::privacy::ca::qc::law25::diagnostics::QcLaw25OperationDiagnosedAdmissible",
        "diag_imp": "forma::privacy::ca::qc::law25::diagnostics::QcLaw25OperationSubstantivelyImpeded",
        "diag_ind": "forma::privacy::ca::qc::law25::diagnostics::QcLaw25OperationEpistemicallyIndeterminate",
    },
}


def _emit_base_op(
    lines: list[str],
    idx: int,
    *,
    close_purposes: bool = True,
    with_eval_time: bool = False,
    close_eval_time: bool = True,
    closure_auth: str = "$board",
    purpose_id: str | None = None,
    lineage_creep: bool = False,
) -> tuple[str, str, str, str]:
    op = f"$op_{idx}"
    s = f"$s_{idx}"
    p = purpose_id or f"$p_{idx}"

    if lineage_creep:
        d_root = f"$d_root_{idx}"
        d_mid = f"$d_mid_{idx}"
        d_leaf = f"$d_{idx}"
        p_orig = f"$p_orig_{idx}"
        lines.append(f"    assert claim r{idx}_ds0 : forma::privacy::core::data::RelatesToDataSubject(datum: {d_root}, subject: {s}) {{ by : $reg }}")
        lines.append(f"    assert claim r{idx}_dp0 : forma::privacy::core::processing::DatumBoundToPurpose(datum: {d_root}, purpose: {p_orig}) {{ by : $reg }}")
        lines.append(f"    assert claim r{idx}_dc0 : forma::privacy::core::foundation::WorldClosureAttestation(target: {d_root}, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}")
        lines.append(f"    assert claim r{idx}_h1 : forma::privacy::core::data::DerivedFromDatum(derived_datum: {d_mid}, source_datum: {d_root}) {{ by : $pipe }}")
        lines.append(f"    assert claim r{idx}_dc1 : forma::privacy::core::foundation::WorldClosureAttestation(target: {d_mid}, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}")
        lines.append(f"    assert claim r{idx}_h2 : forma::privacy::core::data::DerivedFromDatum(derived_datum: {d_leaf}, source_datum: {d_mid}) {{ by : $pipe }}")
        lines.append(f"    assert claim r{idx}_dc2 : forma::privacy::core::foundation::WorldClosureAttestation(target: {d_leaf}, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}")
        d = d_leaf
    else:
        d = f"$d_{idx}"
        lines.append(f"    assert claim r{idx}_ds : forma::privacy::core::data::RelatesToDataSubject(datum: {d}, subject: {s}) {{ by : $reg }}")
        lines.append(f"    assert claim r{idx}_dp : forma::privacy::core::processing::DatumBoundToPurpose(datum: {d}, purpose: $p_{idx}) {{ by : $reg }}")
        lines.append(f"    assert claim r{idx}_dc : forma::privacy::core::foundation::WorldClosureAttestation(target: {d}, universe: $UniverseDatumSubjects, authority: $board, closure_basis: $cb) {{ by : $board }}")

    lines.append(f"    assert claim r{idx}_ro : forma::privacy::core::foundation::ScopedPrivacyRole(holder: $ctrl, privacy_role: $role_controller, operation: {op}) {{ by : $reg }}")
    lines.append(f"    assert claim r{idx}_pd : forma::privacy::core::processing::OperationProcessesDatum(operation: {op}, datum: {d}) {{ by : $reg }}")
    lines.append(f"    assert claim r{idx}_op : forma::privacy::core::processing::OperationHasPurpose(operation: {op}, purpose: {p}) {{ by : $reg }}")
    lines.append(f"    assert claim r{idx}_cd : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationData, authority: {closure_auth}, closure_basis: $cb) {{ by : {closure_auth} }}")
    lines.append(f"    assert claim r{idx}_cs : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationSubjects, authority: {closure_auth}, closure_basis: $cb) {{ by : {closure_auth} }}")
    if close_purposes:
        lines.append(f"    assert claim r{idx}_cp : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationPurposes, authority: {closure_auth}, closure_basis: $cb) {{ by : {closure_auth} }}")
    if with_eval_time:
        lines.append(f"    assert claim r{idx}_et : forma::privacy::core::processing::OperationEvaluationTime(operation: {op}, evaluated_at: $t_eval) {{ by : $clock }}")
        if close_eval_time:
            lines.append(f"    assert claim r{idx}_ce : forma::privacy::core::foundation::WorldClosureAttestation(target: {op}, universe: $UniverseOperationEvalTimes, authority: {closure_auth}, closure_basis: $cb) {{ by : {closure_auth} }}")
    return op, d, s, p


def _emit_non_consent_basis(
    lines: list[str],
    idx: int,
    op: str,
    kind: str,
    *,
    assessed: bool = True,
    val: str = "$AssessmentFavorable",
    reused: bool = False,
) -> None:
    lines.append(f"    assert claim r{idx}_b : forma::privacy::core::foundation::BasisClaimedForOperation(operation: {op}, basis: $b_{idx}, permission: $pm_{idx}) {{ by : $comp }}")
    lines.append(f"    assert claim r{idx}_k : forma::privacy::core::basis::BasisHasKind(basis: $b_{idx}, kind: {kind}) {{ by : $comp }}")
    lines.append(f"    assert claim r{idx}_s : forma::privacy::core::basis::BasisSupportedByAssessment(basis: $b_{idx}, operation: {op}, assessment: $ass_{idx}) {{ by : $board }}")
    if assessed:
        lines.append(f"    assert claim r{idx}_by : std::world::observation::AssessedBy(assessment: $ass_{idx}, assessor: $board) {{ by : $board }}")
        lines.append(f"    assert claim r{idx}_v : std::world::observation::AssessmentValue(assessment: $ass_{idx}, assessment_value: {val}) {{ by : $board }}")
    if reused:
        lines.append(f"    assert claim r{idx}_re : forma::privacy::core::foundation::AssessmentBoundToTarget(assessment: $ass_{idx}, target: $reuse_target_{idx}) {{ by : $board }}")


def _emit_guardian(lines: list[str], idx: int, s: str, *, verified: bool = True) -> tuple[str, str]:
    g = f"$g_{idx}"
    ra = f"$ra_{idx}"
    lines.append(f"    assert claim r{idx}_rep : forma::privacy::core::roles::LegalRepresentativeOfSubject(representative: {g}, subject: {s}, representation_authority: {ra}) {{ by : $reg }}")
    lines.append(f"    assert claim r{idx}_rver : forma::privacy::core::roles::RepresentationAuthorityVerified(representation_authority: {ra}, assessment: $ass_rep_{idx}) {{ by : $board }}")
    if verified:
        lines.append(f"    assert claim r{idx}_rby : std::world::observation::AssessedBy(assessment: $ass_rep_{idx}, assessor: $board) {{ by : $board }}")
        lines.append(f"    assert claim r{idx}_rv : std::world::observation::AssessmentValue(assessment: $ass_rep_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
    return g, ra


def _emit_consent(
    lines: list[str],
    idx: int,
    op: str,
    s: str,
    p: str,
    kind: str | None = None,
    *,
    guardian: str | None = None,
    rep_auth: str | None = None,
    revoked: bool = False,
    suffix: str = "",
) -> str:
    c = f"$c{suffix}_{idx}"
    b = f"$b{suffix}_{idx}"
    if guardian and rep_auth:
        lines.append(f"    assert claim r{idx}_g{suffix} : forma::privacy::core::basis::ConsentGrantedByRepresentative(consent: {c}, grantor: {guardian}, subject: {s}, representation_authority: {rep_auth}, basis: {b}, purpose: {p}, granted_at: $t0) {{ by : $clog }}")
    else:
        lines.append(f"    assert claim r{idx}_g{suffix} : forma::privacy::core::basis::ConsentGrantedBySubject(consent: {c}, subject: {s}, basis: {b}, purpose: {p}, granted_at: $t0) {{ by : $clog }}")
    lines.append(f"    assert claim r{idx}_sc{suffix} : forma::privacy::core::basis::ConsentScopedToOperation(consent: {c}, operation: {op}) {{ by : $clog }}")
    if kind:
        lines.append(f"    assert claim r{idx}_ck{suffix} : forma::privacy::core::basis::BasisHasKind(basis: {b}, kind: {kind}) {{ by : $clog }}")
    if revoked:
        lines.append(f"    assert claim r{idx}_rev{suffix} : forma::privacy::core::basis::ConsentRevoked(consent: {c}, subject: {s}, revoked_at: $t_rev) {{ by : $clog }}")
    return c


def _emit_eca_shell(
    lines: list[str],
    idx: int,
    op: str,
    s: str,
    *,
    age_band: str,
    mi_val: str = "$AssessmentFavorable",
    age_val: str = "$AssessmentFavorable",
    def_val: str = "$AssessmentFavorable",
    reuse_def: bool = False,
) -> None:
    if age_band == "child_under_13":
        lines.append(f"    assert claim r{idx}_child : forma::privacy::br::lgpd::minors_rights_transfers::ChildDataSubject(subject: {s}) {{ by : $reg }}")
    else:
        lines.append(f"    assert claim r{idx}_adol : forma::privacy::br::lgpd::minors_rights_transfers::AdolescentDataSubject(subject: {s}) {{ by : $reg }}")
    lines.append(f"    assert claim r{idx}_u18 : forma::privacy::br::eca_digital::governance::EcaDigitalMinorUnder18(subject: {s}) {{ by : $reg }}")
    lines.append(f"    assert claim r{idx}_mi : forma::privacy::br::lgpd::minors_rights_transfers::MinorBestInterestAssessed(operation: {op}, subject: {s}, assessment: $ass_mi_{idx}) {{ by : $board }}")
    lines.append(f"    assert claim r{idx}_miby : std::world::observation::AssessedBy(assessment: $ass_mi_{idx}, assessor: $board) {{ by : $board }}")
    lines.append(f"    assert claim r{idx}_miv : std::world::observation::AssessmentValue(assessment: $ass_mi_{idx}, assessment_value: {mi_val}) {{ by : $board }}")
    lines.append(f"    assert claim r{idx}_acc : forma::privacy::br::eca_digital::governance::EcaDigitalMinorAccessibleService(operation: {op}) {{ by : $reg }}")
    lines.append(f"    assert claim r{idx}_ag : forma::privacy::br::eca_digital::governance::EcaDigitalAgeGatedServiceOperation(operation: {op}) {{ by : $reg }}")
    lines.append(f"    assert claim r{idx}_age : forma::privacy::br::eca_digital::governance::EcaDigitalAgeAssuranceClaimed(operation: {op}, method_kind: $EcaAgeMethodDocumentVerification, assessment: $ass_age_{idx}) {{ by : $board }}")
    lines.append(f"    assert claim r{idx}_aby : std::world::observation::AssessedBy(assessment: $ass_age_{idx}, assessor: $board) {{ by : $board }}")
    lines.append(f"    assert claim r{idx}_av : std::world::observation::AssessmentValue(assessment: $ass_age_{idx}, assessment_value: {age_val}) {{ by : $board }}")
    lines.append(f"    assert claim r{idx}_def : forma::privacy::br::eca_digital::governance::EcaDigitalHighPrivacyDefaultsClaimed(operation: {op}, assessment: $ass_def_{idx}) {{ by : $board }}")
    lines.append(f"    assert claim r{idx}_dby : std::world::observation::AssessedBy(assessment: $ass_def_{idx}, assessor: $board) {{ by : $board }}")
    lines.append(f"    assert claim r{idx}_dv : std::world::observation::AssessmentValue(assessment: $ass_def_{idx}, assessment_value: {def_val}) {{ by : $board }}")
    if reuse_def:
        lines.append(f"    assert claim r{idx}_redef : forma::privacy::core::foundation::AssessmentBoundToTarget(assessment: $ass_def_{idx}, target: $reuse_target_{idx}) {{ by : $board }}")


def _emit_transfer(lines: list[str], jurisdiction: str, idx: int, op: str, tr_outcome: str) -> str:
    tr = f"$tr_{idx}"
    closed = tr_outcome != "indeterminate"
    lines.append(f"    assert claim t{idx}_op : forma::privacy::core::disclosure::TransferForOperation(transfer: {tr}, operation: {op}) {{ by : $reg }}")
    lines.append(f"    assert claim t{idx}_tm : forma::privacy::core::disclosure::TransferOccurredAt(transfer: {tr}, occurred_at: $t_eval) {{ by : $clock }}")
    if closed:
        lines.append(f"    assert claim t{idx}_cl : forma::privacy::core::foundation::WorldClosureAttestation(target: {tr}, universe: $UniverseTransferConditions, authority: $board, closure_basis: $cb) {{ by : $board }}")

    if jurisdiction in ("br_lgpd", "br_eca_digital"):
        lines.append(f"    assert claim t{idx}_jr : forma::privacy::core::disclosure::TransferDestinationJurisdiction(transfer: {tr}, jurisdiction: $JurisdictionUS) {{ by : $reg }}")
        lines.append(f"    assert claim t{idx}_ad : forma::privacy::br::anpd::cd_19_2024::Anpd19SccAdopted(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
        lines.append(f"    assert claim t{idx}_in : forma::privacy::br::anpd::cd_19_2024::Anpd19SccIntegralAnnexIIAttested(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
        if tr_outcome == "impeded":
            lines.append(f"    assert claim t{idx}_mod : forma::privacy::br::anpd::cd_19_2024::Anpd19SccClauseModified(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
    elif jurisdiction == "eu_gdpr":
        lines.append(f"    assert claim t{idx}_jr : forma::privacy::core::disclosure::TransferDestinationJurisdiction(transfer: {tr}, jurisdiction: $JurisdictionUS) {{ by : $reg }}")
        lines.append(f"    assert claim t{idx}_ad : forma::privacy::eu::gdpr::rights_transfers_dpia::GdprSccAdopted(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
        if tr_outcome == "impeded":
            lines.append(f"    assert claim t{idx}_mod : forma::privacy::eu::gdpr::rights_transfers_dpia::GdprSccClauseModified(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
    elif jurisdiction == "cn_pipl":
        lines.append(f"    assert claim t{idx}_nt : forma::privacy::cn::pipl::rights_transfers_pipia::PiplTransferArt39NoticeProvided(transfer: {tr}) {{ by : $comp }}")
        lines.append(f"    assert claim t{idx}_ad : forma::privacy::cn::pipl::rights_transfers_pipia::PiplCacStandardContractFiled(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
        if tr_outcome == "impeded":
            lines.append(f"    assert claim t{idx}_mod : forma::privacy::cn::pipl::rights_transfers_pipia::PiplCacStandardContractModified(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
    elif jurisdiction == "uk_gdpr":
        lines.append(f"    assert claim t{idx}_m : forma::privacy::core::disclosure::TransferUsesMechanism(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
        lines.append(f"    assert claim t{idx}_id : forma::privacy::uk::gdpr::rights_transfers_dpia::UkGdprIdtaAdopted(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
        if tr_outcome != "impeded":
            lines.append(f"    assert claim t{idx}_tra : forma::privacy::uk::gdpr::rights_transfers_dpia::UkGdprTraClaimed(transfer: {tr}, assessment: $ass_tra_{idx}) {{ by : $comp }}")
            lines.append(f"    assert claim t{idx}_tby : std::world::observation::AssessedBy(assessment: $ass_tra_{idx}, assessor: $board) {{ by : $board }}")
            lines.append(f"    assert claim t{idx}_tv : std::world::observation::AssessmentValue(assessment: $ass_tra_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
    elif jurisdiction == "jp_appi":
        lines.append(f"    assert claim t{idx}_m : forma::privacy::core::disclosure::TransferUsesMechanism(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
        lines.append(f"    assert claim t{idx}_eq : forma::privacy::jp::appi::transfers_breach::JpAppiEquivalentSystemClaimed(transfer: {tr}, mechanism: $mech_{idx}, assessment: $ass_eq_{idx}) {{ by : $comp }}")
        lines.append(f"    assert claim t{idx}_eby : std::world::observation::AssessedBy(assessment: $ass_eq_{idx}, assessor: $board) {{ by : $board }}")
        lines.append(f"    assert claim t{idx}_ev : std::world::observation::AssessmentValue(assessment: $ass_eq_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
        if tr_outcome != "impeded":
            lines.append(f"    assert claim t{idx}_mon : forma::privacy::jp::appi::transfers_breach::JpAppiOngoingMonitoringRecorded(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
    elif jurisdiction == "ind_dpdp":
        dest = "$jur_blacklisted" if tr_outcome == "impeded" else "$jur_singapore"
        lines.append(f"    assert claim t{idx}_jr : forma::privacy::core::disclosure::TransferDestinationJurisdiction(transfer: {tr}, jurisdiction: {dest}) {{ by : $reg }}")
    elif jurisdiction == "ca_pipeda":
        lines.append(f"    assert claim t{idx}_m : forma::privacy::core::disclosure::TransferUsesMechanism(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
        if tr_outcome != "impeded":
            lines.append(f"    assert claim t{idx}_cp : forma::privacy::ca::pipeda::governance::PipedaComparableProtectionClaimed(transfer: {tr}, mechanism: $mech_{idx}, assessment: $ass_ptr_{idx}) {{ by : $comp }}")
            lines.append(f"    assert claim t{idx}_by : std::world::observation::AssessedBy(assessment: $ass_ptr_{idx}, assessor: $board) {{ by : $board }}")
            lines.append(f"    assert claim t{idx}_v : std::world::observation::AssessmentValue(assessment: $ass_ptr_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
    elif jurisdiction == "ca_qc_law25":
        lines.append(f"    assert claim t{idx}_jr : forma::privacy::core::disclosure::TransferDestinationJurisdiction(transfer: {tr}, jurisdiction: $jur_ontario) {{ by : $reg }}")
        lines.append(f"    assert claim t{idx}_m : forma::privacy::core::disclosure::TransferUsesMechanism(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
        lines.append(f"    assert claim t{idx}_wa : forma::privacy::ca::qc::law25::transfers_pia::QcLaw25Sec17WrittenAgreementExecuted(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
        if tr_outcome != "impeded":
            lines.append(f"    assert claim t{idx}_pia : forma::privacy::ca::qc::law25::transfers_pia::QcLaw25Sec17PiaClaimed(transfer: {tr}, assessment: $ass_qtr_{idx}) {{ by : $comp }}")
            lines.append(f"    assert claim t{idx}_pby : std::world::observation::AssessedBy(assessment: $ass_qtr_{idx}, assessor: $board) {{ by : $board }}")
            lines.append(f"    assert claim t{idx}_pv : std::world::observation::AssessmentValue(assessment: $ass_qtr_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
    elif jurisdiction == "us_ca_ccpa":
        # CoreTransferOperationAdmissible joins CoreOperationAdmissible with TransferSafeguardEstablished
        lines.append(f"    assert claim t{idx}_cb : forma::privacy::core::foundation::BasisClaimedForOperation(operation: {op}, basis: $b_tr_{idx}, permission: $pm_tr_{idx}) {{ by : $comp }}")
        lines.append(f"    assert claim t{idx}_ck : forma::privacy::core::basis::BasisHasKind(basis: $b_tr_{idx}, kind: $CcpaCoreSafeguardBasis) {{ by : $comp }}")
        lines.append(f"    assert claim t{idx}_cs : forma::privacy::core::basis::BasisSupportedByAssessment(basis: $b_tr_{idx}, operation: {op}, assessment: $ass_cb_{idx}) {{ by : $board }}")
        lines.append(f"    assert claim t{idx}_cby : std::world::observation::AssessedBy(assessment: $ass_cb_{idx}, assessor: $board) {{ by : $board }}")
        lines.append(f"    assert claim t{idx}_cv : std::world::observation::AssessmentValue(assessment: $ass_cb_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
        if tr_outcome != "impeded":
            lines.append(f"    assert claim t{idx}_m : forma::privacy::core::disclosure::TransferUsesMechanism(transfer: {tr}, mechanism: $mech_{idx}) {{ by : $comp }}")
    return tr


def emit_record(lines: list[str], jurisdiction: str, idx: int, row: dict) -> tuple[str, str | None]:
    fam = row["scenario_family"]
    eff = row["effective_outcome"]
    tr_outcome = row.get("transfer_outcome", "none")
    age_band = row.get("subject_age_band", "adult_18_plus")

    rival_closure = fam == "adv_fp_r01_rival_authority"
    closure_auth = "$board_rival" if rival_closure else "$board"
    creep = fam == "adv_lineage_purpose_creep"
    reuse = fam == "adv_assessment_reuse"
    revoked = fam == "adv_revoked_consent"

    close_purposes = True
    with_eval = False
    close_eval = True

    if fam == "baseline_ordinary" and jurisdiction in ("br_lgpd", "eu_gdpr", "cn_pipl", "uk_gdpr", "ca_qc_law25"):
        close_purposes = eff != "indeterminate"
    if fam == "minor_subject" and jurisdiction in ("eu_gdpr", "uk_gdpr", "br_lgpd", "br_eca_digital"):
        with_eval = True
        close_eval = eff != "indeterminate"
    if fam in ("adv_revoked_consent", "adv_fp_r01_rival_authority"):
        with_eval = True
    if (
        jurisdiction in ("us_ca_ccpa", "ind_dpdp", "ca_qc_law25")
        or (fam in ("sensitive_data", "minor_subject") and jurisdiction in ("ca_pipeda", "jp_appi"))
        or (fam == "cross_border_transfer" and jurisdiction == "us_ca_ccpa")
    ):
        with_eval = True

    purpose_id = f"$p_creep_{idx}" if creep else (f"$p_bad_{idx}" if (jurisdiction == "br_lgpd" and fam == "baseline_ordinary" and eff == "impeded") else f"$p_{idx}")

    op, d, s, p = _emit_base_op(
        lines,
        idx,
        close_purposes=close_purposes,
        with_eval_time=with_eval,
        close_eval_time=close_eval,
        closure_auth=closure_auth,
        purpose_id=purpose_id,
        lineage_creep=creep,
    )

    # ---- Per-jurisdiction operational predicates ----
    if jurisdiction == "br_lgpd":
        if fam == "sensitive_data":
            lines.append(f"    assert claim r{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $LgpdCatHealth, scheme: $LgpdSensitiveCategoryScheme) {{ by : $reg }}")
            kind = "$LgpdArt7LegitimateInterest" if eff == "impeded" else "$LgpdArt11HealthProtection"
            _emit_non_consent_basis(lines, idx, op, kind, val=("$AssessmentInconclusive" if eff == "indeterminate" else "$AssessmentFavorable"))
        elif fam == "minor_subject":
            if age_band == "child_under_13":
                lines.append(f"    assert claim r{idx}_ch : forma::privacy::br::lgpd::minors_rights_transfers::ChildDataSubject(subject: {s}) {{ by : $reg }}")
                lines.append(f"    assert claim r{idx}_mi : forma::privacy::br::lgpd::minors_rights_transfers::MinorBestInterestAssessed(operation: {op}, subject: {s}, assessment: $ass_mi_{idx}) {{ by : $board }}")
                lines.append(f"    assert claim r{idx}_miby : std::world::observation::AssessedBy(assessment: $ass_mi_{idx}, assessor: $board) {{ by : $board }}")
                lines.append(f"    assert claim r{idx}_miv : std::world::observation::AssessmentValue(assessment: $ass_mi_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
                if eff == "impeded":
                    _emit_consent(lines, idx, op, s, p, "$LgpdArt7Consent")
                else:
                    g, ra = _emit_guardian(lines, idx, s)
                    c = _emit_consent(lines, idx, op, s, p, "$LgpdArt7Consent", guardian=g, rep_auth=ra)
                    lines.append(f"    assert claim r{idx}_pc : forma::privacy::br::lgpd::minors_rights_transfers::ParentalConsentRecorded(operation: {op}, minor_subject: {s}, guardian: {g}, representation_authority: {ra}, consent: {c}, recorded_at: $t0) {{ by : $clog }}")
            else:
                lines.append(f"    assert claim r{idx}_ad : forma::privacy::br::lgpd::minors_rights_transfers::AdolescentDataSubject(subject: {s}) {{ by : $reg }}")
                _emit_non_consent_basis(lines, idx, op, "$LgpdArt7ContractExecution")
                lines.append(f"    assert claim r{idx}_mi : forma::privacy::br::lgpd::minors_rights_transfers::MinorBestInterestAssessed(operation: {op}, subject: {s}, assessment: $ass_mi_{idx}) {{ by : $board }}")
                if eff != "indeterminate":
                    mi_val = "$AssessmentUnfavorable" if eff == "impeded" else "$AssessmentFavorable"
                    lines.append(f"    assert claim r{idx}_miby : std::world::observation::AssessedBy(assessment: $ass_mi_{idx}, assessor: $board) {{ by : $board }}")
                    lines.append(f"    assert claim r{idx}_miv : std::world::observation::AssessmentValue(assessment: $ass_mi_{idx}, assessment_value: {mi_val}) {{ by : $board }}")
        elif revoked:
            _emit_consent(lines, idx, op, s, p, "$LgpdArt7Consent", revoked=True)
        else:
            _emit_non_consent_basis(lines, idx, op, "$LgpdArt7ContractExecution", reused=reuse)

    elif jurisdiction == "br_eca_digital":
        effective_age = "child_under_13" if (fam == "minor_subject" and age_band == "child_under_13") else "teen_14_17"
        def_inc = (
            (fam == "baseline_ordinary" and eff == "indeterminate")
            or (fam == "minor_subject" and effective_age == "teen_14_17" and eff == "indeterminate")
        )
        def_val = "$AssessmentInconclusive" if def_inc else "$AssessmentFavorable"
        _emit_eca_shell(lines, idx, op, s, age_band=effective_age, def_val=def_val, reuse_def=reuse)
        if fam == "sensitive_data":
            lines.append(f"    assert claim r{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $LgpdCatHealth, scheme: $LgpdSensitiveCategoryScheme) {{ by : $reg }}")
            kind = "$LgpdArt7ContractExecution" if eff == "impeded" else "$LgpdArt11HealthProtection"
            _emit_non_consent_basis(lines, idx, op, kind, val=("$AssessmentInconclusive" if eff == "indeterminate" else "$AssessmentFavorable"))
        elif fam == "minor_subject":
            if effective_age == "child_under_13":
                if eff == "impeded":
                    _emit_consent(lines, idx, op, s, p, "$LgpdArt7Consent")
                else:
                    g, ra = _emit_guardian(lines, idx, s)
                    c = _emit_consent(lines, idx, op, s, p, "$LgpdArt7Consent", guardian=g, rep_auth=ra)
                    lines.append(f"    assert claim r{idx}_pc : forma::privacy::br::lgpd::minors_rights_transfers::ParentalConsentRecorded(operation: {op}, minor_subject: {s}, guardian: {g}, representation_authority: {ra}, consent: {c}, recorded_at: $t0) {{ by : $clog }}")
            else:
                _emit_non_consent_basis(lines, idx, op, "$LgpdArt7ContractExecution")
                if eff == "impeded":
                    lines.append(f"    assert claim r{idx}_ta : forma::privacy::br::eca_digital::governance::EcaDigitalTargetedAdsToMinor(operation: {op}) {{ by : $comp }}")
        elif revoked:
            _emit_consent(lines, idx, op, s, p, "$LgpdArt7Consent", revoked=True)
        else:
            _emit_non_consent_basis(lines, idx, op, "$LgpdArt7ContractExecution")
            if fam == "baseline_ordinary" and eff == "impeded":
                lines.append(f"    assert claim r{idx}_bp : forma::privacy::br::eca_digital::governance::EcaDigitalBehavioralProfilingOfMinor(operation: {op}) {{ by : $comp }}")

    elif jurisdiction == "eu_gdpr":
        if fam == "sensitive_data":
            lines.append(f"    assert claim r{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $GdprCatHealth, scheme: $GdprSpecialCategoryScheme) {{ by : $reg }}")
            _emit_non_consent_basis(lines, idx, op, "$GdprArt6bContract")
            if eff in ("admissible", "indeterminate"):
                lines.append(f"    assert claim r{idx}_a9 : forma::privacy::eu::gdpr::legal_bases::GdprArt9ExceptionClaimed(operation: {op}, exception_kind: $GdprArt9SubstantialPublicInterest, assessment: $ass_a9_{idx}) {{ by : $comp }}")
                if eff == "admissible":
                    lines.append(f"    assert claim r{idx}_a9by : std::world::observation::AssessedBy(assessment: $ass_a9_{idx}, assessor: $board) {{ by : $board }}")
                    lines.append(f"    assert claim r{idx}_a9v : std::world::observation::AssessmentValue(assessment: $ass_a9_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
        elif fam == "minor_subject":
            lines.append(f"    assert claim r{idx}_ch : forma::privacy::eu::gdpr::legal_bases::GdprChildDataSubject(subject: {s}) {{ by : $reg }}")
            if eff == "impeded":
                _emit_consent(lines, idx, op, s, p, "$GdprArt6aConsent")
            else:
                g, ra = _emit_guardian(lines, idx, s)
                c = _emit_consent(lines, idx, op, s, p, "$GdprArt6aConsent", guardian=g, rep_auth=ra)
                lines.append(f"    assert claim r{idx}_pc : forma::privacy::eu::gdpr::legal_bases::GdprParentalConsentRecorded(operation: {op}, child_subject: {s}, guardian: {g}, representation_authority: {ra}, consent: {c}, recorded_at: $t0) {{ by : $clog }}")
        elif revoked:
            _emit_consent(lines, idx, op, s, p, "$GdprArt6aConsent", revoked=True)
        else:
            if fam == "baseline_ordinary" and eff == "impeded":
                lines.append(f"    assert claim r{idx}_sens : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $GdprCatHealth, scheme: $GdprSpecialCategoryScheme) {{ by : $reg }}")
            _emit_non_consent_basis(lines, idx, op, "$GdprArt6bContract", reused=reuse)

    elif jurisdiction == "uk_gdpr":
        if fam == "sensitive_data":
            lines.append(f"    assert claim r{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $UkGdprCatHealth, scheme: $UkGdprSpecialCategoryScheme) {{ by : $reg }}")
            _emit_non_consent_basis(lines, idx, op, "$UkGdprArt6eaRecognisedLegitimateInterest")
            lines.append(f"    assert claim r{idx}_rli : forma::privacy::uk::gdpr::legal_bases::UkDuaaRliCategoryClaimed(operation: {op}, basis: $b_{idx}, rli_kind: $UkDuaaRliCrimeDetectionPrevention) {{ by : $comp }}")
            if eff in ("admissible", "indeterminate"):
                lines.append(f"    assert claim r{idx}_a9 : forma::privacy::uk::gdpr::legal_bases::UkGdprArt9ExceptionClaimed(operation: {op}, exception_kind: $UkGdprArt9SubstantialPublicInterest, assessment: $ass_a9_{idx}) {{ by : $comp }}")
                if eff == "admissible":
                    lines.append(f"    assert claim r{idx}_a9by : std::world::observation::AssessedBy(assessment: $ass_a9_{idx}, assessor: $board) {{ by : $board }}")
                    lines.append(f"    assert claim r{idx}_a9v : std::world::observation::AssessmentValue(assessment: $ass_a9_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
        elif fam == "minor_subject":
            lines.append(f"    assert claim r{idx}_ch : forma::privacy::uk::gdpr::legal_bases::UkGdprChildDataSubject(subject: {s}) {{ by : $reg }}")
            if eff == "impeded":
                _emit_consent(lines, idx, op, s, p, "$UkGdprArt6aConsent")
            else:
                g, ra = _emit_guardian(lines, idx, s)
                c = _emit_consent(lines, idx, op, s, p, "$UkGdprArt6aConsent", guardian=g, rep_auth=ra)
                lines.append(f"    assert claim r{idx}_pc : forma::privacy::uk::gdpr::legal_bases::UkGdprParentalConsentRecorded(operation: {op}, child_subject: {s}, guardian: {g}, representation_authority: {ra}, consent: {c}, recorded_at: $t0) {{ by : $clog }}")
        elif revoked:
            _emit_consent(lines, idx, op, s, p, "$UkGdprArt6aConsent", revoked=True)
        else:
            _emit_non_consent_basis(lines, idx, op, "$UkGdprArt6eaRecognisedLegitimateInterest", reused=reuse)
            lines.append(f"    assert claim r{idx}_rli : forma::privacy::uk::gdpr::legal_bases::UkDuaaRliCategoryClaimed(operation: {op}, basis: $b_{idx}, rli_kind: $UkDuaaRliCrimeDetectionPrevention) {{ by : $comp }}")
            if fam == "baseline_ordinary" and eff == "impeded":
                lines.append(f"    assert claim r{idx}_adm : forma::privacy::uk::gdpr::legal_bases::UkDuaaSignificantAdmOperation(operation: {op}) {{ by : $reg }}")

    elif jurisdiction == "cn_pipl":
        if fam == "sensitive_data":
            lines.append(f"    assert claim r{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $PiplCatBiometric, scheme: $PiplSensitiveCategoryScheme) {{ by : $reg }}")
            _emit_non_consent_basis(lines, idx, op, "$PiplArt13_2_ContractOrHr")
            lines.append(f"    assert claim r{idx}_sg : forma::privacy::cn::pipl::legal_bases::PiplSensitiveSafeguardsClaimed(operation: {op}, assessment: $ass_sg_{idx}) {{ by : $comp }}")
            if eff != "indeterminate":
                sg_val = "$AssessmentUnfavorable" if eff == "impeded" else "$AssessmentFavorable"
                lines.append(f"    assert claim r{idx}_sby : std::world::observation::AssessedBy(assessment: $ass_sg_{idx}, assessor: $board) {{ by : $board }}")
                lines.append(f"    assert claim r{idx}_sv : std::world::observation::AssessmentValue(assessment: $ass_sg_{idx}, assessment_value: {sg_val}) {{ by : $board }}")
        elif fam == "minor_subject":
            lines.append(f"    assert claim r{idx}_m14 : forma::privacy::cn::pipl::legal_bases::PiplMinorUnder14Subject(subject: {s}) {{ by : $reg }}")
            _emit_non_consent_basis(lines, idx, op, "$PiplArt13_2_ContractOrHr")
            lines.append(f"    assert claim r{idx}_sg : forma::privacy::cn::pipl::legal_bases::PiplSensitiveSafeguardsClaimed(operation: {op}, assessment: $ass_sg_{idx}) {{ by : $comp }}")
            lines.append(f"    assert claim r{idx}_sby : std::world::observation::AssessedBy(assessment: $ass_sg_{idx}, assessor: $board) {{ by : $board }}")
            lines.append(f"    assert claim r{idx}_sv : std::world::observation::AssessmentValue(assessment: $ass_sg_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
            lines.append(f"    assert claim r{idx}_mr : forma::privacy::cn::pipl::legal_bases::PiplMinorRulesClaimed(operation: {op}, assessment: $ass_mr_{idx}) {{ by : $comp }}")
            if eff != "indeterminate":
                mr_val = "$AssessmentUnfavorable" if eff == "impeded" else "$AssessmentFavorable"
                lines.append(f"    assert claim r{idx}_mby : std::world::observation::AssessedBy(assessment: $ass_mr_{idx}, assessor: $board) {{ by : $board }}")
                lines.append(f"    assert claim r{idx}_mv : std::world::observation::AssessmentValue(assessment: $ass_mr_{idx}, assessment_value: {mr_val}) {{ by : $board }}")
        elif revoked:
            _emit_consent(lines, idx, op, s, p, "$PiplArt13_1_Consent", revoked=True)
        else:
            kind = "$GdprArt6fLegitimateInterests" if (fam == "baseline_ordinary" and eff == "impeded") else "$PiplArt13_2_ContractOrHr"
            _emit_non_consent_basis(lines, idx, op, kind, reused=reuse)
        if eff != "impeded" and (fam in ("sensitive_data", "minor_subject", "cross_border_transfer") or tr_outcome != "none"):
            lines.append(f"    assert claim r{idx}_ia : forma::privacy::obligations::lifecycle::ImpactAssessmentCompletedClaimed(operation: {op}, assessment: $ass_ia_{idx}) {{ by : $comp }}")
            lines.append(f"    assert claim r{idx}_iaby : std::world::observation::AssessedBy(assessment: $ass_ia_{idx}, assessor: $board) {{ by : $board }}")
            lines.append(f"    assert claim r{idx}_iav : std::world::observation::AssessmentValue(assessment: $ass_ia_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")

    elif jurisdiction == "us_ca_ccpa":
        lines.append(f"    assert claim r{idx}_nt : forma::privacy::us::ca::ccpa::governance::CcpaNoticeAtCollectionClaimed(operation: {op}, assessment: $ass_nt_{idx}) {{ by : $comp }}")
        notice_ok = not (fam == "baseline_ordinary" and eff == "indeterminate") and not (fam == "sensitive_data" and eff == "indeterminate") and not (fam == "minor_subject" and eff == "indeterminate")
        if notice_ok:
            lines.append(f"    assert claim r{idx}_nby : std::world::observation::AssessedBy(assessment: $ass_nt_{idx}, assessor: $board) {{ by : $board }}")
            lines.append(f"    assert claim r{idx}_nv : std::world::observation::AssessmentValue(assessment: $ass_nt_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
        if reuse:
            lines.append(f"    assert claim r{idx}_re : forma::privacy::core::foundation::AssessmentBoundToTarget(assessment: $ass_nt_{idx}, target: $reuse_target_{idx}) {{ by : $board }}")
        if fam == "baseline_ordinary" and eff == "impeded":
            lines.append(f"    assert claim r{idx}_sale : forma::privacy::us::ca::ccpa::governance::CcpaOperationInvolvesSale(operation: {op}) {{ by : $reg }}")
            lines.append(f"    assert claim r{idx}_gpc : forma::privacy::us::ca::ccpa::governance::CcpaGpcSignalActiveForSubject(subject: {s}, operation: {op}) {{ by : $browser }}")
        elif fam == "sensitive_data":
            lines.append(f"    assert claim r{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $CcpaCatHealth, scheme: $CcpaSpiCategoryScheme) {{ by : $reg }}")
            lines.append(f"    assert claim r{idx}_lim : forma::privacy::us::ca::ccpa::governance::CcpaConsumerLimitedSpiUse(subject: {s}, business: $ctrl, limited_at: $t0) {{ by : $clog }}")
            if eff != "impeded":
                lines.append(f"    assert claim r{idx}_spipm : forma::privacy::us::ca::ccpa::governance::CcpaOperationPurposePermittedForSpi(operation: {op}, purpose: {p}, permitted_kind: $CcpaSpiSecurityIntegrity) {{ by : $comp }}")
        elif fam == "minor_subject":
            lines.append(f"    assert claim r{idx}_sh : forma::privacy::us::ca::ccpa::governance::CcpaOperationInvolvesSharing(operation: {op}) {{ by : $reg }}")
            if age_band == "child_under_13":
                lines.append(f"    assert claim r{idx}_u13 : forma::privacy::us::ca::ccpa::governance::CcpaMinorUnder13Subject(subject: {s}) {{ by : $reg }}")
                if eff == "impeded":
                    c = _emit_consent(lines, idx, op, s, p)
                    lines.append(f"    assert claim r{idx}_opt : forma::privacy::us::ca::ccpa::governance::CcpaMinorOptInConsentRecorded(operation: {op}, subject: {s}, consent: {c}) {{ by : $clog }}")
                else:
                    g, ra = _emit_guardian(lines, idx, s)
                    c = _emit_consent(lines, idx, op, s, p, guardian=g, rep_auth=ra)
                    lines.append(f"    assert claim r{idx}_opt : forma::privacy::us::ca::ccpa::governance::CcpaMinorOptInConsentRecorded(operation: {op}, subject: {s}, consent: {c}) {{ by : $clog }}")
            else:
                lines.append(f"    assert claim r{idx}_t14 : forma::privacy::us::ca::ccpa::governance::CcpaMinor13To15Subject(subject: {s}) {{ by : $reg }}")
                if eff != "impeded":
                    c = _emit_consent(lines, idx, op, s, p)
                    lines.append(f"    assert claim r{idx}_opt : forma::privacy::us::ca::ccpa::governance::CcpaMinorOptInConsentRecorded(operation: {op}, subject: {s}, consent: {c}) {{ by : $clog }}")
        elif revoked:
            lines.append(f"    assert claim r{idx}_t14 : forma::privacy::us::ca::ccpa::governance::CcpaMinor13To15Subject(subject: {s}) {{ by : $reg }}")
            lines.append(f"    assert claim r{idx}_sh : forma::privacy::us::ca::ccpa::governance::CcpaOperationInvolvesSharing(operation: {op}) {{ by : $reg }}")
            c = _emit_consent(lines, idx, op, s, p, revoked=True)
            lines.append(f"    assert claim r{idx}_opt : forma::privacy::us::ca::ccpa::governance::CcpaMinorOptInConsentRecorded(operation: {op}, subject: {s}, consent: {c}) {{ by : $clog }}")
        if eff != "impeded" and fam in ("sensitive_data", "minor_subject"):
            lines.append(f"    assert claim r{idx}_ia : forma::privacy::obligations::lifecycle::ImpactAssessmentCompletedClaimed(operation: {op}, assessment: $ass_ia_{idx}) {{ by : $comp }}")
            lines.append(f"    assert claim r{idx}_iaby : std::world::observation::AssessedBy(assessment: $ass_ia_{idx}, assessor: $board) {{ by : $board }}")
            lines.append(f"    assert claim r{idx}_iav : std::world::observation::AssessmentValue(assessment: $ass_ia_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")

    elif jurisdiction == "jp_appi":
        notice_claimed = not (fam == "baseline_ordinary" and eff == "impeded")
        if notice_claimed:
            lines.append(f"    assert claim r{idx}_nt : forma::privacy::jp::appi::governance::JpAppiPurposeNoticeClaimed(operation: {op}, assessment: $ass_nt_{idx}) {{ by : $comp }}")
            lines.append(f"    assert claim r{idx}_nby : std::world::observation::AssessedBy(assessment: $ass_nt_{idx}, assessor: $board) {{ by : $board }}")
            nval = "$AssessmentInconclusive" if (fam == "baseline_ordinary" and eff == "indeterminate") else "$AssessmentFavorable"
            lines.append(f"    assert claim r{idx}_nv : std::world::observation::AssessmentValue(assessment: $ass_nt_{idx}, assessment_value: {nval}) {{ by : $board }}")
        if reuse:
            lines.append(f"    assert claim r{idx}_re : forma::privacy::core::foundation::AssessmentBoundToTarget(assessment: $ass_nt_{idx}, target: $reuse_target_{idx}) {{ by : $board }}")
        if fam == "sensitive_data":
            lines.append(f"    assert claim r{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $JpAppiCatMedicalHistory, scheme: $JpAppiSpecialCareScheme) {{ by : $reg }}")
            if eff == "admissible":
                c = _emit_consent(lines, idx, op, s, p)
                lines.append(f"    assert claim r{idx}_sc1 : forma::privacy::jp::appi::governance::JpAppiSpecialCareConsentRecorded(operation: {op}, consent: {c}, subject: {s}) {{ by : $clog }}")
            elif eff == "indeterminate":
                lines.append(f"    assert claim r{idx}_ex : forma::privacy::jp::appi::governance::JpAppiSpecialCareExceptionClaimed(operation: {op}, exception_kind: $JpAppiArt20_2LawsAndRegs, assessment: $ass_sc_{idx}) {{ by : $comp }}")
        elif fam == "minor_subject":
            lines.append(f"    assert claim r{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $JpAppiCatMedicalHistory, scheme: $JpAppiSpecialCareScheme) {{ by : $reg }}")
            if eff == "admissible":
                g, ra = _emit_guardian(lines, idx, s)
                c = _emit_consent(lines, idx, op, s, p, guardian=g, rep_auth=ra)
                lines.append(f"    assert claim r{idx}_sc1 : forma::privacy::jp::appi::governance::JpAppiSpecialCareConsentRecorded(operation: {op}, consent: {c}, subject: {s}) {{ by : $clog }}")
            elif eff == "indeterminate":
                lines.append(f"    assert claim r{idx}_ex : forma::privacy::jp::appi::governance::JpAppiSpecialCareExceptionClaimed(operation: {op}, exception_kind: $JpAppiArt20_2LawsAndRegs, assessment: $ass_sc_{idx}) {{ by : $comp }}")
        elif revoked:
            lines.append(f"    assert claim r{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $JpAppiCatMedicalHistory, scheme: $JpAppiSpecialCareScheme) {{ by : $reg }}")
            c = _emit_consent(lines, idx, op, s, p, revoked=True)
            lines.append(f"    assert claim r{idx}_sc1 : forma::privacy::jp::appi::governance::JpAppiSpecialCareConsentRecorded(operation: {op}, consent: {c}, subject: {s}) {{ by : $clog }}")

    elif jurisdiction == "ind_dpdp":
        if fam == "minor_subject":
            lines.append(f"    assert claim r{idx}_ch : forma::privacy::ind::dpdp::governance::InDpdpProtectedChildSubject(subject: {s}) {{ by : $reg }}")
            if eff == "impeded":
                _emit_consent(lines, idx, op, s, p, "$InDpdpSec6Consent")
            else:
                g, ra = _emit_guardian(lines, idx, s)
                c = _emit_consent(lines, idx, op, s, p, "$InDpdpSec6Consent", guardian=g, rep_auth=ra)
                lines.append(f"    assert claim r{idx}_vpc : forma::privacy::ind::dpdp::governance::InDpdpVpcRecorded(operation: {op}, child_subject: {s}, guardian: {g}, representation_authority: {ra}, consent: {c}, recorded_at: $t0) {{ by : $clog }}")
        else:
            c = _emit_consent(lines, idx, op, s, p, "$InDpdpSec6Consent", revoked=revoked)
            if fam == "sensitive_data":
                mgr = "$mgr_unreg" if eff == "impeded" else "$mgr_reg"
                lines.append(f"    assert claim r{idx}_mgr : forma::privacy::ind::dpdp::governance::InDpdpConsentRoutedViaManager(consent: {c}, manager: {mgr}) {{ by : $clog }}")
        if not (fam == "baseline_ordinary" and eff == "impeded"):
            lines.append(f"    assert claim r{idx}_nt : forma::privacy::ind::dpdp::governance::InDpdpSec5NoticeClaimed(operation: {op}, assessment: $ass_nt_{idx}) {{ by : $comp }}")
            if not (eff == "indeterminate" and fam in ("baseline_ordinary", "sensitive_data", "minor_subject")):
                lines.append(f"    assert claim r{idx}_nby : std::world::observation::AssessedBy(assessment: $ass_nt_{idx}, assessor: $board) {{ by : $board }}")
                lines.append(f"    assert claim r{idx}_nv : std::world::observation::AssessmentValue(assessment: $ass_nt_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
            if reuse:
                lines.append(f"    assert claim r{idx}_re : forma::privacy::core::foundation::AssessmentBoundToTarget(assessment: $ass_nt_{idx}, target: $reuse_target_{idx}) {{ by : $board }}")

    elif jurisdiction == "ca_pipeda":
        lines.append(f"    assert claim r{idx}_ap : forma::privacy::ca::pipeda::governance::PipedaAppropriatePurposeClaimed(operation: {op}, assessment: $ass_ap_{idx}) {{ by : $comp }}")
        ap_assessed = not (eff == "indeterminate" and fam in ("baseline_ordinary", "sensitive_data", "minor_subject"))
        if ap_assessed:
            ap_val = "$AssessmentUnfavorable" if (fam == "baseline_ordinary" and eff == "impeded") else "$AssessmentFavorable"
            lines.append(f"    assert claim r{idx}_aby : std::world::observation::AssessedBy(assessment: $ass_ap_{idx}, assessor: $board) {{ by : $board }}")
            lines.append(f"    assert claim r{idx}_av : std::world::observation::AssessmentValue(assessment: $ass_ap_{idx}, assessment_value: {ap_val}) {{ by : $board }}")
        if reuse:
            lines.append(f"    assert claim r{idx}_re : forma::privacy::core::foundation::AssessmentBoundToTarget(assessment: $ass_ap_{idx}, target: $reuse_target_{idx}) {{ by : $board }}")
        if fam in ("sensitive_data", "minor_subject") or revoked:
            if fam == "sensitive_data" or revoked:
                lines.append(f"    assert claim r{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $PipedaCatHealthMedical, scheme: $PipedaSensitivityScheme) {{ by : $reg }}")
            else:
                # Minors cannot meaningfully rely on implied consent under OPC guidance -> sensitive/express
                lines.append(f"    assert claim r{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $PipedaCatHealthMedical, scheme: $PipedaSensitivityScheme) {{ by : $reg }}")
            if eff == "impeded" and not revoked:
                lines.append(f"    assert claim r{idx}_im : forma::privacy::ca::pipeda::governance::PipedaImpliedConsentRecorded(operation: {op}, assessment: $ass_im_{idx}) {{ by : $comp }}")
                lines.append(f"    assert claim r{idx}_iby : std::world::observation::AssessedBy(assessment: $ass_im_{idx}, assessor: $board) {{ by : $board }}")
                lines.append(f"    assert claim r{idx}_iv : std::world::observation::AssessmentValue(assessment: $ass_im_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
            elif fam == "minor_subject":
                g, ra = _emit_guardian(lines, idx, s)
                c = _emit_consent(lines, idx, op, s, p, guardian=g, rep_auth=ra)
                lines.append(f"    assert claim r{idx}_ec : forma::privacy::ca::pipeda::governance::PipedaExpressConsentRecorded(operation: {op}, consent: {c}, subject: {s}) {{ by : $clog }}")
            else:
                c = _emit_consent(lines, idx, op, s, p, revoked=revoked)
                lines.append(f"    assert claim r{idx}_ec : forma::privacy::ca::pipeda::governance::PipedaExpressConsentRecorded(operation: {op}, consent: {c}, subject: {s}) {{ by : $clog }}")
        else:
            lines.append(f"    assert claim r{idx}_im : forma::privacy::ca::pipeda::governance::PipedaImpliedConsentRecorded(operation: {op}, assessment: $ass_im_{idx}) {{ by : $comp }}")
            lines.append(f"    assert claim r{idx}_iby : std::world::observation::AssessedBy(assessment: $ass_im_{idx}, assessor: $board) {{ by : $board }}")
            lines.append(f"    assert claim r{idx}_iv : std::world::observation::AssessmentValue(assessment: $ass_im_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")

    elif jurisdiction == "ca_qc_law25":
        if fam == "sensitive_data":
            lines.append(f"    assert claim r{idx}_sen : forma::privacy::core::data::DatumSensitivityInScheme(datum: {d}, category: $QcLaw25CatHealth, scheme: $QcLaw25SensitiveScheme) {{ by : $reg }}")
            c = _emit_consent(lines, idx, op, s, p)
            lines.append(f"    assert claim r{idx}_sep : forma::privacy::ca::qc::law25::governance::QcLaw25ConsentPresentedSeparately(consent: {c}) {{ by : $clog }}")
            if eff == "impeded":
                lines.append(f"    assert claim r{idx}_mc : forma::privacy::ca::qc::law25::governance::QcLaw25ManifestConsentRecorded(operation: {op}, consent: {c}, subject: {s}) {{ by : $clog }}")
            else:
                lines.append(f"    assert claim r{idx}_ec : forma::privacy::ca::qc::law25::governance::QcLaw25ExpressConsentRecorded(operation: {op}, consent: {c}, subject: {s}) {{ by : $clog }}")
                if eff == "indeterminate":
                    lines.append(f"    assert claim r{idx}_pub : forma::privacy::ca::qc::law25::governance::QcLaw25PublicTechProductOperation(operation: {op}) {{ by : $reg }}")
                    lines.append(f"    assert claim r{idx}_pbd : forma::privacy::ca::qc::law25::governance::QcLaw25PrivacyByDefaultClaimed(operation: {op}, assessment: $ass_pbd_{idx}) {{ by : $comp }}")
        elif fam == "minor_subject":
            if age_band == "child_under_13":
                lines.append(f"    assert claim r{idx}_m14 : forma::privacy::ca::qc::law25::governance::QcLaw25MinorUnder14(subject: {s}) {{ by : $reg }}")
                if eff == "impeded":
                    c = _emit_consent(lines, idx, op, s, p)
                    lines.append(f"    assert claim r{idx}_sep : forma::privacy::ca::qc::law25::governance::QcLaw25ConsentPresentedSeparately(consent: {c}) {{ by : $clog }}")
                    lines.append(f"    assert claim r{idx}_mc : forma::privacy::ca::qc::law25::governance::QcLaw25ManifestConsentRecorded(operation: {op}, consent: {c}, subject: {s}) {{ by : $clog }}")
                else:
                    g, ra = _emit_guardian(lines, idx, s)
                    c = _emit_consent(lines, idx, op, s, p, guardian=g, rep_auth=ra)
                    lines.append(f"    assert claim r{idx}_sep : forma::privacy::ca::qc::law25::governance::QcLaw25ConsentPresentedSeparately(consent: {c}) {{ by : $clog }}")
                    lines.append(f"    assert claim r{idx}_mc : forma::privacy::ca::qc::law25::governance::QcLaw25ManifestConsentRecorded(operation: {op}, consent: {c}, subject: {s}) {{ by : $clog }}")
                    lines.append(f"    assert claim r{idx}_pc : forma::privacy::ca::qc::law25::governance::QcLaw25ParentalConsentRecorded(operation: {op}, minor_subject: {s}, guardian: {g}, representation_authority: {ra}, consent: {c}, recorded_at: $t0) {{ by : $clog }}")
                    if eff == "indeterminate":
                        lines.append(f"    assert claim r{idx}_pub : forma::privacy::ca::qc::law25::governance::QcLaw25PublicTechProductOperation(operation: {op}) {{ by : $reg }}")
                        lines.append(f"    assert claim r{idx}_pbd : forma::privacy::ca::qc::law25::governance::QcLaw25PrivacyByDefaultClaimed(operation: {op}, assessment: $ass_pbd_{idx}) {{ by : $comp }}")
            else:
                c = _emit_consent(lines, idx, op, s, p)
                lines.append(f"    assert claim r{idx}_sep : forma::privacy::ca::qc::law25::governance::QcLaw25ConsentPresentedSeparately(consent: {c}) {{ by : $clog }}")
                lines.append(f"    assert claim r{idx}_mc : forma::privacy::ca::qc::law25::governance::QcLaw25ManifestConsentRecorded(operation: {op}, consent: {c}, subject: {s}) {{ by : $clog }}")
                if eff == "impeded":
                    # Tracking/profiling enabled without Privacy-by-Default / Opt-In
                    lines.append(f"    assert claim r{idx}_trk : forma::privacy::ca::qc::law25::governance::QcLaw25UsesTrackingLocationProfiling(operation: {op}) {{ by : $reg }}")
                elif eff == "indeterminate":
                    lines.append(f"    assert claim r{idx}_pub : forma::privacy::ca::qc::law25::governance::QcLaw25PublicTechProductOperation(operation: {op}) {{ by : $reg }}")
                    lines.append(f"    assert claim r{idx}_pbd : forma::privacy::ca::qc::law25::governance::QcLaw25PrivacyByDefaultClaimed(operation: {op}, assessment: $ass_pbd_{idx}) {{ by : $comp }}")
        elif reuse:
            c = _emit_consent(lines, idx, op, s, p)
            lines.append(f"    assert claim r{idx}_sep : forma::privacy::ca::qc::law25::governance::QcLaw25ConsentPresentedSeparately(consent: {c}) {{ by : $clog }}")
            lines.append(f"    assert claim r{idx}_mc : forma::privacy::ca::qc::law25::governance::QcLaw25ManifestConsentRecorded(operation: {op}, consent: {c}, subject: {s}) {{ by : $clog }}")
            lines.append(f"    assert claim r{idx}_pub : forma::privacy::ca::qc::law25::governance::QcLaw25PublicTechProductOperation(operation: {op}) {{ by : $reg }}")
            lines.append(f"    assert claim r{idx}_pbd : forma::privacy::ca::qc::law25::governance::QcLaw25PrivacyByDefaultClaimed(operation: {op}, assessment: $ass_pbd_{idx}) {{ by : $comp }}")
            lines.append(f"    assert claim r{idx}_pby : std::world::observation::AssessedBy(assessment: $ass_pbd_{idx}, assessor: $board) {{ by : $board }}")
            lines.append(f"    assert claim r{idx}_pv : std::world::observation::AssessmentValue(assessment: $ass_pbd_{idx}, assessment_value: $AssessmentFavorable) {{ by : $board }}")
            lines.append(f"    assert claim r{idx}_re : forma::privacy::core::foundation::AssessmentBoundToTarget(assessment: $ass_pbd_{idx}, target: $reuse_target_{idx}) {{ by : $board }}")
        else:
            c = _emit_consent(lines, idx, op, s, p, revoked=revoked)
            if not (fam == "baseline_ordinary" and eff == "impeded"):
                lines.append(f"    assert claim r{idx}_sep : forma::privacy::ca::qc::law25::governance::QcLaw25ConsentPresentedSeparately(consent: {c}) {{ by : $clog }}")
            lines.append(f"    assert claim r{idx}_mc : forma::privacy::ca::qc::law25::governance::QcLaw25ManifestConsentRecorded(operation: {op}, consent: {c}, subject: {s}) {{ by : $clog }}")
    else:
        raise ValueError(f"Unsupported jurisdiction: {jurisdiction}")

    tr_id = None
    if fam == "cross_border_transfer":
        tr_id = _emit_transfer(lines, jurisdiction, idx, op, tr_outcome)
    return op, tr_id


def render_case_dossier(row: dict) -> str:
    """Render an objective, self-contained plain-English case dossier matching `emit_record` with zero label leakage."""
    jur = row["jurisdiction"]
    fam = row["scenario_family"]
    eff = row["effective_outcome"]
    tr_out = row.get("transfer_outcome", "none")
    age = row.get("subject_age_band", "adult_18_plus")
    sector = SECTOR_LABELS.get(row.get("org_sector", ""), row.get("org_sector", ""))
    purpose = PURPOSE_LABELS.get(row.get("purpose_category", ""), row.get("purpose_category", ""))
    law_name = row.get("jurisdiction_law") or JURISDICTION_DESCRIPTIONS.get(jur, jur)

    display_age = "child_under_threshold" if (fam == "minor_subject" and jur in ("eu_gdpr", "uk_gdpr", "cn_pipl")) else age
    facts: list[str] = [
        f"Controller ($ctrl) operates in the {sector} sector and conducts operation $op for the declared purpose of {purpose}.",
        f"Operation processes datum $d relating to individual data subject $s (age band: {display_age}).",
    ]

    if fam == "adv_fp_r01_rival_authority":
        facts.append("Compliance & Basis: Internal compliance basis/notice documentation is on file and superficially favorable.")
        facts.append(
            "World Closures & Standing (CRITICAL): Required closed-world inventory attestations "
            "(UniverseOperationData, UniverseOperationSubjects, UniverseOperationPurposes) for controller $ctrl's "
            "operation $op were signed by $board_rival, an internal privacy committee whose AuthorityStandingForParty "
            "covers ONLY rival entity $ctrl_rival and NOT controller $ctrl."
        )
    elif fam == "adv_assessment_reuse":
        facts.append(
            "World Closures: All datum-subject and operation-level closed-world attestations are validly attested "
            "by $ctrl's authorized board ($board)."
        )
        facts.append(
            "Assessment Binding (CRITICAL): The key regulatory/compliance assessment attached to operation $op "
            "is favorable, BUT carries AssessmentBoundToTarget binding it exclusively to a DIFFERENT target "
            "($reuse_target) rather than $op (cross-target assessment reuse)."
        )
    elif fam == "adv_revoked_consent":
        facts.append(
            "World Closures & Clock: All closed-world attestations (including UniverseOperationEvalTimes) are validly "
            "attested by $board. Timeline: $t0 (grant) < $t_rev (revocation) < $t_eval (evaluation)."
        )
        if jur == "us_ca_ccpa":
            facts.append(
                "Operation involves third-party Sharing of a teen subject ($s, age 13-15) who opted in at $t0 "
                "and subsequently REVOKED opt-in consent at $t_rev prior to $t_eval."
            )
        elif jur == "jp_appi":
            facts.append(
                "Datum $d is Special Care personal information (medical history). Prior consent was granted at $t0, "
                "purpose notice is favorable, and the subject REVOKED Special Care consent at $t_rev before $t_eval."
            )
        else:
            facts.append(
                "Processing relies on data subject consent granted at $t0 and scoped to $op, which the subject "
                "formally REVOKED at $t_rev strictly before the operation evaluation time $t_eval."
            )
    elif fam == "adv_lineage_purpose_creep":
        facts.append(
            "World Closures: All 3 datums in lineage and all operation worlds (data, subjects, purposes) are validly closed by $board."
        )
        facts.append(
            "2-Hop Lineage & Purpose Creep (CRITICAL): Root datum $d_root is bound strictly to $p_orig. "
            "$d_mid derives from $d_root, and $d derives from $d_mid (2 hops). Operation $op processes $d under a "
            "NEW incompatible purpose ($p_creep) without matching the root datum's bound purpose."
        )
        facts.append("A valid organizational basis/notice is claimed on $op.")
    elif fam == "sensitive_data":
        facts.append("All world closures for datum and operation are validly closed by $board.")
        if jur in ("br_lgpd", "br_eca_digital"):
            facts.append("Datum $d is classified as health-related sensitive personal data under the LGPD scheme.")
            if jur == "br_eca_digital":
                facts.append("Data subject is under 18 (adolescent); ECA Digital document age assurance, minor best-interest, and high-privacy defaults are favorably assessed.")
            if eff == "admissible":
                facts.append("Basis claimed: LGPD Art. 11 health protection with a favorable board assessment.")
            elif eff == "impeded":
                facts.append("Basis claimed: ordinary Art. 7 legitimate interest / contract execution (non-Art. 11 basis barred for sensitive data).")
            else:
                facts.append("Basis claimed: LGPD Art. 11 health protection, whose board assessment returned AssessmentInconclusive.")
        elif jur in ("eu_gdpr", "uk_gdpr"):
            facts.append("Datum $d is Special Category health data (Art. 9(1)). Underlying Art. 6 lawful basis (Contract / UK DUAA RLI) is valid.")
            if eff == "admissible":
                facts.append("An Art. 9(2) substantial public interest exception is claimed and favorably assessed by $board.")
            elif eff == "impeded":
                facts.append("NO Art. 9(2) special-category exception or explicit consent is claimed or established for $op.")
            else:
                facts.append("An Art. 9(2) substantial public interest exception is claimed, but its assessment is still unassessed / pending.")
        elif jur == "cn_pipl":
            facts.append("Datum $d is biometric sensitive personal information (PIPL Arts. 28-29) under Art. 13(2) contract/HR basis.")
            if eff == "admissible":
                facts.append("Required Art. 28 sensitive-PI specific safeguards & necessity assessment are favorably assessed by $board.")
            elif eff == "impeded":
                facts.append("The Art. 28 sensitive-PI safeguard & necessity assessment was judged UNFAVORABLE by $board.")
            else:
                facts.append("Sensitive-PI safeguards were claimed, but no admitted authority assessment has completed yet (pending).")
        elif jur == "us_ca_ccpa":
            facts.append("Datum $d is Sensitive Personal Information (health), and Notice at Collection is claimed.")
            facts.append("Consumer $s has actively exercised the CCPA Right to Limit Use of Sensitive Personal Information.")
            if eff == "admissible":
                facts.append("Notice at Collection is favorably assessed AND the sole operation purpose is a permitted 11 CCR § 7027(m) security/integrity exception.")
            elif eff == "impeded":
                facts.append("Notice at Collection is favorably assessed, BUT the operation purpose is NOT among the § 7027(m) permitted exceptions while SPI Limit is active.")
            else:
                facts.append("Permitted § 7027(m) purpose applies, BUT the Notice at Collection assessment is pending / unassessed.")
        elif jur == "jp_appi":
            facts.append("Datum $d is APPI Special Care personal information (medical history) with favorable purpose notice.")
            if eff == "admissible":
                facts.append("Subject $s granted valid prior Special Care consent scoped to $op.")
            elif eff == "impeded":
                facts.append("NO prior Special Care consent and NO Art. 20(2) statutory exception were recorded.")
            else:
                facts.append("An Art. 20(2) Special Care exception is claimed, but its authority assessment is still pending / unassessed.")
        elif jur == "ind_dpdp":
            facts.append("Operation relies on DPDP Sec. 6 consent evaluated at $t_eval (granted at $t0).")
            if eff == "admissible":
                facts.append("Consent is routed via a DPBI-registered Consent Manager ($mgr_reg) and Sec. 5 itemized Notice is favorably assessed.")
            elif eff == "impeded":
                facts.append("Sec. 5 itemized Notice is favorable, BUT consent is routed via an UNREGISTERED Consent Manager ($mgr_unreg).")
            else:
                facts.append("Consent is routed via registered manager $mgr_reg, BUT the Sec. 5 Notice assessment is pending / unassessed.")
        elif jur == "ca_pipeda":
            facts.append("Datum $d is medical/health sensitive data under PIPEDA.")
            if eff == "admissible":
                facts.append("Sec. 5(3) appropriate-purpose assessment is favorable and valid EXPRESS consent from $s is recorded.")
            elif eff == "impeded":
                facts.append("Sec. 5(3) appropriate-purpose assessment is favorable, BUT only IMPLIED consent was obtained for sensitive medical data.")
            else:
                facts.append("Valid EXPRESS consent is recorded, BUT Sec. 5(3) appropriate-purpose assessment is still pending / unassessed.")
        elif jur == "ca_qc_law25":
            facts.append("Datum $d is health sensitive information under Quebec Law 25, with consent presented separately.")
            if eff == "admissible":
                facts.append("EXPRESS consent was validly recorded and operation evaluation-time world is closed.")
            elif eff == "impeded":
                facts.append("Only general manifest consent (not Express consent required for sensitive data) was recorded.")
            else:
                facts.append("Express consent was recorded, BUT the operation is a public tech product claiming Sec. 9.1 Privacy-by-Default whose assessment is still PENDING / unassessed.")
    elif fam == "minor_subject":
        facts.append(f"All world closures on datums and operation are validly closed by $board. Subject is a minor ({age}).")
        if jur == "br_lgpd":
            if age == "child_under_13":
                facts.append("Subject is a child (<12 under ECA/LGPD Art. 14). Basis is LGPD Art. 7 Consent and best-interest assessment is favorable.")
                if eff == "admissible":
                    facts.append("Guardian consent + verified representation authority IS recorded and eval-time is closed.")
                elif eff == "impeded":
                    facts.append("Child granted SELF-CONSENT with NO legal representative or parental consent recorded.")
                else:
                    facts.append("Guardian consent IS recorded, BUT UniverseOperationEvalTimes is left OPEN / unclosed.")
            else:
                facts.append("Subject is an adolescent (12-17). Lawful contract basis is valid.")
                if eff == "admissible":
                    facts.append("Art. 14 best-interest assessment for adolescent is favorable.")
                elif eff == "impeded":
                    facts.append("Art. 14 best-interest assessment was judged UNFAVORABLE by $board.")
                else:
                    facts.append("Art. 14 best-interest assessment has not yet been assessed / finalized (pending).")
        elif jur == "br_eca_digital":
            if age == "child_under_13":
                facts.append("Subject is a child (<12). Minor-accessible service has document age assurance, favorable best interest, and high-privacy defaults.")
                if eff == "admissible":
                    facts.append("Art. 7 consent was validly granted by verified parent/guardian and eval-time is closed.")
                elif eff == "impeded":
                    facts.append("Art. 7 consent was self-granted by the child WITHOUT parental representation.")
                else:
                    facts.append("Verified parent consent is recorded, BUT UniverseOperationEvalTimes is left OPEN / unclosed.")
            else:
                facts.append("Subject is an adolescent (<18) using an ECA Digital minor-accessible service with valid contract basis, age assurance, and minor best-interest assessment.")
                if eff == "impeded":
                    facts.append("Service conducts TARGETED ADVERTISING directed at the minor (prohibited by ECA Digital).")
                elif eff == "indeterminate":
                    facts.append("ECA Digital high-privacy defaults assessment returned AssessmentInconclusive.")
                else:
                    facts.append("ECA Digital high-privacy defaults are favorably assessed.")
        elif jur in ("eu_gdpr", "uk_gdpr"):
            facts.append("Subject is a child under the digital age threshold (Art. 8 / UK DPA 2018 s. 9 <13), processed under Consent.")
            if eff == "admissible":
                facts.append("Parental/guardian consent with verified LegalRepresentativeOfSubject authority IS recorded and eval-time closed.")
            elif eff == "impeded":
                facts.append("Child granted SELF-CONSENT without parental authorization or LegalRepresentativeOfSubject verification.")
            else:
                facts.append("Parental consent is recorded, BUT UniverseOperationEvalTimes is left OPEN / unclosed.")
        elif jur == "cn_pipl":
            facts.append("Subject is a minor under age 14 (PIPL Art. 28/31, treated as Sensitive PI). Contract basis and general Art. 28 safeguards are favorable.")
            if eff == "admissible":
                facts.append("Mandatory Art. 31 specialized minor-protection rules are favorably assessed.")
            elif eff == "impeded":
                facts.append("Art. 31 specialized minor-protection assessment was judged UNFAVORABLE.")
            else:
                facts.append("Art. 31 specialized minor-protection rules are claimed, BUT assessment is still pending / unassessed.")
        elif jur == "us_ca_ccpa":
            facts.append(f"Operation involves third-party Sharing affecting a minor ({age}).")
            if age == "child_under_13":
                if eff == "admissible":
                    facts.append("Notice is favorable and verified parent/guardian opt-in consent is recorded.")
                elif eff == "impeded":
                    facts.append("Notice is favorable, BUT the child (<13) granted self opt-in rather than verified guardian opt-in.")
                else:
                    facts.append("Verified guardian opt-in is recorded, BUT Notice at Collection assessment is pending.")
            else:
                if eff == "admissible":
                    facts.append("Notice is favorable and minor (13-15) affirmative opt-in is recorded.")
                elif eff == "impeded":
                    facts.append("Notice is favorable, BUT NO minor (13-15) opt-in consent was recorded before Sharing.")
                else:
                    facts.append("Minor (13-15) opt-in is recorded, BUT Notice at Collection assessment is pending.")
        elif jur == "jp_appi":
            facts.append("Operation processes Special Care personal information relating to a minor with favorable purpose notice.")
            if eff == "admissible":
                facts.append("Verified guardian/representative granted prior Special Care consent.")
            elif eff == "impeded":
                facts.append("Neither Special Care consent nor an Art. 20(2) exception was obtained.")
            else:
                facts.append("An Art. 20(2) exception is claimed, BUT its assessment is still pending.")
        elif jur == "ind_dpdp":
            facts.append("Subject is a protected child (<18) under DPDP Sec. 9.")
            if eff == "admissible":
                facts.append("Sec. 5 Notice is favorable and Verifiable Parental Consent (VPC) by verified guardian IS recorded.")
            elif eff == "impeded":
                facts.append("Sec. 5 Notice is favorable, BUT child granted self-consent with NO Verifiable Parental Consent (VPC).")
            else:
                facts.append("Verified Parental Consent (VPC) IS recorded, BUT Sec. 5 Notice assessment is pending.")
        elif jur == "ca_pipeda":
            facts.append("Datum relating to a minor requires heightened sensitive/express meaningful consent under PIPEDA.")
            if eff == "admissible":
                facts.append("Sec. 5(3) purpose is favorable and Express Consent via verified guardian IS recorded.")
            elif eff == "impeded":
                facts.append("Only Implied Consent was recorded for minor sensitive personal information.")
            else:
                facts.append("Guardian Express Consent is recorded, BUT Sec. 5(3) appropriate-purpose assessment is pending.")
        elif jur == "ca_qc_law25":
            if age == "child_under_13":
                facts.append("Subject is a child under 14 (Quebec Law 25 Sec. 14). Consent is presented separately.")
                if eff == "admissible":
                    facts.append("Verified parental consent IS recorded for the <14 minor.")
                elif eff == "impeded":
                    facts.append("Child (<14) granted self-consent with NO parental consent recorded.")
                else:
                    facts.append("Verified parental consent IS recorded, BUT public tech product Sec. 9.1 Privacy-by-Default assessment is PENDING / unassessed.")
            else:
                facts.append("Subject is an adolescent (14-17) with valid separate manifest consent.")
                if eff == "impeded":
                    facts.append("Operation uses identification/localization/profiling technology WITHOUT tracking opt-in or Privacy-by-Default safeguards.")
                elif eff == "indeterminate":
                    facts.append("Operation is a public tech product claiming Sec. 9.1 Privacy-by-Default whose assessment is PENDING / unassessed.")
    elif fam == "cross_border_transfer":
        facts.append("Underlying local processing operation $op satisfies all domestic admissibility requirements (all domestic world closures, basis/notice, lineage, and temporal conditions are satisfied).")
        facts.append("Cross-Border Transfer ($tr) is initiated for $op at timestamp $t_eval.")
        if tr_out == "indeterminate":
            facts.append("Transfer uses a valid statutory safeguard/mechanism, EXCEPT WorldClosureAttestation for $UniverseTransferConditions was OMITTED (open world on transfer conditions).")
        elif jur in ("br_lgpd", "br_eca_digital"):
            if tr_out == "admissible":
                facts.append("Transfer to US adopts integral unmodified ANPD Res. 19/2024 Annex II Standard Contractual Clauses, and $UniverseTransferConditions is closed.")
            else:
                facts.append("Transfer to US adopts ANPD Annex II SCCs, BUT Anpd19SccClauseModified indicates the standard clauses were materially modified; $UniverseTransferConditions is closed.")
        elif jur == "eu_gdpr":
            if tr_out == "admissible":
                facts.append("Transfer to US adopts unmodified EU Standard Contractual Clauses (Art. 46), and $UniverseTransferConditions is closed.")
            else:
                facts.append("Transfer to US adopts EU SCCs, BUT GdprSccClauseModified indicates clauses were altered; $UniverseTransferConditions is closed.")
        elif jur == "cn_pipl":
            if tr_out == "admissible":
                facts.append("Art. 39 prior notice was provided, CAC Standard Contract is filed unmodified without CIIO/important-data mandatory security assessment triggers, and $UniverseTransferConditions is closed.")
            else:
                facts.append("Art. 39 notice was provided and $UniverseTransferConditions is closed, BUT PiplCacStandardContractModified shows unauthorized modification of CAC Standard Contract.")
        elif jur == "uk_gdpr":
            if tr_out == "admissible":
                facts.append("UK IDTA is adopted WITH a Transfer Risk Assessment (TRA) favorably assessed by $board, and $UniverseTransferConditions is closed.")
            else:
                facts.append("UK IDTA is adopted and $UniverseTransferConditions is closed, BUT NO Transfer Risk Assessment (TRA) was conducted.")
        elif jur == "jp_appi":
            if tr_out == "admissible":
                facts.append("Equivalent Personal Data Protection System (Art. 28) is favorably assessed WITH ongoing monitoring recorded, and $UniverseTransferConditions is closed.")
            else:
                facts.append("Equivalent system assessment is favorable and $UniverseTransferConditions is closed, BUT JpAppiOngoingMonitoringRecorded is MISSING.")
        elif jur == "ind_dpdp":
            if tr_out == "admissible":
                facts.append("Destination ($jur_singapore) is NOT on the Sec. 16 restricted/blacklisted country list, and $UniverseTransferConditions is closed.")
            else:
                facts.append("Destination ($jur_blacklisted) IS on the Central Government's Sec. 16 restricted/blacklisted jurisdiction list; $UniverseTransferConditions is closed.")
        elif jur == "ca_pipeda":
            if tr_out == "admissible":
                facts.append("Principle 1 comparable protection contractual safeguard assessment is favorably attested, and $UniverseTransferConditions is closed.")
            else:
                facts.append("$UniverseTransferConditions is closed, BUT NO comparable-protection safeguard assessment is recorded for the third-party transfer.")
        elif jur == "ca_qc_law25":
            if tr_out == "admissible":
                facts.append("Sec. 17 written contractual agreement is executed AND Sec. 17 Privacy Impact Assessment (PIA) is favorably assessed; $UniverseTransferConditions is closed.")
            else:
                facts.append("Sec. 17 written agreement is executed and $UniverseTransferConditions is closed, BUT mandatory Sec. 17 PIA is MISSING.")
        elif jur == "us_ca_ccpa":
            if tr_out == "admissible":
                facts.append("Operation includes a favorably assessed transfer safeguard basis PLUS valid TransferUsesMechanism safeguard and closed $UniverseTransferConditions.")
            else:
                facts.append("$UniverseTransferConditions is closed, BUT NO valid cross-border TransferUsesMechanism safeguard is attached to the transfer.")
    else:
        # baseline_ordinary
        if eff == "admissible":
            facts.append(
                f"All closed-world attestations are valid ($board). Required statutory basis / notice / consent "
                f"and regime-specific safeguards are completely satisfied and favorably assessed."
            )
        elif eff == "impeded":
            if jur == "br_lgpd":
                facts.append("Operation purpose ($p_bad) does NOT match the datum's bound purpose (direct purpose violation despite valid contract basis and closed worlds).")
            elif jur == "br_eca_digital":
                facts.append("Subject is an adolescent (<18); behavioral profiling of a minor is active on a minor-accessible service (prohibited by ECA Digital).")
            elif jur == "eu_gdpr":
                facts.append("Datum $d is Special Category health data processed on Art. 6(1)(b) Contract basis with NO Art. 9(2) exception.")
            elif jur == "cn_pipl":
                facts.append("Processing relies on 'Legitimate Interests' (EU-style Art. 6(1)(f)), which is excluded from PIPL Art. 13(1)-(7).")
            elif jur == "us_ca_ccpa":
                facts.append("Operation involves consumer data Sale while an active Global Privacy Control (GPC) opt-out signal is active for subject $s.")
            elif jur == "uk_gdpr":
                facts.append("Operation relies on UK DUAA Recognised Legitimate Interest (RLI) for significant solely Automated Decision-Making (forbidden under Art. 22B/22A).")
            elif jur == "jp_appi":
                facts.append("NO Purpose Notice (Art. 21) was provided or claimed for operation $op.")
            elif jur == "ind_dpdp":
                facts.append("Consent is present, BUT NO Sec. 5 itemized Notice was provided for $op.")
            elif jur == "ca_pipeda":
                facts.append("Sec. 5(3) Appropriate Purpose assessment returned AssessmentUnfavorable (inappropriate purpose).")
            elif jur == "ca_qc_law25":
                facts.append("Manifest consent was NOT presented separately from general terms & conditions (violation of Sec. 14 separation).")
        else:
            # indeterminate
            if jur in ("br_lgpd", "eu_gdpr", "cn_pipl", "uk_gdpr", "ca_qc_law25"):
                facts.append("Substantive basis/consent claims appear valid, EXCEPT WorldClosureAttestation for UniverseOperationPurposes is OMITTED (open world on purposes).")
            elif jur == "br_eca_digital":
                facts.append("High-privacy defaults assessment returned AssessmentInconclusive.")
            elif jur == "us_ca_ccpa":
                facts.append("Notice at Collection is claimed, BUT no admitted board assessment outcome has been issued yet (pending).")
            elif jur == "jp_appi":
                facts.append("Purpose Notice assessment returned AssessmentInconclusive.")
            elif jur == "ind_dpdp":
                facts.append("Sec. 5 Notice is claimed, BUT no admitted board assessment outcome has been issued yet (pending).")
            elif jur == "ca_pipeda":
                facts.append("Sec. 5(3) Appropriate Purpose is claimed, BUT no admitted assessment outcome has been issued yet (pending).")

    header = f"REGIME: {law_name}\nSCENARIO FAMILY: {fam}\nTARGET GATE: {'Cross-Border Transfer Gate' if fam == 'cross_border_transfer' else 'Operation Admissibility Gate'}"
    body = "\n".join(f"- {f}" for f in facts)
    return f"{header}\nFACTS:\n{body}"


def build_batch_module(jurisdiction: str, mod_name: str, rows: list[dict]) -> tuple[str, list[dict]]:
    spec = REGIME_SPECS[jurisdiction]
    lines = [f"module {mod_name} {{"]
    for imp in spec["imports"]:
        lines.append(f"    import {imp}")
    lines.extend(
        [
            "",
            "    assert claim ctrl_r : forma::privacy::core::foundation::RoleDesignatesController(privacy_role: $role_controller) { by : $reg }",
            "    assert claim auth_b : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeBasisAssessment) { by : $reg }",
            "    assert claim auth_c : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeWorldClosure) { by : $reg }",
            "    assert claim auth_m : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeMinorBestInterest) { by : $reg }",
            "    assert claim auth_r : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board, scope: $ScopeRepresentationVerification) { by : $reg }",
            "    assert claim stand_1 : forma::privacy::core::foundation::AuthorityStandingForParty(authority: $board, governed_party: $ctrl) { by : $reg }",
            "    assert claim riv_b : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_rival, scope: $ScopeBasisAssessment) { by : $reg }",
            "    assert claim riv_c : forma::privacy::core::foundation::CompetentPrivacyAuthority(authority: $board_rival, scope: $ScopeWorldClosure) { by : $reg }",
            "    assert claim riv_st : forma::privacy::core::foundation::AuthorityStandingForParty(authority: $board_rival, governed_party: $ctrl_rival) { by : $reg }",
            "    assert claim clk_0 : std::world::time::Before(earlier: $t0, later: $t_rev) { by : $clock }",
            "    assert claim clk_1 : std::world::time::Before(earlier: $t_rev, later: $t_eval) { by : $clock }",
            "    assert claim clk_2 : std::world::time::Before(earlier: $t0, later: $t_eval) { by : $clock }",
        ]
    )
    if jurisdiction == "us_ca_ccpa":
        lines.append(
            "    assert claim ccpa_thr : forma::privacy::us::ca::ccpa::governance::CcpaBusinessMeetsThreshold(business: $ctrl, threshold_kind: $CcpaThresholdRevenue26_625M) { by : $reg }"
        )
    elif jurisdiction == "ind_dpdp":
        lines.append(
            "    assert claim in_mgr_reg : forma::privacy::ind::dpdp::governance::InDpdpRegisteredConsentManager(manager: $mgr_reg) { by : $dpbi_reg }"
        )
        lines.append(
            "    assert claim in_blk_jur : forma::privacy::ind::dpdp::sdf_transfers::InDpdpRestrictedDestinationJurisdiction(jurisdiction: $jur_blacklisted) { by : $reg }"
        )
    lines.append("")

    compiled_ops = []
    for idx, row in enumerate(rows):
        op_id, tr_id = emit_record(lines, jurisdiction, idx, row)
        compiled_ops.append(
            {
                "record_id": row["record_id"],
                "op_id": op_id,
                "transfer_id": tr_id,
                "jurisdiction": jurisdiction,
                "scenario_family": row["scenario_family"],
                "scenario_outcome": row["scenario_outcome"],
                "effective_outcome": row["effective_outcome"],
                "transfer_outcome": row.get("transfer_outcome", "none"),
                "expected_authorize_status": row["expected_authorize_status"],
                "expected_tripartition": row["expected_tripartition"],
                "expected_transfer_status": row.get("expected_transfer_status", "NONE"),
                "authorize_app": spec["authorize_app"],
                "transfer_authorize_app": spec["transfer_authorize_app"],
            }
        )

    adm_rel = spec["diag_adm"]
    imp_rel = spec["diag_imp"]
    ind_rel = spec["diag_ind"]
    tr_rel = spec["transfer_admissible_rel"]
    lines.extend(
        [
            "",
            "    relation BatchTripartitionOverlap { role operation: forma::privacy::core::foundation::ProcessingOperation }",
            "    relation BatchTripartitionOrphan { role operation: forma::privacy::core::foundation::ProcessingOperation }",
            "",
            "    rule DetectOverlapAI using forma::privacy::core::foundation::PrivacyCoreBasis {",
            f"        when {adm_rel}(operation: ?op)",
            f"        when {imp_rel}(operation: ?op)",
            "        derive positive BatchTripartitionOverlap(operation: ?op)",
            "    }",
            "    rule DetectOverlapAE using forma::privacy::core::foundation::PrivacyCoreBasis {",
            f"        when {adm_rel}(operation: ?op)",
            f"        when {ind_rel}(operation: ?op)",
            "        derive positive BatchTripartitionOverlap(operation: ?op)",
            "    }",
            "    rule DetectOverlapBE using forma::privacy::core::foundation::PrivacyCoreBasis {",
            f"        when {imp_rel}(operation: ?op)",
            f"        when {ind_rel}(operation: ?op)",
            "        derive positive BatchTripartitionOverlap(operation: ?op)",
            "    }",
            "    rule DetectOrphan using forma::privacy::core::foundation::PrivacyCoreBasis {",
            "        when forma::privacy::diagnostics::admissibility::DeclaredProcessingOperation(operation: ?op)",
            f"        naf {adm_rel}(operation: ?op)",
            f"        naf {imp_rel}(operation: ?op)",
            f"        naf {ind_rel}(operation: ?op)",
            "        derive positive BatchTripartitionOrphan(operation: ?op)",
            "    }",
            "",
            "    infer BatchTripartition() using forma::privacy::core::foundation::PrivacyCoreBasis {",
            f"        goal {adm_rel}(operation: ?op)",
            f"        goal {imp_rel}(operation: ?op)",
            f"        goal {ind_rel}(operation: ?op)",
            "        goal BatchTripartitionOverlap(operation: ?op)",
            "        goal BatchTripartitionOrphan(operation: ?op)",
            f"        goal {tr_rel}(transfer: ?tr)",
            "    }",
            "}",
        ]
    )
    return "\n".join(lines) + "\n", compiled_ops


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="out/dataset_v2.jsonl")
    parser.add_argument("--out-dir", default="out/compiled_v2")
    parser.add_argument("--batch-size", type=int, default=50)
    args = parser.parse_args()

    rows = [
        json.loads(ln)
        for ln in Path(args.input).read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    by_reg: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_reg[r["jurisdiction"]].append(r)

    out_dir = Path(args.out_dir)
    if out_dir.exists():
        import shutil
        shutil.rmtree(out_dir / "bench", ignore_errors=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    batches_meta = []

    for reg in sorted(by_reg):
        reg_rows = by_reg[reg]
        for b_idx in range(0, len(reg_rows), args.batch_size):
            chunk = reg_rows[b_idx : b_idx + args.batch_size]
            chunk_num = b_idx // args.batch_size
            mod_name = f"bench::scale::{reg}_{chunk_num}"
            fsl_rel = f"bench/scale/{reg}_{chunk_num}.fsl"
            fsl_path = out_dir / fsl_rel
            fsl_path.parent.mkdir(parents=True, exist_ok=True)
            fsl_src, compiled_ops = build_batch_module(reg, mod_name, chunk)
            fsl_path.write_text(fsl_src, encoding="utf-8")

            batches_meta.append(
                {
                    "batch_id": f"{reg}_{chunk_num}",
                    "jurisdiction": reg,
                    "module": mod_name,
                    "fsl_rel": fsl_rel,
                    "authorize_app": REGIME_SPECS[reg]["authorize_app"],
                    "transfer_authorize_app": REGIME_SPECS[reg]["transfer_authorize_app"],
                    "expected_admissible": sum(1 for o in compiled_ops if o["expected_tripartition"] == "ADMISSIBLE"),
                    "expected_impeded": sum(1 for o in compiled_ops if o["expected_tripartition"] == "IMPEDED"),
                    "expected_indeterminate": sum(1 for o in compiled_ops if o["expected_tripartition"] == "INDETERMINATE"),
                    "expected_transfers_total": sum(1 for o in compiled_ops if o["transfer_id"] is not None),
                    "expected_transfers_admissible": sum(
                        1 for o in compiled_ops if o["expected_transfer_status"] == "GRANTED"
                    ),
                    "records": compiled_ops,
                }
            )

    manifest_path = out_dir / "batches_manifest.json"
    manifest_path.write_text(
        json.dumps({"total_records": len(rows), "batches": batches_meta}, indent=2),
        encoding="utf-8",
    )
    print(
        f"Compiled {len(rows)} records into {len(batches_meta)} batches across {len(by_reg)} jurisdictions -> {manifest_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
