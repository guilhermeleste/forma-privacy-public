Translation mirror of the normative ../FACT-SHAPES.md (Portuguese is the original; numbers and code are authoritative in both).

# FormaPrivacy — Minimum Viable Fact Shapes (`FACT-SHAPES`)

Practical guide for ingestion into `DynamicFactSet` (`*.fsl` / `[[case.fact]]`) using directly the parameterized ports exported by the `forma::privacy::*` library.

> **Golden rule (`premise_origin : $consequence_only` and positive competence `V7-01`):** do not inject `premise_origin : $consequence_only` relations (`LgpdOperationAdmissible`, `CoreOperationAdmissible`, `ErasureAdmissibleForDatum`, `TransferAdequacyValid`, `AuthorityCompetentForTarget`, etc.) — the runtime refuses them with `REJECTED`. Moreover, for **orphaned data (`PersonalDatum`) or erasure requests (`ErasureRequest`)** (not linked to any `OperationProcessesDatum`/`OperationProducesDatum` nor inherited via `DerivedFromDatum`), declare `TargetGovernedByParty(target: ..., governed_party: $ctrl_1)` when attested by an internal organizational authority (the `IndependentSupervisoryAuthority` supervisory authority waives `TargetGovernedByParty`). Provide the input facts below and invoke the `Check...` / `Authorize...` ports.

---

## Shared Organizational Prerequisites (`Bootstrap`)

Declared once per controller and evaluating board/authority:

```fsl
assert claim role_ctrl : forma::privacy::core::foundation::RoleDesignatesController(
    privacy_role: $role_controller
) { by : $registry }

assert claim auth_basis : forma::privacy::core::foundation::CompetentPrivacyAuthority(
    authority: $privacy_board,
    scope: $ScopeBasisAssessment
) { by : $registry }

assert claim auth_closure : forma::privacy::core::foundation::CompetentPrivacyAuthority(
    authority: $privacy_board,
    scope: $ScopeWorldClosure
) { by : $registry }

assert claim auth_standing : forma::privacy::core::foundation::AuthorityStandingForParty(
    authority: $privacy_board,
    governed_party: $ctrl_1
) { by : $registry }
```

For independent supervision (e.g., ANPD, an independent committee or a court), use `IndependentSupervisoryAuthority(authority: $supervisory_board)` in place of `AuthorityStandingForParty`.

---

## 1. Common Operation (LGPD Art. 7º, II — Legal Obligation or Contract Performance)

**Target port:** `forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation` (`--arg op=$op_1`)

Minimum facts per operation (`14` facts for operation + datum with 1 subject):

```toml
# Titularidade e finalidade vinculada do dado (com fechamento em $UniverseDatumSubjects)
[[case.fact]]
relation = "forma::privacy::core::data::RelatesToDataSubject"
roles = { datum = "$d_1", subject = "$subj_1" }

[[case.fact]]
relation = "forma::privacy::core::processing::DatumBoundToPurpose"
roles = { datum = "$d_1", purpose = "$p_service" }

[[case.fact]]
relation = "forma::privacy::core::foundation::WorldClosureAttestation"
roles = { target = "$d_1", universe = "$UniverseDatumSubjects", authority = "$privacy_board", closure_basis = "$cb" }

# Operação situada + finalidade declarada + 3 fechamentos canônicos
[[case.fact]]
relation = "forma::privacy::core::foundation::ScopedPrivacyRole"
roles = { holder = "$ctrl_1", privacy_role = "$role_controller", operation = "$op_1" }

[[case.fact]]
relation = "forma::privacy::core::processing::OperationProcessesDatum"
roles = { operation = "$op_1", datum = "$d_1" }

[[case.fact]]
relation = "forma::privacy::core::processing::OperationHasPurpose"
roles = { operation = "$op_1", purpose = "$p_service" }

[[case.fact]]
relation = "forma::privacy::core::foundation::WorldClosureAttestation"
roles = { target = "$op_1", universe = "$UniverseOperationData", authority = "$privacy_board", closure_basis = "$cb" }

[[case.fact]]
relation = "forma::privacy::core::foundation::WorldClosureAttestation"
roles = { target = "$op_1", universe = "$UniverseOperationSubjects", authority = "$privacy_board", closure_basis = "$cb" }

[[case.fact]]
relation = "forma::privacy::core::foundation::WorldClosureAttestation"
roles = { target = "$op_1", universe = "$UniverseOperationPurposes", authority = "$privacy_board", closure_basis = "$cb" }

# Base legal alegada + avaliação favorável única e competente
[[case.fact]]
relation = "forma::privacy::core::foundation::BasisClaimedForOperation"
roles = { operation = "$op_1", basis = "$b_1", permission = "$pm_1" }

[[case.fact]]
relation = "forma::privacy::core::basis::BasisHasKind"
roles = { basis = "$b_1", kind = "$LgpdArt7LegalObligation" }

[[case.fact]]
relation = "forma::privacy::core::basis::BasisSupportedByAssessment"
roles = { basis = "$b_1", operation = "$op_1", assessment = "$ass_1" }

[[case.fact]]
relation = "std::world::observation::AssessedBy"
roles = { assessment = "$ass_1", assessor = "$privacy_board" }

[[case.fact]]
relation = "std::world::observation::AssessmentValue"
roles = { assessment = "$ass_1", assessment_value = "$AssessmentFavorable" }
```

> **If the basis is consent (`$LgpdArt7Consent`):** replace `BasisSupportedByAssessment` with `ConsentGrantedBySubject` (or `ConsentGrantedByRepresentative` + `VerifiedLegalRepresentation`), `ConsentScopedToOperation`, `OperationEvaluationTime` (`$UniverseOperationEvalTimes` closed) and `std::world::time::Before` orders.

---

## 2. Operation with Sensitive Data (LGPD Art. 11)

**Delta over Template #1:**

1. Classify the datum in the closed LGPD scheme (`$LgpdSensitiveCategoryScheme`):
   ```toml
   [[case.fact]]
   relation = "forma::privacy::core::data::DatumSensitivityInScheme"
   roles = { datum = "$d_1", category = "$LgpdCategoryHealth", scheme = "$LgpdSensitiveCategoryScheme" }
   ```
2. Use exclusively Art. 11 `NormativeBasisKind`s (e.g., `$LgpdArt11SpecificConsent`, `$LgpdArt11HealthProtection`, `$LgpdArt11FraudPrevention`) — `$LgpdArt7LegitimateInterest`, `$LgpdArt7ContractExecution` and `$LgpdArt7CreditProtection` trigger an automatic veto (`LgpdOperationHasSensitiveViolation`).
3. **If the operation mixes sensitive and common data:** add a situated homogeneity assessment (`LgpdMixedDataHomogeneityAssessed` + `AssessedBy` + `AssessmentValue: $AssessmentFavorable`).

---

## 3. Derived Lineage, Anonymization and Reopening by Reidentification

**Delta over Templates #1/#2:**

- Wire the derivation with `DerivedFromDatum(derived_datum: "$d_derived", source_datum: "$d_root")` (supports multi-hop chains without redeclaring subjects at the leaf, provided the root has `$UniverseDatumSubjects` closed).
- To stop normative propagation in an anonymized derivation (requiring a competent authority in `$ScopeAnonymization`):
  ```toml
  [[case.fact]]
  relation = "forma::privacy::core::data::AnonymizationDeclassified"
  roles = { datum = "$d_derived", assessment = "$ass_anon", basis = "$b_anon" }
  # + AssessedBy($ass_anon, $board_anon) e AssessmentValue($ass_anon, $AssessmentFavorable)
  ```
- To precautionarily suspend or reopen identification (requiring an authority in `$ScopeReidentification`):
  - Suspicion: `ReidentificationSuspicionRaised(datum: "$d_derived", indicator: "$ind_1")` → suspends `DatumAnonymized` immediately;
  - Confirmation / Refutation / Inconclusiveness: `ReidentificationRiskReopened(datum: "$d_derived", assessment: "$ass_reid")` + `AssessedBy` + `AssessmentValue` (`$AssessmentFavorable` reopens; `$AssessmentUnfavorable` refutes while preserving anonymization; `$AssessmentInconclusive` preserves the precautionary suspension).

---

## 4. International Transfer (LGPD Art. 33 + ANPD Board Resolutions No. 19/2024 & No. 32/2026)

**Target port:** `forma::privacy::br::anpd::cd_19_2024::AuthorizeAnpdTransferCompliance` (`--arg transfer=$tr_1`)

Requires **one admissible underlying operation** (Template #1 or #2) **PLUS** the transfer coordinates:

```toml
[[case.fact]]
relation = "forma::privacy::core::disclosure::TransferForOperation"
roles = { transfer = "$tr_1", operation = "$op_1" }

[[case.fact]]
relation = "forma::privacy::core::disclosure::TransferOfDatum"
roles = { transfer = "$tr_1", datum = "$d_1" }

[[case.fact]]
relation = "forma::privacy::core::disclosure::TransferToRecipient"
roles = { transfer = "$tr_1", recipient = "$proc_eu" }

[[case.fact]]
relation = "forma::privacy::core::disclosure::TransferDestinationJurisdiction"
roles = { transfer = "$tr_1", jurisdiction = "$JurisdictionEU" }

[[case.fact]]
relation = "forma::privacy::core::disclosure::TransferOccurredAt"
roles = { transfer = "$tr_1", occurred_at = "$t_2026_03_01" }

[[case.fact]]
relation = "forma::privacy::core::foundation::WorldClosureAttestation"
roles = { target = "$tr_1", universe = "$UniverseTransferConditions", authority = "$privacy_board", closure_basis = "$cb" }
```

And choose the applicable mechanism (**noting that the closed `$UniverseTransferConditions` above is mandatory in ALL mechanisms** — adequacy, CPCs/SCCs, BCRs/NCGs, specific clauses and specific consent, under both the LGPD and the GDPR):
- **EU/EEA adequacy (Res. 32/2026):** `std::world::time::TemporalContains(container: "$interval_2026_01_27_onward", contained: "$t_2026_03_01")`.
- **Full CPCs (Res. 19/2024, Annex II):** `Anpd19SccAdopted(transfer: "$tr_1", mechanism: "$cpc_1")` + `Anpd19SccIntegralAnnexIIAttested(transfer: "$tr_1", mechanism: "$cpc_1")`.

---

## 5. Multi-Data Erasure Request (LGPD Arts. 15–16 and 18)

**Target port:** `forma::privacy::rules::lifecycle_governance::AuthorizeErasureRequest` (`--arg request=$req_1`)

> If `$d_1` is not linked to an operation with a controller (`OperationProcessesDatum` / `OperationProducesDatum` / `DerivedFromDatum`), also declare `TargetGovernedByParty(target: "$d_1", governed_party: "$ctrl_1")` over `$d_1` (in addition to `$req_1`) so that the internal authority `$privacy_board` holds positive competence over the datum and its lineages (`V7-01`).

```toml
[[case.fact]]
relation = "forma::privacy::core::foundation::TargetGovernedByParty"
roles = { target = "$d_1", governed_party = "$ctrl_1" }

[[case.fact]]
relation = "forma::privacy::core::foundation::TargetGovernedByParty"
roles = { target = "$req_1", governed_party = "$ctrl_1" }

[[case.fact]]
relation = "forma::privacy::core::lifecycle::ErasureRequestedForDatum"
roles = { request = "$req_1", datum = "$d_1" }

[[case.fact]]
relation = "forma::privacy::core::lifecycle::ErasureRequestHasGround"
roles = { request = "$req_1", ground = "$ErasureGroundEndOfProcessing" } # ou $ErasureGroundUnnecessaryExcessiveUnlawful / $ErasureGroundConsentRevoked

[[case.fact]]
relation = "forma::privacy::core::lifecycle::ErasureRequestEvaluatedAt"
roles = { request = "$req_1", evaluated_at = "$t_eval" }

[[case.fact]]
relation = "forma::privacy::core::foundation::WorldClosureAttestation"
roles = { target = "$req_1", universe = "$UniverseErasureRequestData", authority = "$privacy_board", closure_basis = "$cb" }

[[case.fact]]
relation = "forma::privacy::core::foundation::WorldClosureAttestation"
roles = { target = "$d_1", universe = "$UniverseDatumOperations", authority = "$privacy_board", closure_basis = "$cb" }

[[case.fact]]
relation = "forma::privacy::core::foundation::WorldClosureAttestation"
roles = { target = "$d_1", universe = "$UniverseRetentionExceptions", authority = "$privacy_board", closure_basis = "$cb" }
```

- If the ground is `$ErasureGroundUnnecessaryExcessiveUnlawful` (Art. 18, IV): add `ErasureGroundSubstantiatedByAssessment(request: "$req_1", datum: "$d_1", assessment: "$ass_er")` + `AssessedBy` + `AssessmentValue: $AssessmentFavorable` under `$ScopeBasisAssessment`.
- If an Art. 16 retention exception is active at the instant `$t_eval`: declare `RetentionDurationForDatum`, `RetentionValidityIntervalForDatum`, `TemporalContains` and `LgpdArt16ExceptionKind`.

---

## 6. Operation under China PIPL (`cn::pipl`)

**Target ports:**
- Domestic operation: `forma::privacy::cn::pipl::legal_bases::AuthorizePiplOperation` (`--arg op=$op_1`)
- International transfer: `forma::privacy::cn::pipl::rights_transfers_pipia::AuthorizePiplTransferOperation` (`--arg transfer=$tr_1`)

On top of the facts of Template #1:
- Use exclusively `PiplArt13AllowedKind` (`$PiplArt13_1_Consent`, `$PiplArt13_2_ContractOrHr`, `$PiplArt13_3_LegalObligation`, `$PiplArt13_4_PublicHealthEmergency`, `$PiplArt13_5_NewsPublicSupervision`, `$PiplArt13_6_PubliclyDisclosed` or `$PiplArt13_7_OtherStatutoryCircumstances` — Legitimate Interest fails closed).
- **If there is sensitive data (`$PiplSensitiveCategoryScheme`) or a minor `< 14` (`PiplMinorUnder14Subject`):** declare admitted `PiplSensitiveSafeguardsClaimed(operation, assessment)` valid at the evaluated instant (`OperationEvaluationTime`, `V8-04`) (Art. 28), valid `PiplMinorRulesClaimed` + verified parental consent covering **all** purposes of the operation if `< 14` (Art. 31, `V8-03`), and `PiplSeparateConsentRecorded` for each subject (Art. 29 / Art. 23 / Art. 25 / Art. 26 public-venue image / Art. 39) when the operation rests on Art. 13(1).
- **Chapter III transfer + CAC 2022–2026:** always close `WorldClosureAttestation(target: "$tr_1", universe: "$UniverseTransferConditions", ...)`, report `PiplTransferArt39NoticeProvided(transfer: "$tr_1")` and adopt a valid, non-revoked mechanism (`PiplCacSecurityAssessmentPassed` — mandatory for CIIO/Important Data/Threshold —, `PiplCacStandardContractFiled`, `PiplCacCertificationObtained` or `PiplCrossBorderExemptionClaimed`, where non-sensitive `<100k` exemptions are also blocked if `TransferOfDatum` carries data of a minor `<14`, `V8-05`).

---

## 7. Operation under California CCPA / CPRA (`us::ca::ccpa`)

**Target ports:**
- Statutory coverage: `forma::privacy::us::ca::ccpa::governance::AuthorizeCcpaCoveredBusiness` (`--arg business=$biz_1`)
- Operation: `forma::privacy::us::ca::ccpa::governance::AuthorizeCcpaOperation` (`--arg op=$op_1`)

Delta of the *notice-and-opt-out* paradigm (**does not require** `BasisClaimedForOperation` nor prior consent for first-party adults):
1. Declare the § 1798.140(d) threshold (`CcpaBusinessMeetsThreshold(business: "$biz_1", threshold_kind: "$CcpaThresholdRevenue26_625M")`), the *Notice at Collection* (`CcpaNoticeAtCollectionClaimed` admitted under `$ScopeBasisAssessment` and valid at `OperationEvaluationTime`), all canonical closures **including** `OperationEvaluationTime` and `WorldClosureAttestation(target: "$op_1", universe: "$UniverseOperationEvalTimes", ...)` (`V8-01`).
2. **If there is *Sale/Sharing* (`CcpaOperationInvolvesSale` / `Sharing`):** respect manual opt-outs (`CcpaConsumerOptedOutOfSaleSharing`) and GPC (`CcpaGpcSignalActiveForSubject`) — restoration via `CcpaConsumerSubsequentOptIn` requires a valid consent covering **all** purposes, with `granted_at` strictly equal to `opted_in_at` and (for `< 13`) verified representation (`V8-02`) — plus affirmative opt-in covering all purposes for minors `< 16` (`< 13` parental, `13–15` self or parental).
3. **If there is SPI (`$CcpaSpiCategoryScheme`):** free until the consumer exercises `CcpaConsumerLimitedSpiUse` (which is not triggered by an isolated GPC signal); with an active limitation, every `OperationHasPurpose` must be covered by `CcpaOperationPurposePermittedForSpi` (§ 7027(m)) or by a subsequent valid consent covering all non-permitted purposes (`V8-02`).

---

## 8. Operation under UK GDPR / DUAA 2025 (`uk::gdpr`)

**Target ports:**
- Operation: `forma::privacy::uk::gdpr::legal_bases::AuthorizeUkGdprOperation` (`--arg op=$op_1`)
- Transfer: `forma::privacy::uk::gdpr::rights_transfers_dpia::AuthorizeUkGdprTransferOperation` (`--arg transfer=$tr_1`)
- On top of Template #1: use `UkGdprArt6AllowedKind`. For **`$UkGdprArt6fLegitimateInterests`**, add `UkGdprLiaBalancingClaimed(operation, basis, assessment)`. For **`$UkGdprArt6eaRecognisedLegitimateInterest`**, add `UkDuaaRliCategoryClaimed` with a Schedule 1 category (no LIA, but forbidden if there is `UkDuaaSignificantAdmOperation` — DUAA Art. 22B(4)). If there is `UkDuaaSignificantAdmOperation`, include favorable `UkDuaaArt22cSafeguardsClaimed` (and Art. 9(2)(a)/(g) if `$UkGdprSpecialCategoryScheme` is involved). In Chapter V / Sch. 7 transfers, close `$UniverseTransferConditions` and declare the instrument (`UkGdprIdtaAdopted` + `UkGdprTraClaimed` or an adequacy regulation).

---

## 9. Operation under Japan APPI (`jp::appi`)

**Target ports:**
- Operation: `forma::privacy::jp::appi::governance::AuthorizeJpAppiOperation` (`--arg op=$op_1`)
- Transfer: `forma::privacy::jp::appi::transfers_breach::AuthorizeJpAppiTransferOperation` (`--arg transfer=$tr_1`)
- No EU-style legal basis required in Template #1: declare a favorable and competent `JpAppiPurposeNoticeClaimed(operation, assessment)`. For `$JpAppiSpecialCareScheme` (Art. 20(2)), obtain valid consent from **all** subjects or `JpAppiSpecialCareExceptionClaimed`; for third-party provision (`JpAppiOperationInvolvesThirdPartyProvision`), opt-out (`JpAppiOptOutFilingSubmitted`) is **forbidden** in *Special Care*; in Art. 41 pseudonymized use, declare `JpAppiArt41SafeguardsClaimed`. In Art. 28 transfers, close `$UniverseTransferConditions` and declare PPC Adequacy, Equivalent System + monitoring or universal consent accompanied by `JpAppiForeignSystemInfoProvided`.

---

## 10. Operation under India DPDP (`ind::dpdp`)

> **Lexical convention (`CL-09`):** the namespace uses **`ind`** (not `in`) because `in` is a reserved keyword of the FormaSL lexer.

**Target ports:**
- Operation: `forma::privacy::ind::dpdp::governance::AuthorizeInDpdpOperation` (`--arg op=$op_1`)
- SDF / Transfer: `forma::privacy::ind::dpdp::sdf_transfers::AuthorizeInDpdpSdfCompliance` / `AuthorizeInDpdpTransferOperation`
- Use exclusively `$InDpdpSec6Consent` + `InDpdpSec5NoticeClaimed(operation, assessment)` (or a taxative legitimate use under `Sec. 7`, rejecting European Legitimate Interest). For minors `< 18` (`InDpdpProtectedChildSubject`), a verified `InDpdpVpcRecorded` is required and `InDpdpChildBehavioralTracking` / targeted ads are **prohibited**. For `InDpdpSignificantDataFiduciary`, `InDpdpIndiaDpoAppointed`, `InDpdpIndependentDataAuditorAppointed` and `InDpdpSdfDpiaClaimed` are required.

---

## 11. Operation under Canada PIPEDA (`ca::pipeda`) & Quebec Law 25 (`ca::qc::law25`)

- **PIPEDA (`ca::pipeda::governance::AuthorizePipedaOperation`):** declare `PipedaAppropriatePurposeClaimed(operation, assessment)` (Sec. 5(3)) and appropriate consent (`PipedaImpliedConsentRecorded` for common data or `PipedaExpressConsentRecorded` covering all subjects for `$PipedaSensitivityScheme` data, or a Sec. 7 exception). Transfers require `PipedaComparableProtectionClaimed` and closure under `$UniverseTransferConditions`.
- **Quebec Law 25 (`ca::qc::law25::governance::AuthorizeQcLaw25Operation`):** requires clearly presented consent (`QcLaw25ConsentPresentedSeparately`) + `QcLaw25ManifestConsentRecorded` (or `QcLaw25ExpressConsentRecorded` for `$QcLaw25SensitiveScheme`), parental for `< 14` (`QcLaw25MinorUnder14`), `QcLaw25PrivacyByDefaultClaimed` for a publicly offered technology, `QcLaw25TrackingOptInRecorded` when there is tracking/profiling and `QcLaw25Sec12_1SafeguardsClaimed` in ADM; transfers outside Quebec (`AuthorizeQcLaw25TransferOperation`) require `QcLaw25Sec17PiaClaimed` + `QcLaw25Sec17WrittenAgreementExecuted` + closure under `$UniverseTransferConditions`.

---

## 12. Operation under Brazil ECA Digital (`br::eca_digital`)

**Target ports:**
- Operation: `forma::privacy::br::eca_digital::governance::AuthorizeEcaDigitalOperation` (`--arg op=$op_1`)
- Algorithmic risk: `forma::privacy::br::eca_digital::governance::AuthorizeEcaDigitalRiskAssessmentRequired` (`--arg op=$op_1`)
- Composes directly over an operation already admissible under the **LGPD (`LgpdOperationAdmissible`)** (Template #1 + Art. 14 if `< 18` via `AdolescentDataSubject`/`ChildDataSubject`).
- In `EcaDigitalAgeGatedServiceOperation`, declare `EcaDigitalAgeAssuranceClaimed` with a reliable method (`$EcaAgeMethodDocumentVerification`, `$EcaAgeMethodPrivacyPreservingBiometric`, `$EcaAgeMethodTechnicalEstimation` or `$EcaAgeMethodAppStoreOsAgeSignal` without `EcaDigitalAgeSignalExposesExcessiveIdentity`) — `$EcaAgeMethodSimpleSelfDeclaration` fails closed — and add `EcaDigitalProviderOwnVerificationCompleted` in `EcaDigitalStrictlyProhibitedMinorContent` (Decree No. 12.880/2026). For services that encompass minors (`EcaDigitalMinorUnder18` or `EcaDigitalMinorAccessibleService`), a favorable `EcaDigitalHighPrivacyDefaultsClaimed` is required and `EcaDigitalBehavioralProfilingOfMinor`, `EcaDigitalTargetedAdsToMinor` and `EcaDigitalManipulativeDarkPatternOrLootBox` are prohibited.
