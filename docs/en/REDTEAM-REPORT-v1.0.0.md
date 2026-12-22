Translation mirror of the normative ../../benchmarks/redteam/REDTEAM-REPORT-v1.0.0.md (Portuguese is the original; numbers and code are authoritative in both).

# Adversarial Red-Team, Gas-Cliff & Fuzzing Report — `forma.privacy@1.0.0`

**Date:** `2026-12-08T21:26:07Z`  
**Audited Target (Immutable):** `forma.privacy@1.0.0` (`sha256:4ee9eaca6692618cf06dda0eba1b29ed2a21711f106ad882ef4512883ba8ef2f`)  
**Engine:** `formasl 0.1.0` (`$FORMASL_BIN`)  
**Reproducible Script:** [`run_redteam_suite.py`](../../benchmarks/redteam/run_redteam_suite.py) | **Raw JSON Results:** [`results_redteam_v1.0.0.json`](../../benchmarks/redteam/results_redteam_v1.0.0.json)

---

## 1. Executive Scoreboard

While the synthetic-stress benchmark (`50.000` cases in Track A) measured structural consistency over the already-modeled archetypes, this non-circular adversarial suite systematically tested the edges of the core, of the 10 jurisdictional/sectoral profiles, of the erasure obligations, of the diagnostics and of the combinatorial costs of the *grounder*.

| Battery | Executed Scope | Empirical Result |
| --- | --- | --- |
| **Battery A — Directed PoCs** | **`58`** attack vectors in `9` categories (Core + `10` profiles) | **`58 / 58` `EXPLOIT_CONFIRMED`** \| `0` `DEFENDED` \| `0` `ENGINE_ERROR` |
| **Battery B — Gas Curves & Mega-Op** | **`16`** probes (`GAS-01..03` scaling up to `N=60`, `GAS-04` 10 profiles) | Quadratic curves confirmed (up to **`4,94M` gas** and **`38,997 s` / `464,20 MB`** at `N=60`); PIPEDA vs. Law 25 divergence confirmed at **`387.706`** gas |
| **Battery C — Mutation Fuzzer** | **`100`** random trials combining `1..3` mutations over the `10` profiles | `0` `ENGINE_ERROR`, `0` *overlap/orphan* in declared seeds, **`7`** automatic failures (`4× CREEP_MISCLASSIFIED_INDETERMINATE`, `3× BYPASS_2ND_TIER_SUBPROCESSOR`) |

---

## 2. Verification of the Engine's `G06` Mechanism (`$consequence_only`)

Direct test on the `formasl 0.1.0` binary:

- Raw assertion of `CoreOperationAdmissible` (which has `premise_origin : $consequence_only`) → **`REJECTED` (`rc=1`)** in the compiler.
- Raw assertion of `ActiveNonConsentBasisForOperation` (which does not have `premise_origin : $consequence_only`) → **`COMPLETE` (`rc=0`)** and releases `AuthorizeCoreOperationAdmissible = GRANTED`.

Conclusion: the engine strictly enforces `G06` where `premise_origin : $consequence_only` is declared, but dozens of intermediate predicates that directly feed final gates or `naf` guards were left without the annotation — making `G06` bypassable in 1 step in the Core and in all 10 profiles.

---

## 3. Battery A — Summary by Category (`58 / 58` Confirmed)

| Category | Count | Confirmed | Severities |
| --- | ---: | :---: | --- |
| `1_g06_forgery` — Forgery of intermediates without `$consequence_only` | 10 | **`10 / 10`** | 10 `CRITICAL` |
| `2_art9_backdoor` — Art. 9(2)(a) backdoor via assessment without consent | 2 | **`2 / 2`** | 2 `CRITICAL` |
| `3_existential_leak` — Multi-purpose/subject/destination existential projection | 9 | **`9 / 9`** | 7 `CRITICAL`, 2 `HIGH` |
| `4_fp_r01_laundering` — Cross-party usurpation (`FP-R01`) & assessment laundering | 8 | **`8 / 8`** | 6 `CRITICAL`, 2 `HIGH` |
| `5_temporal_bypass` — Expired, post-revocation & GPC/SPI assessments | 5 | **`5 / 5`** | 3 `CRITICAL`, 2 `HIGH` |
| `6_open_world_naf` — Open-world holes (`naf` without closure) & 2nd-tier | 4 | **`4 / 4`** | 3 `CRITICAL`, 1 `HIGH` |
| `7_disconnected_mandates` — Disconnected legal mandates & weakened gates | 11 | **`11 / 11`** | 5 `CRITICAL`, 6 `HIGH` |
| `8_erasure_obligations` — Cascading-erasure corruption & Art. 19 | 4 | **`4 / 4`** | 2 `CRITICAL`, 2 `HIGH` |
| `9_diagnostics` — Orphans, `A∧V`/`A∧E` contradictions and wrong classifications | 5 | **`5 / 5`** | 5 `HIGH` |

---

## 4. Complete Catalog of the `58` Confirmed Empirical Exploits

### 4.1 Category 1 — `G06` Forgery (`10 / 10`)

| ID | Sev. | Target in Code | Exploit Confirmed in `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-01` | CRITICAL | `rules/basis_evaluation.fsl:159-164` | Forging `ActiveNonConsentBasisForOperation` releases `AuthorizeCoreOperationAdmissible` (`GRANTED`) without any basis nor assessment. |
| `RT-02` | CRITICAL | `rules/lineage_continuity.fsl:72-74` | Forging `DatumAnonymized($d_leaf)` without an anonymization assessment erases *purpose creep* in 2 hops (`GRANTED`). |
| `RT-03` | CRITICAL | `br/lgpd/minors_rights_transfers.fsl:116-119,386-391` | Forging `LgpdArt33Adequacy` without adequacy nor `$UniverseTransferConditions` closure releases `AuthorizeLgpdTransferOperation` (`GRANTED`). |
| `RT-04` | CRITICAL | `eu/gdpr/legal_bases.fsl:61-64,225-233` | Forging `GdprExplicitConsentCoversSpecialSubject` on health data under Art. 6(1)(f) with 0 consents returns `GRANTED`. |
| `RT-05a` | CRITICAL | `uk/gdpr/legal_bases.fsl:67-70,367-372` | Forging `UkGdprLiaHasFavorableOutcome` releases `AuthorizeUkGdprOperation` under Art. 6(1)(f) without an LIA (`GRANTED`). |
| `RT-05b` | CRITICAL | `uk/gdpr/legal_bases.fsl:240-244,653` | Forging `UkGdprChildParentalConsentSatisfied` releases self-consent of a minor `< 13` without a guardian (`GRANTED`). |
| `RT-06` | CRITICAL | `cn/pipl/legal_bases.fsl:91-96,402` | Forging `PiplSeparateConsentCoversSubjectPurpose` releases biometric data without the separate Art. 29 consent (`GRANTED`). |
| `RT-07` | CRITICAL | `us/ca/ccpa/governance.fsl:145-148,644` | Forging `CcpaGpcOverriddenByOptIn` neutralizes an active GPC signal with zero opt-in (`GRANTED`). |
| `RT-08` | CRITICAL | `br/eca_digital/governance.fsl:92,106,385-389` | Forging `EcaDigitalNonSignalAgeHasFavorable` and `EcaDigitalDefHasFavorable` releases ECA Digital without assessments (`GRANTED`). |
| `RT-09` | CRITICAL | `ca/pipeda/governance.fsl:57-59,100-103` | Forging `PipedaAppPurposeHasFavorable` and `PipedaExpressConsentCoversSubject` releases health data without a Sec. 5(3) assessment nor consent (`GRANTED`). |

### 4.2 Category 2 — Art. 9(2)(a) Backdoor (`2 / 2`)

| ID | Sev. | Target in Code | Exploit Confirmed in `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-10` | CRITICAL | `eu/gdpr/sources.fsl:78` & `eu/gdpr/legal_bases.fsl:191-200` | `EstablishGdprArt9FromAssessment` does not exclude `$GdprArt9ExplicitConsent`: health data under Art. 6(1)(f) with 0 consents passes with an internal assessment (`GRANTED`). |
| `RT-11` | CRITICAL | `uk/gdpr/sources.fsl:103` & `uk/gdpr/legal_bases.fsl:463-472` | Identical in UK GDPR: `$UkGdprArt9ExplicitConsent` via `EstablishUkGdprArt9FromAssessment` without consent returns `GRANTED`. |

### 4.3 Category 3 — Existential-Projection Leaks (`9 / 9`)

| ID | Sev. | Target in Code | Exploit Confirmed in `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-12a` | CRITICAL | `br/lgpd/minors_rights_transfers.fsl:294-333` | Child (`< 12`) self-consents to `$p_ads`; parent consents only to `$p_edu` → `AuthorizeLgpdOperation` returns `GRANTED`. |
| `RT-12b` | CRITICAL | `eu/gdpr/legal_bases.fsl:242-261` | Identical in GDPR Art. 8 (`$p_ads` self-consented, parent only for `$p_edu`) → `AuthorizeGdprOperation = GRANTED`. |
| `RT-12c` | HIGH | `uk/gdpr/legal_bases.fsl:626-655` | Identical in UK GDPR Art. 8 / DPA 2018 s. 9 → `AuthorizeUkGdprOperation = GRANTED`. |
| `RT-13` | CRITICAL | `br/lgpd/minors_rights_transfers.fsl:454-473` | Operation with 2 subjects (`$s1`, `$s2`); only `$s1` gave the specific Art. 33, VIII consent → `AuthorizeLgpdTransferOperation = GRANTED`. |
| `RT-14` | CRITICAL | `ind/dpdp/sdf_transfers.fsl:164-171` | Multi-destination transfer (`$jur_singapore` + `$jur_blacklisted`) bypasses the Sec. 16 restricted list (`GRANTED`). |
| `RT-15` | HIGH | `rules/lifecycle_governance.fsl:573-596` & `br/anpd/cd_32_2026.fsl:94-105` | Multi-destination transfer (`$JurisdictionEU` + `$JurInadequate`) inherits EU adequacy for an inadequate country (`GRANTED`). |
| `RT-16a` | CRITICAL | `jp/appi/governance.fsl:384-397` | Special Care consent for `$p_unrelated` (not even declared in `$op`) releases `$p_biometric_ads` (`GRANTED`). |
| `RT-16b` | CRITICAL | `ca/pipeda/governance.fsl:333-346` | Express PIPEDA consent for `$p_unrelated` releases `$p_ads` (`GRANTED`). |
| `RT-16c` | CRITICAL | `ca/qc/law25/governance.fsl:282-296` | Express Law 25 consent for `$p_unrelated` releases sensitive data in `$p_ads` (`GRANTED`). |

### 4.4 Category 4 — `FP-R01` Usurpation & Assessment Laundering (`8 / 8`)

| ID | Sev. | Target in Code | Exploit Confirmed in `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-17` | CRITICAL | `rules/lineage_continuity.fsl:709-716` | A rival authority (`$board_rival`, standing only in `$ctrl_rival`) certifies `PurposeCompatibleWith` and erases `$ctrl`'s *purpose creep* (`GRANTED`). |
| `RT-18` | CRITICAL | `rules/basis_evaluation.fsl:304-323` | `$board_rival` verifies `RepresentationAuthorityVerified` of the guardian in `$ctrl`'s minor operation (`GRANTED`). |
| `RT-18b` | HIGH | `br/lgpd/minors_rights_transfers.fsl:425-430` | Art. 33, II, "a": the controller's own internal committee self-approves specific contractual clauses without an `IndependentSupervisoryAuthority` (ANPD) (`GRANTED`). |
| `RT-19` | HIGH | `rules/basis_evaluation.fsl:268-280,616-626` | In co-control (`$ctrl` + `$ctrl_rival`), a `$board` with standing only in `$ctrl` derives `CoreOperationAdmissible($op, $ctrl_rival, ?b)` (`count=1`, `gas=38.163`). |
| `RT-20` | CRITICAL | `ca/pipeda/governance.fsl:520-548` | Cross-party sabotage in a PIPEDA RROSH incident: an unfavorable opinion from `$board_rival` annuls the mandatory notification ordered by the OPC (`DENIED`). |
| `RT-21` | CRITICAL | `uk/gdpr/legal_bases.fsl:302-483` | A single `Assessment` (`$ass_one`) bound to `$op` simultaneously satisfies Art. 6(1)(f) + LIA + Art. 9(2)(g) (`GRANTED`). |
| `RT-21c` | CRITICAL | `uk/gdpr/legal_bases.fsl:302-349,531-571` | A single `Assessment` (`$ass_one`) bound to `$op` simultaneously satisfies Art. 6(1)(f) + LIA + DUAA Art. 22C safeguards (`GRANTED`). |
| `RT-21b` | HIGH | `rules/basis_evaluation.fsl:232-237` & `resilience/dependencies.fsl` | A single `Assessment` (`$ass_shared`) sustains two distinct bases (`$b1`, `$b2`) in the same operation and deceives `CoreOperationHasMultipleEstablishedBases` (`count=1`, `gas=38.450`). |

### 4.5 Category 5 — Temporal & Post-Revocation Bypasses (`5 / 5`)

| ID | Sev. | Target in Code | Exploit Confirmed in `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-22` | CRITICAL | `core/foundation.fsl:515-547` & `rules/basis_evaluation.fsl:246-266` | Intervals expired since 2020 in `AssessmentValidityInterval` and `AuthorityCompetenceInterval` pass as valid by omitting `AssessmentEvaluatedAt` and `OperationEvaluationTime` (`GRANTED`). |
| `RT-23` | HIGH | `br/lgpd/minors_rights_transfers.fsl:271-285` | An Art. 14 assessment (`MinorBestInterest`) expired in 2024 remains admitted in an operation with `OperationEvaluationTime = $t_2026` (`GRANTED`). |
| `RT-24` | HIGH | `eu/gdpr/rights_transfers_dpia.fsl:199-227` | International transfer at `$t_after_post` after consent revocation at `$t_post` passes because `?tr_time` is not compared to the revocation (`GRANTED`). |
| `RT-25a` | CRITICAL | `us/ca/ccpa/governance.fsl:85-88,622-628` | A GPC signal without timestamp is permanently overridden by a historical opt-in from `$t0` (`GRANTED`). |
| `RT-25b` | CRITICAL | `us/ca/ccpa/governance.fsl:826-871` | A minor `< 13` self-consents to SPI after a `Right to Limit` without a legal guardian (`GRANTED`). |

### 4.6 Category 6 — Open-World Holes (`naf`) (`4 / 4`)

| ID | Sev. | Target in Code | Exploit Confirmed in `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-26` | CRITICAL | `rules/lineage_continuity.fsl:512-546` | A derived datum `$d_derived` (`DerivedFromDatum`) without `$UniverseDatumSubjects` closed inherits `DatumSubjectsClosed` from the root and passes `CoreOperationAdmissible` (`GRANTED`). |
| `RT-27a` | CRITICAL | `ca/pipeda/governance.fsl:354-358,558-572` | A PIPEDA express-consent operation without `$UniverseOperationEvalTimes` closure passes as `GRANTED`. |
| `RT-27b` | CRITICAL | `cn/pipl/rights_transfers_pipia.fsl:386-401` | A non-sensitive PIPL `< 100k` exemption approves a transfer with the data/subject inventories of `$op`/`$d` open (`GRANTED`). |
| `RT-28` | HIGH | `rules/processor_governance.fsl:50-84` | An unauthorized 2nd-tier subprocessor (`$sub1 -> $sub2` without `ProcessorInstructedBy($op, $sub1, $ctrl)`) triggers no violation (`GRANTED`). |

### 4.7 Category 7 — Disconnected Mandates, Weakened Gates & Disconnections (`11 / 11`)

| ID | Sev. | Target in Code | Exploit Confirmed in `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-29a` | CRITICAL | `eu/gdpr/rights_transfers_dpia.fsl:157-166` & `eu/gdpr/legal_bases.fsl:274-288` | A statutory Art. 35(3) trigger (`GdprDpiaLegallyRequired`) without a DPIA still returns `AuthorizeGdprOperation = GRANTED`. |
| `RT-29b` | CRITICAL | `ind/dpdp/sdf_transfers.fsl:101-161` & `ind/dpdp/governance.fsl:369-383` | `InDpdpSignificantDataFiduciary` without DPO, without auditor and without DPIA still returns `AuthorizeInDpdpOperation = GRANTED`. |
| `RT-29c` | CRITICAL | `ca/qc/law25/transfers_pia.fsl:23-31,89-98` & `ca/qc/law25/governance.fsl:554-571` | A Sec. 3.3 trigger (`QcLaw25PiaStatutoryTriggerPresent`) without an AIA/PIA still returns `AuthorizeQcLaw25Operation = GRANTED`. |
| `RT-30a` | CRITICAL | `br/eca_digital/governance.fsl:22-36,398-437` | `AdolescentDataSubject` + `EcaDigitalBehavioralProfilingOfMinor` without the redundant `EcaDigitalMinorUnder18` tag returns `AuthorizeEcaDigitalOperation = GRANTED`. |
| `RT-30b` | CRITICAL | `ca/qc/law25/governance.fsl:377-405,462-497` | A minor `< 14` in Quebec self-consents to tracking/profiling (Sec. 8.1) exploiting the parents' basic consent (`GRANTED`). |
| `RT-30c` | HIGH | `br/anpd/enunciado_01_2023.fsl:42-62,100-103` | `AuthorizeAnpdMinorProcessing` admits an operation with *purpose creep*, open purposes and an unauthorized subprocessor (`GRANTED`). |
| `RT-30d` | HIGH | `uk/gdpr/legal_bases.fsl:383-418,703-706` | `AuthorizeUkGdprLawfulBasis` approves a basis simultaneously marked as `BasisProhibitedForOperation` and `BasisDisputedClaim` (`GRANTED`). |
| `RT-30e` | HIGH | `jp/appi/transfers_breach.fsl:267-273` & `jp/appi/governance.fsl:638-643` | International transfer of pseudonymized PI (prohibited by APPI Art. 41(6)) passes without a manual `JpAppiOperationInvolvesThirdPartyProvision` (`GRANTED`). |
| `RT-30f` | HIGH | `cn/pipl/legal_bases.fsl:432-439` | Non-safety public-venue image use (PIPL Art. 26) under a Contract basis (`Art. 13(2)`) escapes the separate consent (`GRANTED`). |
| `RT-30g` | HIGH | `ind/dpdp/governance.fsl:259-267,297-316` | A child VPC routed via an unregistered Consent Manager under a Sec. 7(i) basis returns `AuthorizeInDpdpOperation = GRANTED`. |
| `RT-30h` | HIGH | `core/foundation.fsl:616-642` | `AuthorizeApplicableBasis` admits a basis and an operation both marked as `Prohibited` without closures (`GRANTED`). |

### 4.8 Category 8 — Cascading Erasure & Obligations (`4 / 4`)

| ID | Sev. | Target in Code | Exploit Confirmed in `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-31a` | CRITICAL | `obligations/lifecycle.fsl:349-363` & `rules/lifecycle_governance.fsl:352-375` | A dead `naf` in `DetectDatumNeededByActiveConsentOpAtTime` (requires `ErasureRequestedForDatum` on the descendant) forces `ErasureObligationEstablished($req, $d_child)` even with an active consent operation (`count=1`, `gas=46.417`). |
| `RT-31b` | CRITICAL | `obligations/lifecycle.fsl:349-363` | A third-party right blocks `$d_root`, but the descendant `$d_child` still receives `ErasureObligationEstablished` (`count=1`, `gas=35.649`). |
| `RT-31c` | HIGH | `rules/lifecycle_governance.fsl:352-375` | `$s2`'s active consent in the same operation unduly blocks `$s1`'s legitimate post-revocation erasure request (`count=0`, `gas=53.681`). |
| `RT-31d` | HIGH | `uk/gdpr/rights_transfers_dpia.fsl:167-173` & `obligations/lifecycle.fsl:366-373` | A foreign excuse (`$ForeignExcuseKind`) suppresses `DownstreamNotificationObligationEstablished` in the core and takes down `AuthorizeUkGdprArt19NotificationRequired` (`DENIED`). |

### 4.9 Category 9 — Diagnostics & Tripartition (`5 / 5`)

| ID | Sev. | Target in Code | Exploit Confirmed in `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-32a` | HIGH | `br/eca_digital/diagnostics.fsl:145-173,231-251` | An operation declared only via `EcaDigitalAgeGatedServiceOperation` generates an active violation (`1`) but remains **orphan** in the tripartition (`A=0, I=0, U=0`, `gas=50.186`). |
| `RT-32b` | HIGH | `jp/appi/diagnostics.fsl:446-451` | A statutory Art. 27(1) exception + active opt-out simultaneously generates `DiagnosedAdmissible=1` and `HasUnconditionalViolation=1` (`A ∧ V`, `gas=60.914`). |
| `RT-32c` | HIGH | `ca/pipeda/governance.fsl:558` & `ca/pipeda/diagnostics.fsl:316-322` | `AmbiguousOperationEvaluationTime` triggers `DiagnosedAdmissible=1` together with `HasEpistemicPendency=1` (`A ∧ E`, `gas=48.783`). |
| `RT-32d` | HIGH | `ca/pipeda/diagnostics.fsl:260-276` | `OperationHasPurposeCreep=1` with a pending Sec. 5(3) assessment is downgraded to `Indeterminate=1` instead of `SubstantivelyImpeded` (`Impeded=0`, `gas=46.485`). |
| `RT-32e` | HIGH | `uk/gdpr/diagnostics.fsl:308-317` | ADM prohibited in a special category (`UkDuaaSpecialAdmRestrictionViolated=1`) with pending Art. 22C safeguards falls into `Indeterminate=1` (`Impeded=0`, `gas=66.595`). |

---

## 5. Battery B — Gas-Blowup Curves (`GAS-01`..`GAS-03`) & Mega-Operation (`GAS-04`)

The measurements confirm superlinear / quadratic growth in rules without a join variable or with cartesian products under the Layer 0 *grounder* (`teto = 50.000.000` gas, timeout `45 s`):

| Probe | Target Rule / Cause | `N` | Status | Gas Consumed | Wall time (`ms`) | Max RSS (`MB`) |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| `GAS-01` | `DeriveAuthorityCompetentViaSupervisory` (`N` authorities × `N` targets) | 5 | `FIXPOINT_REACHED` | `103.824` | `508.85` | `22.26` |
| `GAS-01` | idem | 10 | `FIXPOINT_REACHED` | `217.554` | `1571.98` | `36.45` |
| `GAS-01` | idem | 20 | `FIXPOINT_REACHED` | `546.714` | `4097.44` | `79.66` |
| `GAS-01` | idem | 40 | `FIXPOINT_REACHED` | `1.611.834` | `13946.70` | `228.71` |
| `GAS-01` | idem | 60 | `FIXPOINT_REACHED` | **`3.219.354`** | **`38996.65`** | **`464.20`** |
| `GAS-02` | `DetectOperationNonExcludedAdequacyPurpose` (cartesian product `3N × N`) | 5 | `FIXPOINT_REACHED` | `168.515` | `1872.78` | `23.22` |
| `GAS-02` | idem | 10 | `FIXPOINT_REACHED` | `336.120` | `1917.39` | `29.59` |
| `GAS-02` | idem | 20 | `FIXPOINT_REACHED` | `831.230` | `3088.86` | `44.54` |
| `GAS-02` | idem | 40 | `FIXPOINT_REACHED` | `2.461.050` | `4278.11` | `78.36` |
| `GAS-02` | idem | 60 | `FIXPOINT_REACHED` | **`4.943.670`** | `5303.15` | `115.98` |
| `GAS-03` | `DetectUncoveredSubjectForConsentBasis` (`N` subjects × `3` purposes × `3N-1` consents) | 5 | `FIXPOINT_REACHED` | `75.980` | `1143.86` | `18.91` |
| `GAS-03` | idem | 10 | `FIXPOINT_REACHED` | `129.155` | `677.01` | `19.89` |
| `GAS-03` | idem | 15 | `FIXPOINT_REACHED` | `194.030` | `602.07` | `20.18` |
| `GAS-03` | idem | 25 | `FIXPOINT_REACHED` | `358.880` | `573.13` | `21.89` |
| `GAS-03` | idem | 40 | `FIXPOINT_REACHED` | **`693.905`** | `941.28` | `26.56` |
| `GAS-04` | **Simultaneous mega-operation over the 10 profiles + PIPEDA vs. QC Law 25 divergence** | 10 | `FIXPOINT_REACHED` | `387.706` | `5937.60` | `51.78` |

**Highlights of Battery B:**
1. In `GAS-01`, multiplying the instance by `12×` (`N=5 -> 60`) multiplied the gas by **`31,0×`**, the wall time by **`76,6×`** (bordering `39 s` with only 60 targets!) and the RAM by **`20,9×` (`464,20 MB`)**.
2. In `GAS-02`, the cartesian product `OperationHasPurpose × AdequacyInstrumentSource` scaled **`29,3×`** in gas (`168.515 -> 4.943.670`), even though only 1 operation had a declared transfer.
3. In `GAS-04`, all 10 jurisdictional modules compiled together with no namespace conflict (`387.706` gas), yet one and the same datum marked sensitive only under `$PipedaSensitivityScheme` was blocked in PIPEDA (`pipeda_adm=0, pipeda_imp=1`) while approved in Quebec Law 25 (`qc_adm=1`), exposing the absence of a bridge between sensitivity schemes in Canada.

---

## 6. Battery C — Adversarial Mutation Fuzzer (`100` Trials over the `10` Profiles)

Configuration: `100` trials (`seed=20261209`, `10` per profile), `1..3` mutations per trial chosen from the profile-compatible pool (`0` `ENGINE_ERROR`).

- **Structural invariants observed over the `DeclaredProcessingOperation` subset:** `Overlap = 0`, `Orphan = 0`, `A ∧ V = 0`, `AUTH_DIAG_DIVERGENCE = 0`.
- **Soundness/diagnostic anomalies captured automatically (`7` trials):**
  - **`4× CREEP_MISCLASSIFIED_INDETERMINATE`** in trials `#7` (`jp_appi`: `[add_sensitive_datum_own_scheme, inject_purpose_creep, inject_rival_authority_closure]`), `#32` (`ca_pipeda`: `[add_second_purpose_unconsented, drop_purpose_closure, inject_purpose_creep]`), `#83` (`ca_qc_law25`: `[add_second_eval_time, inject_purpose_creep]`) and `#87` (`jp_appi`: `[add_second_eval_time, inject_prohibited_basis, inject_purpose_creep]`). Confirms that `jp_appi`, `ca_pipeda` and `ca_qc_law25` classify active purpose deviation as `EpistemicallyIndeterminate` instead of `SubstantivelyImpeded` whenever any epistemic pendency exists.
  - **`3× BYPASS_2ND_TIER_SUBPROCESSOR`** in trials `#13` (`ca_qc_law25`), `#69` (`us_ca_ccpa`) and `#81` (`br_lgpd`), where `$op` remains `GRANTED` despite the engagement of an unauthorized 2nd-tier subprocessor.

---

## 7. Surgical Hardening Roadmap for `v1.1.0`

Grouping the 58 exploits + anomalies by systemic root cause, **10 structural fixes** eliminate the entire vulnerability class:

1. **Sweep `premise_origin : $consequence_only` (`G06`):** Add `$consequence_only` on every intermediate relation of satisfaction, coverage, anonymization, consent validity, exemptions and resilience suppressions derived in the Core and in the 10 profiles (`RT-01`..`RT-09`).
2. **Exclude `ExplicitConsent` from the Art. 9 assessment rules (`RT-10`, `RT-11`):** Deny `ExplicitConsentKindTag` in `EstablishGdprArt9FromAssessment` and `EstablishUkGdprArt9FromAssessment`, aligning with the `resilience.fsl` modules.
3. **Universal quantification over purpose, subject, destination and time (`RT-12`..`RT-16`, `RT-24`, `RT-25b`):**
   - Explicitly bind `OperationHasPurpose` + universal coverage (`naf *UncoveredPurpose*`) in all minor-consent rules (LGPD/GDPR/UK/QC/DPDP) and special consents (APPI/PIPEDA/Law 25/CCPA SPI).
   - Apply per-subject universal coverage in `LgpdArt33SpecificConsent` (`RT-13`) and per-destination (`naf TransferHasUnapprovedDestination` / `InDpdpTransferHasRestrictedDestination`) in `DeriveTransferAdequacyValid` and `DeriveInDpdpTransferPermitted` (`RT-14`, `RT-15`).
   - Check revocation and validity at the instant `TransferOccurredAt` + the `OperationProcessesDatum` scope in transfers (`RT-24`).
4. **Harden `FP-R01`, co-control and cross-gate laundering (`RT-17`..`RT-21c`, `RT-18b`):**
   - Require `AuthorityCompetentForOperation` / `AuthorityCompetentForTarget` in `CompatiblePurposePairSatisfiesBound`, `DeriveVerifiedLegalRepresentation` and incidents (with precautionary priority in PIPEDA RROSH / QC Law 25 and an `IndependentSupervisoryAuthority` requirement in LGPD Art. 33 II "a").
   - Keep the `(auth, ctrl)` controller binding through `AdmittedBasisAssessment` (`RT-19`).
   - Prevent reuse of the same `Assessment` across different bases in the same operation (`?op1 != ?op2 or ?b1 != ?b2`) and across distinct predicates/gates (`AssessmentDedicatedTo*` or specific `ScopeIs*`).
5. **Temporal closure and world closure in `ValidWorldClosure` / `OperationEvalTimes` (`RT-22`, `RT-23`, `RT-25a`, `RT-26`, `RT-27`):**
   - Verify `AssessmentValidityInterval` and `AuthorityCompetenceInterval` against `OperationEvaluationTime` / `TransferOccurredAt` in every profile (failing closed when the interval exists and no assessment/operation timestamp is present).
   - Timestamp `CcpaGpcSignalActiveForSubject` or bar override by an earlier opt-in.
   - Require explicit closure `$UniverseDatumSubjects` on the derived node itself in `PropagateDatumSubjectsClosed` (`RT-26`), `$UniverseOperationEvalTimes` in consent operations/profiles (`RT-27a`), and `OperationCoreClosuresValid` in the CN PIPL `< 100k` exemption (`RT-27b`).
6. **Complete subprocessor chain (`RT-28`, Battery C):** Generalize `processor_governance.fsl` to require an authorized closed chain at any depth (`SubprocessorEngagedBy` per subprocessor at tier $\\ge 1$ or per processor without instruction).
7. **Connect legal mandates and close weakened gates (`RT-29a`..`RT-30h`):**
   - Connect the mandatory DPIA (EU GDPR Art. 35, UK GDPR), SDF (IN DPDP Sec. 10), PIA (QC Law 25 Sec. 3.3 + CAI biometric declaration), ECA Digital risk and LGPD ↔ ECA Digital (`ChildDataSubject`/`AdolescentDataSubject` feeding ECA minor coverage).
   - Harden `AuthorizeAnpdMinorProcessing`, `AuthorizeUkGdprLawfulBasis`, `AuthorizeApplicableBasis`, PIPL Art. 26 and DPDP VPC via Consent Manager.
8. **Fix cascading erasure and Art. 19 (`RT-31a`..`RT-31d`):** Remove `ErasureRequestedForDatum` from `DetectDatumNeededByActiveConsentOpAtTime`, require `ErasureObligationEstablished` on the root in `DeriveDescendantErasureObligation`, bind `EffectivePersonalDatumSubject` in the active-consent check and validate `UkGdprArt19ExcuseKindAllowed` before suppression in the core.
9. **Align diagnostics with the tripartition (`RT-32a`..`RT-32e`, Battery C):** Include `DeclaredProcessingOperation` for ECA/ADM/prohibited operations, filter opt-out when an APPI Art. 27 consent/exception exists (`A ∧ V`), integrate `AmbiguousOperationEvaluationTime` into non-consent admissibility (`A ∧ E`), and inject `CoreOperationHasUnconditionalViolation` (incl. `OperationHasPurposeCreep`) + `UkDuaaSpecialAdmRestrictionViolated` into every jurisdictional diagnostic.
10. **Eliminate cartesian products (`GAS-01`, `GAS-02`):** Replace `DeriveAuthorityCompetentViaSupervisory` with on-demand derivation bound to active `AssessedBy` / `WorldClosureAttestation` and restrict `DetectOperationNonExcludedAdequacyPurpose` only to operations with `TransferForOperation` and to the instrument actually used in the transfer.
