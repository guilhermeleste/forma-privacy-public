Translation mirror of the normative ../ROADMAP.md (Portuguese is the original; numbers and code are authoritative in both).

# FormaPrivacy — Roadmap of Semantic Evolution (`v0.3.0` → `v1.0.0`)

This document records the consolidated execution of the `v0.3.0` → `v1.0.0` roadmap on the typed base of Normative Amendment 51 (`FormaSL master @ dc918e144`), fully maintaining the **Layer 1A in pure FormaSL** restriction (zero own Rust crates, zero own runtime, zero own persistence; Python restricted exclusively to benchmark *harnesses* and property-based tests in `benchmarks/` and `tests/property/`).

---

## Baseline Milestone: `v0.3.0` (`5af6763`)

- **Sealed digest:** `sha256:27f773bea9e65d852fd9ea2860c412bf4a8d2caa628693ff1285a3a3bea9293c`
- Complete integration of Normative Amendment 51: 13/13 typed policies (`where $...`), 16 `infer` ports (`Check...`), 16 self-sustained `authorize` ports (`Authorize...`) (`FSL-GOV-CANDIDATE-V2`), 23 relations `premise_origin : $consequence_only` and closure of the audit findings `FP-R01`–`FP-R05` and `CL-05 RESOLVED`.

---

## Executed Milestones (`v0.3.1` → `v0.7.0`)

### 1. `v0.3.1` (`a1b23d7`) — Join Cleanup, Per-Basis Dispute Scope and Layer 0 Witnesses (`CL-06` / `CL-07`)

- **Layer 0 witnesses in [CEILING-LEDGER.md](CEILING-LEDGER.md):**
  - **`CL-06` (quadratic gas growth in equijoins):** reproduced outside the domain rules with a minimal counterexample of 1 equijoin rule (`15 N^2 + 47 N` exact between `N = 10` and `N = 100`), characterizing the quadratic cost of the Layer 0 bottom-up evaluator without `.fsl` workarounds.
  - **`CL-07` (`transform ... using <Relação>`):** proven by a minimal witness that `transform` reads only the base substrate (`assert claim`) and does not accept `--arg`. The whole impact, obligations and resilience layer was structured over pure `rule` / `infer` / `authorize`.
- **Join cleanup in `rules/basis_evaluation.fsl` and `rules/lifecycle_governance.fsl`:** explicit scoping via `ConsentScopedToOperation`, `OperationProcessesDatum` and `ErasureRequestedForDatum` in the temporal projections of consent and revocation.
- **Semantic refinement per basis:** replacement of `OperationHasAnyBasisDispute` by the granularity `BasisEpistemicDisputeForOperation(operation, basis)` (preventing a dispute on a secondary basis from taking down a clean parallel basis), intentionally preserving `LgpdOperationHasSensitiveViolation(operation)` at the operation level to keep the Art. 11 anti-*smuggling* veto. Explicit separation between `BasisSubstantivelyRefutedForOperation` and `BasisEpistemicConflictForOperation`.

### 2. `v0.4.0` (`89ba127`) — Situated Portfolio Diagnostics, Boolean Tripartition and Fact Contract

- **Modules added:** `forma::privacy::diagnostics::admissibility` (agnostic) and `forma::privacy::br::lgpd::diagnostics` (`[targets.diagnostics]`).
- **Mutually exclusive and exhaustive tripartition** over every declared operation `DeclaredProcessingOperation(?op)` using positive boolean negation over `HasUnconditionalViolation` ($V$) and `HasEpistemicPendency` ($E$):
  1. **Admissible ($A$):** `CoreOperationDiagnosedAdmissible` / `LgpdOperationDiagnosedAdmissible`;
  2. **Substantively Impeded ($\neg A \land (V \lor \neg E)$):** `CoreOperationSubstantivelyImpeded` / `LgpdOperationSubstantivelyImpeded` (includes positive material violation *or* a closed world without pendencies and without a surviving basis);
  3. **Epistemically Indeterminate ($\neg A \land \neg V \land E$):** `CoreOperationEpistemicallyIndeterminate` / `LgpdOperationEpistemicallyIndeterminate`.
- **Situated `BasisCandidateDeficiency`** without masking and without placing `OUT_OF_GAS` into normative relations.
- Input-shape documentation in [FACT-SHAPES.md](FACT-SHAPES.md).

### 3. `v0.5.0` (`0f8e5c0`) — Cascading Impact, Net Obligations, Non-Automatic RIPD and Art. 18, § 6º

- **Modules added:** `forma::privacy::impact::erasure`, `forma::privacy::obligations::lifecycle` and `forma::privacy::br::lgpd::obligations` (`[targets.obligations]`), implemented purely in `rule` / `infer` / `authorize` (`CL-07`).
- **Impact vs. net-duty separation:** `ErasureImpactCandidate` and `DownstreamRecipientNotificationCandidate` distinguish informational reach in unmasked lineage from `ErasureObligationEstablished`, `RetentionObligationEstablished` and `DownstreamNotificationObligationEstablished` (after own retentions and `ThirdPartyRightBlockingErasureAdmitted`).
- **LGPD Art. 18, § 6º:** `LgpdArt18Par6CommunicationRequired` with situated excuses under `FP-R01` (`$LgpdArt18Par6ProvenImpossibility` and `$LgpdArt18Par6DisproportionateEffort`).
- **LGPD Arts. 10, § 3º and 38 (non-automatic RIPD):** strict separation between `LgpdRipdRiskTriggerDetected`, `LgpdRipdRecommended` and `LgpdRipdRequestedByAuthority`, never deriving automatic legal mandatoriness merely from a risk trigger.

### 4. `v0.6.0` (`5ea3223`) — Emergent Sensitivity, Technical Incompatibility of Erasure, Processor Chain and Resilience

- **Universal extensions in `core/`:** `$ScopeSensitivityClassification` / `ScopeIsSensitivityClassification` (`foundation.fsl`), `EmergentSensitivityAssessed` (`data.fsl`), `ArtifactSelectiveErasureIncompatible` (`lifecycle.fsl`), and `ProcessorInstructionScope` / `SubprocessorEngagedBy` / `SubprocessorAuthorizedByController` (`roles.fsl`).
- **General rules & BR:**
  - `rules::lineage_continuity` admits `AdmittedEmergentSensitivity` feeding `EffectiveDatumSensitivity` (any processing/crossing, not only AI), and `br::lgpd::obligations` projects `LgpdArt11Par1EmergentSensitiveOperation` under LGPD Art. 11, § 1º;
  - `rules::lifecycle_governance` models `SelectiveErasureTechnicallyIncompatible` without suspending `ErasureRequest` nor legitimizing an unlawful operation;
  - `rules::processor_governance` verifies instruction compliance and authorized subprocessoring (`ProcessorGovernancePolicy`), while `br::lgpd::obligations` exposes `LgpdProcessorDeFactoControllerExposure` (Art. 42, § 1º, I);
  - `resilience::dependencies` and `br::lgpd::resilience` (`[targets.resilience]`) diagnose normative single points of failure (`HasSingleEstablishedBasis` via native R2 inequality `where ?b1 != ?b2`, `DependsSolelyOnConsent`, `DependsSolelyOnAdequacy*`) without opportunistic basis migration and without arbitrary numeric scores.

### 5. `v0.7.0` — Peer Profile `eu::gdpr`, Property-Based Tests, Benchmark and Integrated Seal

- **Peer jurisdictional profile `forma::privacy::eu::gdpr::*` (`[targets.eu]`):**
  - `eu::gdpr::sources`: 6-coordinate metadata of the GDPR (Regulation (EU) 2016/679) and of Implementing Decision (EU) 2026/179 (EU → Brazil adequacy);
  - `eu::gdpr::legal_bases`: Arts. 6º(1)(a)–(f), Art. 9º (Art. 6º basis + Art. 9º(2) exception over direct or emergent sensitivity) and Art. 8º (parental consent for children);
  - `eu::gdpr::rights_transfers_dpia`: Art. 17(3), Art. 19, Art. 28, Art. 35 (statutory mandatory DPIA contrasting with the LGPD's non-automatic RIPD) and Chapter V (Arts. 44–49, including bilateral EU → Brazil transfer via `EuDecision2026_179Instrument` + counterfactual suspension simulation).
  - **Falsifiable criterion of core independence:** `git diff 5ea3223..HEAD -- sources/forma/privacy/core/` equal to **`0` lines**, proving that the universal core built through `v0.6.0` accommodated the European profile without any structural change in `core/`.
- **Property-based verification (`tests/property/verify_invariants.py`):** 5 security invariants tested on randomized graphs (100 reproducible trials via `--seed`).
- **Extended benchmark (`v0.7.0`):** Part A (scale by operations), Part B (scale by lineage depth) and Part C (portfolio diagnostic tripartition in `[targets.diagnostics]`).

### 6. `v0.7.1` — Red-Team Hardening (`V7-01` to `V7-06`)

- **`V7-01` (positive `AuthorityCompetentForTarget` + `TargetEffectiveParty` propagation):** propagates the controller from operations and lineages to `PersonalDatum` and `ErasureRequest` and requires positive competence (`AuthorityCompetentForTarget`) in closures, anonymization, reidentification, emergent sensitivity, selective incompatibility and erasure/obligations — blocking cross-organization attacks and failing closed for unsupervised orphaned data/requests.
- **`V7-02` (universal closure in transfers):** requires `$UniverseTransferConditions` also in CPCs/SCCs, BCRs/NCGs, specific clauses and specific consent (LGPD/ANPD and GDPR).
- **`V7-03` (GDPR Art. 9(2)(a) multi-subject):** requires universal coverage of all subjects with special data in the operation (`naf GdprOperationHasUncoveredSpecialSubjectForExplicitConsent`).
- **`V7-04` (integrated processor chain):** removes `OperationCoreClosuresValid` from `DetectProcessorInstructionDeviation` (exposing deviations and Art. 42, § 1º, I even under an open world) and connects `OperationHasProcessorGovernanceViolation` to the main ports and diagnostics.
- **`V7-05` (multi-minor and Decision (EU) 2026/179):** scopes best-interest outcomes per `(operation, subject)` avoiding multi-minor collision in `br::lgpd::diagnostics`; updates Decision (EU) 2026/179 with OJ publication `2026-01-28`, LGPD Art. 4º, III exclusions and all 10 subparagraphs (a)–(j) of GDPR Art. 9(2).
- **`V7-06` (`CL-08`):** confirms `ROADMAP.md` in valid UTF-8 and records in [CEILING-LEDGER.md](CEILING-LEDGER.md) (`CL-08`) the fixed loading/verification cost of the 30 modules per CLI invocation.

### 7. `v0.8.0` — Peer Profiles China PIPL (`cn::pipl`) and USA California CCPA/CPRA (`us::ca::ccpa`)

- **Empirical criterion of core universality:** `git diff 407a4fa -- sources/forma/privacy/core/ sources/forma/privacy/rules/` = **`0` lines**, proving that both new profiles (including an *opt-out* regime without an EU-style legal basis) rest entirely on `core/`, `rules/`, `impact/` and `obligations/`.
- **Profile `forma::privacy::cn::pipl::*` (`[targets.cn]`):**
  - `cn::pipl::sources`: 6-coordinate metadata of the PIPL (2021) + CAC/SAMR instruments (`2022`, `2023`, `2024`, `2025` Compliance Audit and `2025/2026` Cross-Border Certification).
  - `cn::pipl::legal_bases`: Art. 13(1)–(7) without Legitimate Interest, mandatory Art. 28 safeguards, universal per-purpose separate consent (`PiplTriggerIsArt*`) in SPI/sharing/public disclosure when consent-based (Arts. 23, 25, 29), minors `< 14` (Art. 31) and Art. 21 processor.
  - `cn::pipl::rights_transfers_pipia`: Art. 47 (storage/security restriction), mandatory Art. 55 PIPIA feeding `ImpactAssessmentLegallyRequired`, CAC 2025 biennial audit (`>10M` or request) and Chapter III transfers under `$UniverseTransferConditions` with escalation for CIIO/important data/threshold and Art. 39.
- **Profile `forma::privacy::us::ca::ccpa::*` (`[targets.us_ca]`):**
  - `us::ca::ccpa::sources`: metadata of the CCPA (2018), CPRA (2020), CPPA CPI adjustment 2025 (`$26.625M`) and CPPA OAL Regulations `2025-09-23` (in force `2026-01-01`).
  - `us::ca::ccpa::governance`: *Covered Business* (§ 1798.140(d)), *Notice at Collection*, *Sale/Sharing* opt-out & GPC (11 CCR § 7025) orthogonal to the *Right to Limit SPI* (§ 1798.121 & § 7027(m)), minors opt-in `< 13` vs. `13–15` (§ 1798.120(c)), significant ADMT and *notice-and-choice* admissibility without requiring an EU-style legal basis.
  - `us::ca::ccpa::rights_assessments`: *Service Provider/Contractor* (§ 1798.100(d)), erasure § 1798.105(c)–(d) and mandatory *Risk Assessments* feeding `ImpactAssessmentLegallyRequired`.
- **Verification:** `30` cases in `adv_cn_pipl`, `32` cases in `adv_us_ca_ccpa`, extension of `tests/property/verify_invariants.py` (`100/100`), seal `sha256:c7d91907784d5f702f4f5c7e15fd92ee005ad1a40feba34b63bc2f5b37e38339` and benchmark `results_v0.8.0.json` with zero gas overhead in the LGPD tests.

### 8. `v0.8.1` — Red-Team Hardening on PIPL and CCPA (`V8-01` to `V8-05`)

- **Preserved empirical criterion:** `git diff 407a4fa -- sources/forma/privacy/core/ sources/forma/privacy/rules/` remains equal to **`0` lines** (total of `36` modules, **`581`** unique relations and **`0` duplicates**).
- **`V8-01` (temporal closure in the CCPA):** `DeriveCcpaOperationAdmissible` now positively requires `OperationEvaluationTime` and `ValidWorldClosure` in `$UniverseOperationEvalTimes`, eliminating the bypass in which the omission of an instant or of closure suppressed `OptOutActiveAtEval` and `SpiLimitActiveAtEval`.
- **`V8-02` (strict timestamp binding, multi-purpose, revocation, basis guards and `< 13` veto in the CCPA):** `CcpaOptInValidAtEval`, minors opt-in (`< 13` parental, `13–15` self/parental) and `CcpaSpiConsentValidAtEval` bind the instant to `ConsentEffectiveGrant` (preventing retroactive timestamp laundering), require universal coverage of every declared or non-permitted purpose (`CcpaOptInMissingPurpose`, `CcpaMinorUnder13OptInMissingPurpose`, `CcpaMinor13To15OptInMissingPurpose`, `CcpaSpiConsentMissingUnpermittedPurpose`), block self-override by minors `< 13` in opt-out/GPC and apply the 4 negative guards (`BasisInvalidated`, `BasisInapplicableForOperation`, `BasisEpistemicDisputeForOperation`, `BasisProhibitedForOperation`).
- **`V8-03` (PIPL Art. 31 multi-purpose and Art. 26 public-venue image):** `SatisfyPiplMinorParentalConsent` now requires universal parental coverage of all purposes (`PiplMinorParentalConsentCoversPurpose` + `naf PiplMinorMissingParentalConsentForPurpose`), and `PiplPublicVenueImageNonSafetyUse` / `PiplTriggerIsArt26PublicImage` now require separate Art. 26 consent under Art. 13(1).
- **`V8-04` (`FP-R01` temporal expiration against the operation/transfer instant):** adds `AssessmentValidityInterval` and `AuthorityCompetenceInterval` checks against `OperationEvaluationTime` / `TransferOccurredAt` over `CcpaNoticeAtCollectionClaimed`, `CcpaAdmtOptOutExceptionClaimed`, `PiplSensitiveSafeguardsClaimed`, `PiplMinorRulesClaimed` and `PiplCrossBorderExemptionClaimed`.
- **`V8-05` (Art. 55(3) triggers, minor `< 14` data in transfer and mechanism revocation in PIPL):** `ProcessorInstructedBy`, `PiplThirdPartyHandlerSharing` and `PiplPublicDisclosureOperation` auto-derive `PiplPipiaLegallyRequired`; `DeriveTransferSensitiveFromMinorDatum` blocks the non-sensitive `< 100k` exemption when `TransferOfDatum` carries data of a minor `< 14`; `PiplTransferMechanismRevokedOrExpired` revokes Chapter III mechanisms; and CAC 2024 Art. 9 now records `$review_cn_cac_cbdf_sec_assess_3_years` (`$dur_3_years`).
- **Verification:** `36` new cases in the dedicated suite `adv_v081_hardening` (`486/486` native cases in `root`, `tests/witness`, `examples` and `tests/adversarial`), `5/5` invariants / `100/100` randomized trials in `tests/property/verify_invariants.py` and seal `sha256:816bca6cca2c15747171a6e9436721657b0568cb87455f752ceaad478ad9c4d2`.

---

## Phases 1–4 (`v0.9.0` → `v1.0.0`)

### 9. `v0.9.0` (`67e6934`) — Situated Diagnostics & Structural Resilience Parity

- **Delivered scope:** complete parity of `[targets.diagnostics]` and `[targets.resilience]` for `eu::gdpr`, `cn::pipl` and `us::ca::ccpa` (`6` new modules), guaranteeing a mutually exclusive and exhaustive boolean tripartition (`Admissible / SubstantivelyImpeded / EpistemicallyIndeterminate`, `0` overlaps / `0` orphans) and single-point dependencies (`DependsSolelyOnConsent`, `DependsSolelyOnAdequacy*`, `DependsSolelyOnOptIn` / `Exemption`).
- **Verification:** `541/541` native cases (`+55` in `adv_v090_diagnostics_resilience_parity`), `5/5` invariants (`100/100`), `671` unique relations, seal `sha256:15220cd9292cb8bd8bc34143752f337af21ae82676e465bd0cf6e27f79718465`.

### 10. `v0.9.1` (`80ba0fa`) — Multi-Jurisdiction Executable Examples (`p08`–`p10` & Global Fixture)

- **Delivered scope:** peer executable examples `p08_eu_gdpr_governance`, `p09_cn_pipl_governance`, `p10_us_ca_ccpa_optout` and `fixture_global_multijurisdiction` (a global SaaS telemetry & AI platform evaluated simultaneously against `br::lgpd`, `eu::gdpr`, `cn::pipl` and `us::ca::ccpa`).
- **Verification:** `624/624` native cases (`198` in `examples/` alone), `5/5` invariants, seal `sha256:87572ac6925c227841307f07b110df369f2a03cecb0b74adb73706db69663b84`.

### 11. `v0.9.2` (`9588fe9`) — United Kingdom (`uk::gdpr` / DUAA 2025) and Japan (`jp::appi`)

- **Profile `forma::privacy::uk::gdpr::*` (`[targets.uk]`):** `sources`, `legal_bases`, `rights_transfers_dpia`, `diagnostics`, `resilience` covering Art. 6(1)(ea) RLI (Schedule 1 without LIA) vs. Art. 6(1)(f) LIA, DUAA Arts. 22A–22D ADM (Art. 22B(4) veto on ADM under RLI and Art. 22C safeguards), Art. 8 `< 13` and DUAA Sch. 7 IDTA+TRA transfers under `$UniverseTransferConditions`.
- **Profile `forma::privacy::jp::appi::*` (`[targets.jp]`):** `sources`, `legal_bases`/`governance`, `transfers_breach`, `diagnostics`, `resilience` covering the Art. 21 purpose-notice model (no EU-style legal basis), Art. 20(2) special data with universal subject coverage, Art. 27(2) ban on opt-out for special data, Art. 41 pseudonymization, Art. 28 cross-border flows and Art. 26 incident notification.
- **Verification:** `52` modules, `887` unique relations, `688/688` cases (`+33` in `adv_uk_gdpr_duaa`, `+31` in `adv_jp_appi`), `0` changes in `core/` and `rules/`, seal `sha256:726d4e51080485780fc3330efbe78aaafe7f2638d672e2ea46ba42e57ae4024a`.

### 12. `v0.9.3` (`011f136`) — India (`ind::dpdp`), Canada (`ca::pipeda`) and Quebec (`ca::qc::law25`)

- **Documented lexical convention (`CL-09`):** adopted ISO-3166-1 alpha-3 code **`ind`** (`forma::privacy::ind::dpdp::*`) because the FormaSL lexer reserves `in` as a keyword.
- **Profile `forma::privacy::ind::dpdp::*` (`[targets.ind_dpdp]`):** DPDP Act 2023 + DPDP Rules 2025 (`5` modules) covering Sec. 5 notice + Sec. 6 consent via registered Consent Managers, strict rejection of Legitimate Interest, Sec. 7(i) employment safeguard and veto on voluntary objection in Sec. 7(a), Sec. 9 (`< 18` VPC + ban on behavioral tracking/ads), Sec. 10 SDF (local DPO + independent auditor + mandatory DPIA), Sec. 16 transfer negative list and Sec. 8(6) universal incident notification.
- **Canadian profiles (`ca::pipeda` & `ca::qc::law25`):** PIPEDA (`4` modules: Sec. 5(3) appropriate purposes blocking even express consent, express for sensitive vs. implied, transfer under a comparable level and RROSH Sec. 10.1) and Quebec Law 25 (`5` modules: Sec. 14 separate express/manifest consent, `< 14` parental, Sec. 9.1 *privacy by default*, Sec. 8.1 tracking/profiling *opt-in*, Sec. 12.1 ADM, Sec. 3.3/17 PIA + written agreement for out-of-Quebec and Sec. 3.5 serious injury).
- **Verification:** `66` modules, `1.110` unique relations, `754/754` cases (`+29` in `adv_in_dpdp`, `+37` in `adv_ca_pipeda_qc_law25`), seal `sha256:4dd19bea279a289ded3dcca88ec2d729a7803b74f436ba8196fea5fc31994b3c`.

### 13. `v0.9.4` (`d0e4d18`) — Brazilian Sectoral Extension **ECA Digital** & 6-Regime Red-Team

- **Profile `forma::privacy::br::eca_digital::*` (`[targets.br_eca_digital]`):** `4` modules composing directly over `br::lgpd::legal_bases::LgpdOperationAdmissible` to formalize **Law No. 15.211/2025** and **Decree No. 12.880/2026** (veto on simple self-declaration, a 2-layer age-assurance rule with prohibition of excessive OS/app-store signaling and mandatory own verification for strictly prohibited 18+ content, high-privacy default settings, absolute prohibition of behavioral profiling, targeted advertising and dark patterns/loot boxes for `< 18`, and the algorithmic trigger feeding `ImpactAssessmentLegallyRequired`).
- **Suites added:** `adv_br_eca_digital` (`32` cases) and `adv_v094_phase3_redteam` (`29` cases covering cross-org spoofing `FP-R01`, anti-reuse of assessments `AmbiguousReused*` and simultaneous normative divergence in 6 regimes over one same teenage subject).
- **Verification:** `70` modules, `1.169` unique relations (`0` duplicates), `815/815` cases, `0` changes in `core/` and `rules/`, seal `sha256:73e0fd60db78ae23abfa91a07cc5a566dab09b47323e28421d5852c010bc400e`.

### 14. `v1.0.0` — Release Readiness, Formal License and Empirical Consolidation

- **Licensing:** formal `LICENSE` file added under **Apache-2.0**.
- **Consolidated scalability and inventory:** **`70` modules**, **`1.169` unique relations** (`0` duplicates), **`297` relations `premise_origin : $consequence_only`**, **`62` typed policies**, **`163` `Check...` ports** and **`69` self-sustained `Authorize...` ports** (`FSL-GOV-CANDIDATE-V2`), **`815/815` native cases**, **`5/5` invariants** (`100/100` trials) and benchmark updated in [results_v1.0.0.json](../../benchmarks/scalability/results_v1.0.0.json) keeping gas consumption bit-for-bit identical to `v0.7.1`/`v0.8.0`.
- **Full documentation reconciliation:** `README.md`, `ROADMAP.md`, `COVERAGE-MATRIX.md`, `SEMANTIC-CONTRACT.md`, `FACT-SHAPES.md` and `CEILING-LEDGER.md` (`CL-08` updated and `CL-09` recorded).
