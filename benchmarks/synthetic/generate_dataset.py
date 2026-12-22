#!/usr/bin/env python3
"""NVIDIA-NeMo DataDesigner v2 generator for multi-jurisdiction FormaPrivacy v1.0.0 scale testing.

Supports both random statistical sampling and balanced `--stratified` grids over:
  - 10 statutory/sectoral jurisdictions (`br_lgpd`, `br_eca_digital`, `eu_gdpr`, `cn_pipl`,
    `us_ca_ccpa`, `uk_gdpr`, `jp_appi`, `ind_dpdp`, `ca_pipeda`, `ca_qc_law25`);
  - 8 combinatorial & adversarial scenario families:
      * `baseline_ordinary`
      * `sensitive_data`
      * `minor_subject`
      * `cross_border_transfer`
      * `adv_fp_r01_rival_authority`
      * `adv_assessment_reuse`
      * `adv_revoked_consent`
      * `adv_lineage_purpose_creep`

Supports `--mode local` (100% offline DataDesigner generation) and `--mode nvidia` (hybrid
DataDesigner + NVIDIA NIM LLM narratives), plus `--validate-nvidia-config`.
"""

from __future__ import annotations

import argparse
import atexit
from collections import Counter
import json
import os
from pathlib import Path
import random
import shutil
import sys
import tempfile
import uuid

import certifi


def _configure_ca_bundle() -> str | None:
    """Combine certifi public roots with any host proxy CA so DataDesigner trusts both."""
    certifi_pem = Path(certifi.where()).read_text(encoding="utf-8")
    existing = os.environ.get("SSL_CERT_FILE", "").strip()
    if existing and Path(existing).is_file() and existing != certifi.where():
        combined = tempfile.NamedTemporaryFile(
            "w", suffix=".pem", prefix="dd_ca_", delete=False, encoding="utf-8"
        )
        combined.write(certifi_pem)
        combined.write("\n")
        combined.write(Path(existing).read_text(encoding="utf-8"))
        combined.close()
        os.environ["SSL_CERT_FILE"] = combined.name
        os.environ["REQUESTS_CA_BUNDLE"] = combined.name
        return combined.name
    os.environ["SSL_CERT_FILE"] = certifi.where()
    os.environ["REQUESTS_CA_BUNDLE"] = certifi.where()
    return None


_COMBINED_CA_PATH = _configure_ca_bundle()
if _COMBINED_CA_PATH:
    atexit.register(lambda p=_COMBINED_CA_PATH: os.path.exists(p) and os.unlink(p))

import data_designer.config as dd
from data_designer.interface import DataDesigner
from dotenv import load_dotenv
import numpy as np
import pandas as pd


REGIMES = [
    "br_lgpd",
    "br_eca_digital",
    "eu_gdpr",
    "cn_pipl",
    "us_ca_ccpa",
    "uk_gdpr",
    "jp_appi",
    "ind_dpdp",
    "ca_pipeda",
    "ca_qc_law25",
]

JURISDICTION_DESCRIPTIONS = {
    "br_lgpd": "Brazil LGPD (Law No. 13,709/2018 & Res. CD/ANPD 19/2024 & 32/2026)",
    "br_eca_digital": "Brazil ECA Digital (Law No. 15,211/2025 & Decree No. 12,880/2026, digital child & adolescent protection layered over LGPD)",
    "eu_gdpr": "EU GDPR (Regulation (EU) 2016/679 & Implementing Decision (EU) 2026/179)",
    "cn_pipl": "China PIPL (Personal Information Protection Law 2021 & CAC Cross-Border Rules 2022/2023/2024/2025)",
    "us_ca_ccpa": "US California CCPA/CPRA (Cal. Civ. Code § 1798.100 et seq., Notice-at-Collection, GPC/Opt-Out, SPI Limit, <16 Opt-In)",
    "uk_gdpr": "UK GDPR + Data Protection Act 2018 + Data (Use and Access) Act 2025 (DUAA SI 2026/82, RLI, IDTA/TRA)",
    "jp_appi": "Japan APPI (Act on the Protection of Personal Information, Art. 17/20 Special Care, Art. 28 Foreign Transfers)",
    "ind_dpdp": "India DPDP Act 2023 & Rules 2025 (Sec. 5 Notice, Sec. 6 Consent & Registered Managers, Sec. 9 <18 VPC, Sec. 16 Negative-List Transfers)",
    "ca_pipeda": "Canada Federal PIPEDA (Sec. 5(3) Appropriate Purpose, Express Consent for Sensitive Data, Principle 1 Transfers)",
    "ca_qc_law25": "Canada Quebec Law 25 (Act Respecting the Protection of Personal Information in the Private Sector, Sec. 14 Separate/Express/<14 Parental Consent, Sec. 9.1 Privacy by Default, Sec. 17 PIA + Agreement Transfers)",
}

SCENARIO_FAMILIES = [
    "baseline_ordinary",
    "sensitive_data",
    "minor_subject",
    "cross_border_transfer",
    "adv_fp_r01_rival_authority",
    "adv_assessment_reuse",
    "adv_revoked_consent",
    "adv_lineage_purpose_creep",
]

SCENARIO_FAMILY_WEIGHTS = [
    0.24,  # baseline_ordinary
    0.18,  # sensitive_data
    0.14,  # minor_subject
    0.14,  # cross_border_transfer
    0.08,  # adv_fp_r01_rival_authority
    0.07,  # adv_assessment_reuse
    0.08,  # adv_revoked_consent
    0.07,  # adv_lineage_purpose_creep
]

OUTCOMES = ["admissible", "impeded", "indeterminate"]
OUTCOME_WEIGHTS = [0.45, 0.32, 0.23]

ORG_SECTORS = [
    "fintech_payments",
    "healthtech_telemedicine",
    "edtech_youth_platform",
    "retail_ecommerce",
    "saas_analytics",
]

PURPOSES = [
    "core_service_delivery",
    "fraud_and_security",
    "personalization_and_ads",
    "clinical_support",
]

AUTHORIZE_MAP = {
    "br_lgpd": "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation",
    "br_eca_digital": "forma::privacy::br::eca_digital::governance::AuthorizeEcaDigitalOperation",
    "eu_gdpr": "forma::privacy::eu::gdpr::legal_bases::AuthorizeGdprOperation",
    "cn_pipl": "forma::privacy::cn::pipl::legal_bases::AuthorizePiplOperation",
    "us_ca_ccpa": "forma::privacy::us::ca::ccpa::governance::AuthorizeCcpaOperation",
    "uk_gdpr": "forma::privacy::uk::gdpr::legal_bases::AuthorizeUkGdprOperation",
    "jp_appi": "forma::privacy::jp::appi::governance::AuthorizeJpAppiOperation",
    "ind_dpdp": "forma::privacy::ind::dpdp::governance::AuthorizeInDpdpOperation",
    "ca_pipeda": "forma::privacy::ca::pipeda::governance::AuthorizePipedaOperation",
    "ca_qc_law25": "forma::privacy::ca::qc::law25::governance::AuthorizeQcLaw25Operation",
}

TRANSFER_AUTHORIZE_MAP = {
    "br_lgpd": "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdTransferOperation",
    "br_eca_digital": "forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdTransferOperation",
    "eu_gdpr": "forma::privacy::eu::gdpr::rights_transfers_dpia::AuthorizeGdprTransferOperation",
    "cn_pipl": "forma::privacy::cn::pipl::rights_transfers_pipia::AuthorizePiplTransferOperation",
    "us_ca_ccpa": "forma::privacy::rules::lifecycle_governance::AuthorizeCoreTransferOperation",
    "uk_gdpr": "forma::privacy::uk::gdpr::rights_transfers_dpia::AuthorizeUkGdprTransferOperation",
    "jp_appi": "forma::privacy::jp::appi::transfers_breach::AuthorizeJpAppiTransferOperation",
    "ind_dpdp": "forma::privacy::ind::dpdp::sdf_transfers::AuthorizeInDpdpTransferOperation",
    "ca_pipeda": "forma::privacy::ca::pipeda::governance::AuthorizePipedaTransferOperation",
    "ca_qc_law25": "forma::privacy::ca::qc::law25::transfers_pia::AuthorizeQcLaw25TransferOperation",
}

DEFAULT_NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_NVIDIA_MODEL = "nvidia/nemotron-3.5-bolt-e4b"

CANONICAL_STRATIFIED_CELLS: list[tuple[str, str]] = [
    ("baseline_ordinary", "admissible"),
    ("baseline_ordinary", "impeded"),
    ("baseline_ordinary", "indeterminate"),
    ("sensitive_data", "admissible"),
    ("sensitive_data", "impeded"),
    ("sensitive_data", "indeterminate"),
    ("minor_subject", "admissible"),
    ("minor_subject", "impeded"),
    ("minor_subject", "indeterminate"),
    ("cross_border_transfer", "admissible"),
    ("cross_border_transfer", "impeded"),
    ("cross_border_transfer", "indeterminate"),
    ("adv_fp_r01_rival_authority", "indeterminate"),
    ("adv_assessment_reuse", "indeterminate"),
    ("adv_revoked_consent", "impeded"),
    ("adv_lineage_purpose_creep", "impeded"),
]


def _jinja_map_expr(col: str, mapping: dict[str, str]) -> str:
    parts = []
    for idx, (k, v) in enumerate(mapping.items()):
        kw = "if" if idx == 0 else "elif"
        parts.append(f"{{% {kw} {col} == '{k}' %}}{v}")
    parts.append("{% else %}UNKNOWN{% endif %}")
    return "".join(parts)


def build_stratified_seed_df(num_records: int, seed: int) -> pd.DataFrame:
    """Create a balanced stratified seed DataFrame across all 10 jurisdictions and canonical cells."""
    rng = random.Random(seed)
    rows: list[dict] = []
    per_reg, rem = divmod(num_records, len(REGIMES))
    weighted_extra_pool = [
        ("baseline_ordinary", "admissible"),
        ("sensitive_data", "admissible"),
        ("sensitive_data", "impeded"),
        ("minor_subject", "admissible"),
        ("minor_subject", "impeded"),
        ("cross_border_transfer", "admissible"),
        ("cross_border_transfer", "impeded"),
        ("cross_border_transfer", "indeterminate"),
        ("adv_fp_r01_rival_authority", "indeterminate"),
        ("adv_assessment_reuse", "indeterminate"),
        ("adv_revoked_consent", "impeded"),
        ("adv_lineage_purpose_creep", "impeded"),
    ]
    for r_idx, reg in enumerate(REGIMES):
        target_n = per_reg + (1 if r_idx < rem else 0)
        cells: list[tuple[str, str]] = []
        full_cycles = target_n // len(CANONICAL_STRATIFIED_CELLS)
        for _ in range(full_cycles):
            cells.extend(CANONICAL_STRATIFIED_CELLS)
        leftover = target_n - len(cells)
        if leftover > 0:
            # Cover canonical cells first, then enrich with balanced domain/adversarial pairs
            if full_cycles == 0:
                cells.extend(CANONICAL_STRATIFIED_CELLS[:leftover])
            else:
                pool = weighted_extra_pool.copy()
                rng.shuffle(pool)
                while len(cells) < target_n:
                    cells.extend(pool[: target_n - len(cells)])
        rng.shuffle(cells)
        for fam, outc in cells:
            rec_id = f"rec_{uuid.UUID(int=rng.getrandbits(128)).hex[:8]}"
            rows.append(
                {
                    "record_id": rec_id,
                    "jurisdiction": reg,
                    "scenario_family": fam,
                    "scenario_outcome": outc,
                    "org_sector": rng.choice(ORG_SECTORS),
                    "purpose_category": rng.choice(PURPOSES),
                    "minor_band_draw": rng.choice(["child_under_13", "teen_14_17"]),
                }
            )
    rng.shuffle(rows)
    return pd.DataFrame(rows)


def build_config_builder(
    *,
    include_nvidia_llm: bool,
    nvidia_model: str,
    skip_health_check: bool = True,
    max_parallel_requests: int = 8,
    stratified_seed_df: pd.DataFrame | None = None,
) -> tuple[dd.DataDesignerConfigBuilder, list[dd.ModelProvider]]:
    providers: list[dd.ModelProvider] = []
    model_configs: list[dd.ModelConfig] = []

    if include_nvidia_llm:
        endpoint = os.environ.get("NVIDIA_BASE_URL", DEFAULT_NVIDIA_BASE_URL).strip()
        providers.append(
            dd.ModelProvider(
                name="nvidia",
                endpoint=endpoint,
                provider_type="openai",
                api_key="NVIDIA_API_KEY",
            )
        )
        model_configs.append(
            dd.ModelConfig(
                alias="nvidia-llm",
                model=nvidia_model,
                provider="nvidia",
                skip_health_check=skip_health_check,
                inference_parameters=dd.ChatCompletionInferenceParams(
                    temperature=0.3,
                    top_p=0.95,
                    max_tokens=1024,
                    timeout=180,
                    max_parallel_requests=max_parallel_requests,
                ),
            )
        )

    builder = dd.DataDesignerConfigBuilder(model_configs=model_configs or None)

    if stratified_seed_df is not None:
        builder.with_seed_dataset(
            dd.DataFrameSeedSource(df=stratified_seed_df),
            sampling_strategy=dd.SamplingStrategy.ORDERED,
        )
    else:
        builder.add_column(
            dd.SamplerColumnConfig(
                name="record_id",
                sampler_type=dd.SamplerType.UUID,
                params=dd.UUIDSamplerParams(prefix="rec_", short_form=True, uppercase=False),
            )
        )
        builder.add_column(
            dd.SamplerColumnConfig(
                name="jurisdiction",
                sampler_type=dd.SamplerType.CATEGORY,
                params=dd.CategorySamplerParams(values=REGIMES),
            )
        )
        builder.add_column(
            dd.SamplerColumnConfig(
                name="scenario_family",
                sampler_type=dd.SamplerType.CATEGORY,
                params=dd.CategorySamplerParams(
                    values=SCENARIO_FAMILIES, weights=SCENARIO_FAMILY_WEIGHTS
                ),
            )
        )
        builder.add_column(
            dd.SamplerColumnConfig(
                name="scenario_outcome",
                sampler_type=dd.SamplerType.CATEGORY,
                params=dd.CategorySamplerParams(values=OUTCOMES, weights=OUTCOME_WEIGHTS),
            )
        )
        builder.add_column(
            dd.SamplerColumnConfig(
                name="org_sector",
                sampler_type=dd.SamplerType.CATEGORY,
                params=dd.CategorySamplerParams(values=ORG_SECTORS),
            )
        )
        builder.add_column(
            dd.SamplerColumnConfig(
                name="purpose_category",
                sampler_type=dd.SamplerType.CATEGORY,
                params=dd.CategorySamplerParams(values=PURPOSES),
            )
        )
        builder.add_column(
            dd.SamplerColumnConfig(
                name="minor_band_draw",
                sampler_type=dd.SamplerType.CATEGORY,
                params=dd.CategorySamplerParams(
                    values=["child_under_13", "teen_14_17"],
                    weights=[0.45, 0.55],
                ),
            )
        )

    # Family-consistent attributes so every dimension genuinely matches compiled FormaSL semantics.
    builder.add_column(
        dd.ExpressionColumnConfig(
            name="subject_age_band",
            expr=(
                "{% if scenario_family == 'minor_subject' %}{{ minor_band_draw }}"
                "{% elif jurisdiction == 'br_eca_digital' %}teen_14_17"
                "{% elif scenario_family == 'adv_revoked_consent' and jurisdiction == 'us_ca_ccpa' %}teen_14_17"
                "{% else %}adult_18_plus{% endif %}"
            ),
            dtype="str",
        )
    )
    builder.add_column(
        dd.ExpressionColumnConfig(
            name="has_sensitive_data",
            expr=(
                "{% if scenario_family == 'sensitive_data' %}1"
                "{% elif scenario_family == 'adv_revoked_consent' and jurisdiction in ['jp_appi', 'ca_pipeda'] %}1"
                "{% else %}0{% endif %}"
            ),
            dtype="int",
        )
    )
    builder.add_column(
        dd.ExpressionColumnConfig(
            name="is_cross_border",
            expr="{% if scenario_family == 'cross_border_transfer' %}1{% else %}0{% endif %}",
            dtype="int",
        )
    )

    # Effective operation outcome and cross-border transfer outcome
    builder.add_column(
        dd.ExpressionColumnConfig(
            name="effective_outcome",
            expr=(
                "{% if scenario_family == 'adv_fp_r01_rival_authority' %}indeterminate"
                "{% elif scenario_family == 'adv_assessment_reuse' %}indeterminate"
                "{% elif scenario_family == 'adv_revoked_consent' %}impeded"
                "{% elif scenario_family == 'adv_lineage_purpose_creep' %}impeded"
                "{% elif scenario_family == 'cross_border_transfer' %}admissible"
                "{% else %}{{ scenario_outcome }}{% endif %}"
            ),
            dtype="str",
        )
    )
    builder.add_column(
        dd.ExpressionColumnConfig(
            name="transfer_outcome",
            expr="{% if scenario_family == 'cross_border_transfer' %}{{ scenario_outcome }}{% else %}none{% endif %}",
            dtype="str",
        )
    )

    builder.add_column(
        dd.ExpressionColumnConfig(
            name="expected_authorize_status",
            expr="{% if effective_outcome == 'admissible' %}GRANTED{% else %}DENIED{% endif %}",
            dtype="str",
        )
    )
    builder.add_column(
        dd.ExpressionColumnConfig(
            name="expected_tripartition",
            expr=(
                "{% if effective_outcome == 'admissible' %}ADMISSIBLE"
                "{% elif effective_outcome == 'impeded' %}IMPEDED"
                "{% else %}INDETERMINATE{% endif %}"
            ),
            dtype="str",
        )
    )
    builder.add_column(
        dd.ExpressionColumnConfig(
            name="expected_transfer_status",
            expr=(
                "{% if transfer_outcome == 'none' %}NONE"
                "{% elif transfer_outcome == 'admissible' %}GRANTED"
                "{% else %}DENIED{% endif %}"
            ),
            dtype="str",
        )
    )
    builder.add_column(
        dd.ExpressionColumnConfig(
            name="jurisdiction_law",
            expr=_jinja_map_expr("jurisdiction", JURISDICTION_DESCRIPTIONS),
            dtype="str",
        )
    )
    builder.add_column(
        dd.ExpressionColumnConfig(
            name="target_authorize_app",
            expr=_jinja_map_expr("jurisdiction", AUTHORIZE_MAP),
            dtype="str",
        )
    )
    builder.add_column(
        dd.ExpressionColumnConfig(
            name="target_transfer_authorize_app",
            expr=_jinja_map_expr("jurisdiction", TRANSFER_AUTHORIZE_MAP),
            dtype="str",
        )
    )

    if include_nvidia_llm:
        builder.add_column(
            dd.LLMTextColumnConfig(
                name="processing_activity_narrative",
                model_alias="nvidia-llm",
                system_prompt=(
                    "You are a privacy governance engineer generating concise Record of Processing "
                    "Activities (RoPA) entries matching formal statutory parameters."
                ),
                prompt=(
                    "Write a 2-sentence realistic data-processing activity description for "
                    "statutory regime '{{ jurisdiction_law }}', family={{ scenario_family }}, "
                    "sector={{ org_sector }}, purpose={{ purpose_category }}, "
                    "age_band={{ subject_age_band }}, sensitive={{ has_sensitive_data }}, "
                    "cross_border={{ is_cross_border }}."
                ),
            )
        )
        builder.add_column(
            dd.LLMTextColumnConfig(
                name="compliance_rationale",
                model_alias="nvidia-llm",
                system_prompt="You are a regulatory privacy auditor.",
                prompt=(
                    "Given statutory regime '{{ jurisdiction_law }}', family={{ scenario_family }}, "
                    "expected op verdict={{ expected_authorize_status }} (tripartition={{ expected_tripartition }}), "
                    "expected transfer verdict={{ expected_transfer_status }}, "
                    "state in 1 concise sentence the primary statutory factor for '{{ processing_activity_narrative }}'."
                ),
            )
        )

    return builder, providers


def resolve_env() -> Path:
    env_path = Path(__file__).resolve().parent / ".env"
    if env_path.exists():
        load_dotenv(env_path, override=False)
    return env_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("local", "nvidia"), default="local")
    parser.add_argument("--num-records", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20261208)
    parser.add_argument(
        "--stratified",
        action="store_true",
        help="Generate a balanced stratified dataset across all 10 jurisdictions and canonical scenario families.",
    )
    parser.add_argument("--out", default="out/dataset_v2.jsonl")
    parser.add_argument(
        "--nvidia-model",
        default=None,
        help=f"Override NVIDIA NIM model id (default: $NVIDIA_MODEL or {DEFAULT_NVIDIA_MODEL})",
    )
    parser.add_argument(
        "--max-parallel-requests",
        type=int,
        default=8,
        help="Max concurrent LLM requests to NVIDIA NIM (default: 8)",
    )
    parser.add_argument(
        "--validate-nvidia-config",
        action="store_true",
        help="Build & validate the NVIDIA NIM DataDesigner schema offline without API calls.",
    )
    args = parser.parse_args()

    env_path = resolve_env()
    nvidia_model = args.nvidia_model or os.environ.get("NVIDIA_MODEL", DEFAULT_NVIDIA_MODEL).strip()

    if args.validate_nvidia_config:
        if not os.environ.get("NVIDIA_API_KEY"):
            os.environ["NVIDIA_API_KEY"] = "nvapi-offline-schema-validation-placeholder"
        builder, providers = build_config_builder(
            include_nvidia_llm=True,
            nvidia_model=nvidia_model,
            skip_health_check=True,
        )
        cfg = builder.build()
        col_names = [c.name for c in cfg.columns]
        with tempfile.TemporaryDirectory(prefix="dd_validate_") as tmpdir:
            dd_client = DataDesigner(artifact_path=tmpdir, model_providers=providers)
            dd_client.validate(builder)
        print(
            f"VALIDATED DataDesigner v2 NVIDIA schema: model={nvidia_model}, "
            f"endpoint={providers[0].endpoint}, columns={len(col_names)} {col_names}"
        )
        return 0

    use_nvidia = args.mode == "nvidia"
    if use_nvidia:
        api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
        if not api_key or "REPLACE_WITH_YOUR_KEY" in api_key:
            print(
                f"ERROR: NVIDIA_API_KEY missing or placeholder.\n"
                f"  1. Copy {Path(__file__).resolve().parent / '.env.example'} to {env_path}\n"
                f"  2. Set NVIDIA_API_KEY=nvapi-... (from https://build.nvidia.com/)\n"
                f"  3. Re-run with --mode nvidia (model: {nvidia_model})",
                file=sys.stderr,
            )
            return 2

    random.seed(args.seed)
    np.random.seed(args.seed)

    seed_df = (
        build_stratified_seed_df(args.num_records, args.seed) if args.stratified else None
    )

    builder, providers = build_config_builder(
        include_nvidia_llm=use_nvidia,
        nvidia_model=nvidia_model,
        skip_health_check=True,
        max_parallel_requests=args.max_parallel_requests,
        stratified_seed_df=seed_df,
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    artifact_dir = Path(tempfile.mkdtemp(prefix="dd_run_"))
    try:
        dd_client = DataDesigner(artifact_path=artifact_dir, model_providers=providers or None)
        results = dd_client.create(
            builder,
            num_records=len(seed_df) if seed_df is not None else args.num_records,
            dataset_name="forma_privacy_scale_v2",
        )
        df = results.load_dataset()
    finally:
        shutil.rmtree(artifact_dir, ignore_errors=True)

    # Drop temporary internal draw column before serializing
    if "minor_band_draw" in df.columns:
        df = df.drop(columns=["minor_band_draw"])

    records = df.to_dict(orient="records")
    with out_path.open("w", encoding="utf-8") as fh:
        for row in records:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    reg_counts = Counter(r["jurisdiction"] for r in records)
    fam_counts = Counter(r["scenario_family"] for r in records)
    out_counts = Counter(r["effective_outcome"] for r in records)
    tr_counts = Counter(r["expected_transfer_status"] for r in records)
    print(
        f"Generated {len(records)} records via DataDesigner v2 "
        f"(mode={args.mode}, stratified={args.stratified}) -> {out_path}"
    )
    print("Jurisdictions:", dict(sorted(reg_counts.items())))
    print("Families:", dict(sorted(fam_counts.items())))
    print("Effective outcomes:", dict(sorted(out_counts.items())))
    print("Transfer statuses:", dict(sorted(tr_counts.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
