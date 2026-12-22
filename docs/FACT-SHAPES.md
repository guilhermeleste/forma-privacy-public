# FormaPrivacy — Minimum Viable Fact Shapes (`FACT-SHAPES`)

Guia prático para ingestão em `DynamicFactSet` (`*.fsl` / `[[case.fact]]`) utilizando diretamente as portas parametrizadas exportadas pela biblioteca `forma::privacy::*`.

> **Regra de ouro (`premise_origin : $consequence_only` e competência positiva `V7-01`):** não injete relações `premise_origin : $consequence_only` (`LgpdOperationAdmissible`, `CoreOperationAdmissible`, `ErasureAdmissibleForDatum`, `TransferAdequacyValid`, `AuthorityCompetentForTarget`, etc.) — o runtime recusa com `REJECTED`. Além disso, em **dados (`PersonalDatum`) ou pedidos de eliminação (`ErasureRequest`) órfãos** (não vinculados a nenhuma `OperationProcessesDatum`/`OperationProducesDatum` nem herdados por `DerivedFromDatum`), declare `TargetGovernedByParty(target: ..., governed_party: $ctrl_1)` quando atestados por autoridade organizacional interna (autoridade supervisora `IndependentSupervisoryAuthority` dispensa `TargetGovernedByParty`). Forneça os fatos de entrada abaixo e invoque as portas `Check...` / `Authorize...`.

---

## Pré-requisitos Compartilhados por Organização (`Bootstrap`)

Declarados uma única vez por controlador e junta/autoridade avaliadora:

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

Para supervisão independente (ex.: ANPD, comitê independente ou juízo), use `IndependentSupervisoryAuthority(authority: $supervisory_board)` no lugar de `AuthorityStandingForParty`.

---

## 1. Operação Comum (LGPD Art. 7º, II — Obrigação Legal ou Execução Contratual)

**Porta alvo:** `forma::privacy::br::lgpd::legal_bases::AuthorizeLgpdOperation` (`--arg op=$op_1`)

Fatos mínimos por operação (`14` fatos para operação + dado com 1 titular):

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

> **Se a base for consentimento (`$LgpdArt7Consent`):** substitua `BasisSupportedByAssessment` por `ConsentGrantedBySubject` (ou `ConsentGrantedByRepresentative` + `VerifiedLegalRepresentation`), `ConsentScopedToOperation`, `OperationEvaluationTime` (`$UniverseOperationEvalTimes` fechado) e ordens `std::world::time::Before`.

---

## 2. Operação com Dado Sensível (LGPD Art. 11)

**Diferencial sobre o molde #1:**

1. Classifique o dado no esquema fechado da LGPD (`$LgpdSensitiveCategoryScheme`):
   ```toml
   [[case.fact]]
   relation = "forma::privacy::core::data::DatumSensitivityInScheme"
   roles = { datum = "$d_1", category = "$LgpdCategoryHealth", scheme = "$LgpdSensitiveCategoryScheme" }
   ```
2. Use exclusivamente `NormativeBasisKind` do Art. 11 (ex.: `$LgpdArt11SpecificConsent`, `$LgpdArt11HealthProtection`, `$LgpdArt11FraudPrevention`) — `$LgpdArt7LegitimateInterest`, `$LgpdArt7ContractExecution` e `$LgpdArt7CreditProtection` disparam veto automático (`LgpdOperationHasSensitiveViolation`).
3. **Se a operação misturar dados sensíveis e comuns:** adicione avaliação situada de homogeneidade (`LgpdMixedDataHomogeneityAssessed` + `AssessedBy` + `AssessmentValue: $AssessmentFavorable`).

---

## 3. Linhagem Derivada, Anonimização e Reabertura por Reidentificação

**Diferencial sobre os moldes #1/#2:**

- Ligue a derivação com `DerivedFromDatum(derived_datum: "$d_derived", source_datum: "$d_root")` (suporta cadeias multi-hop sem redeclarar titulares na folha, desde que a raiz possua `$UniverseDatumSubjects` fechado).
- Para interromper a propagação normativa na derivação anonimizada (exigindo autoridade competente em `$ScopeAnonymization`):
  ```toml
  [[case.fact]]
  relation = "forma::privacy::core::data::AnonymizationDeclassified"
  roles = { datum = "$d_derived", assessment = "$ass_anon", basis = "$b_anon" }
  # + AssessedBy($ass_anon, $board_anon) e AssessmentValue($ass_anon, $AssessmentFavorable)
  ```
- Para suspender cautelarmente ou reabrir a identificação (exigindo autoridade em `$ScopeReidentification`):
  - Suspeita: `ReidentificationSuspicionRaised(datum: "$d_derived", indicator: "$ind_1")` → suspende `DatumAnonymized` imediatamente;
  - Confirmação / Refutação / Inconclusão: `ReidentificationRiskReopened(datum: "$d_derived", assessment: "$ass_reid")` + `AssessedBy` + `AssessmentValue` (`$AssessmentFavorable` reabre; `$AssessmentUnfavorable` refuta mantendo a anonimização; `$AssessmentInconclusive` preserva suspensão cautelar).

---

## 4. Transferência Internacional (LGPD Art. 33 + Res. CD/ANPD nº 19/2024 & nº 32/2026)

**Porta alvo:** `forma::privacy::br::anpd::cd_19_2024::AuthorizeAnpdTransferCompliance` (`--arg transfer=$tr_1`)

Exige **uma operação subjacente admissível** (Molde #1 ou #2) **MAIS** as coordenadas da transferência:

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

E escolha o mecanismo aplicável (**observando que `$UniverseTransferConditions` fechado acima é obrigatório em TODOS os mecanismos** — adequação, CPCs/SCCs, BCRs/NCGs, cláusulas específicas e consentimento específico, tanto na LGPD quanto no GDPR):
- **Adequação EU/EEE (Res. 32/2026):** `std::world::time::TemporalContains(container: "$interval_2026_01_27_onward", contained: "$t_2026_03_01")`.
- **CPCs integrais (Res. 19/2024, Anexo II):** `Anpd19SccAdopted(transfer: "$tr_1", mechanism: "$cpc_1")` + `Anpd19SccIntegralAnnexIIAttested(transfer: "$tr_1", mechanism: "$cpc_1")`.

---

## 5. Solicitação Multi-Dado de Eliminação (LGPD Arts. 15–16 e 18)

**Porta alvo:** `forma::privacy::rules::lifecycle_governance::AuthorizeErasureRequest` (`--arg request=$req_1`)

> Se `$d_1` não estiver ligado a uma operação com controlador (`OperationProcessesDatum` / `OperationProducesDatum` / `DerivedFromDatum`), declare `TargetGovernedByParty(target: "$d_1", governed_party: "$ctrl_1")` também sobre `$d_1` (além de `$req_1`) para que a autoridade interna `$privacy_board` detenha competência positiva sobre o dado e suas linhagens (`V7-01`).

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

- Se o fundamento for `$ErasureGroundUnnecessaryExcessiveUnlawful` (Art. 18, IV): acrescente `ErasureGroundSubstantiatedByAssessment(request: "$req_1", datum: "$d_1", assessment: "$ass_er")` + `AssessedBy` + `AssessmentValue: $AssessmentFavorable` em `$ScopeBasisAssessment`.
- Se houver exceção de conservação do Art. 16 ativa no instante `$t_eval`: declare `RetentionDurationForDatum`, `RetentionValidityIntervalForDatum`, `TemporalContains` e `LgpdArt16ExceptionKind`.

---

## 6. Operação sob China PIPL (`cn::pipl`)

**Portas alvo:**
- Operação doméstica: `forma::privacy::cn::pipl::legal_bases::AuthorizePiplOperation` (`--arg op=$op_1`)
- Transferência internacional: `forma::privacy::cn::pipl::rights_transfers_pipia::AuthorizePiplTransferOperation` (`--arg transfer=$tr_1`)

Sobre os fatos do Molde #1:
- Use exclusivamente `PiplArt13AllowedKind` (`$PiplArt13_1_Consent`, `$PiplArt13_2_ContractOrHr`, `$PiplArt13_3_LegalObligation`, `$PiplArt13_4_PublicHealthEmergency`, `$PiplArt13_5_NewsPublicSupervision`, `$PiplArt13_6_PubliclyDisclosed` ou `$PiplArt13_7_OtherStatutoryCircumstances` — Legítimo Interesse falha fechado).
- **Se houver dado sensível (`$PiplSensitiveCategoryScheme`) ou menor `< 14` (`PiplMinorUnder14Subject`):** declare `PiplSensitiveSafeguardsClaimed(operation, assessment)` admitida e vigente no instante avaliado (`OperationEvaluationTime`, `V8-04`) (Art. 28), `PiplMinorRulesClaimed` vigente + consentimento parental verificado cobrindo **todas** as finalidades da operação se `< 14` (Art. 31, `V8-03`), e `PiplSeparateConsentRecorded` para cada titular (Art. 29 / Art. 23 / Art. 25 / Art. 26 imagem em local público / Art. 39) quando a operação se apoiar no Art. 13(1).
- **Transferência Cap. III + CAC 2022–2026:** feche sempre `WorldClosureAttestation(target: "$tr_1", universe: "$UniverseTransferConditions", ...)`, informe `PiplTransferArt39NoticeProvided(transfer: "$tr_1")` e adote um mecanismo vigente e não revogado (`PiplCacSecurityAssessmentPassed` — obrigatório para CIIO/Dados Importantes/Limiar —, `PiplCacStandardContractFiled`, `PiplCacCertificationObtained` ou `PiplCrossBorderExemptionClaimed`, onde isenções `<100k` não-sensíveis também são bloqueadas se `TransferOfDatum` transportar dado de menor `<14`, `V8-05`).

---

## 7. Operação sob Califórnia CCPA / CPRA (`us::ca::ccpa`)

**Portas alvo:**
- Cobertura estatutária: `forma::privacy::us::ca::ccpa::governance::AuthorizeCcpaCoveredBusiness` (`--arg business=$biz_1`)
- Operação: `forma::privacy::us::ca::ccpa::governance::AuthorizeCcpaOperation` (`--arg op=$op_1`)

Diferencial do paradigma *notice-and-opt-out* (**não exige** `BasisClaimedForOperation` nem consentimento prévio para adultos em primeira parte):
1. Declare limiar do § 1798.140(d) (`CcpaBusinessMeetsThreshold(business: "$biz_1", threshold_kind: "$CcpaThresholdRevenue26_625M")`), *Notice at Collection* (`CcpaNoticeAtCollectionClaimed` admitido sob `$ScopeBasisAssessment` e vigente em `OperationEvaluationTime`), todos os fechamentos canônicos **incluindo** `OperationEvaluationTime` e `WorldClosureAttestation(target: "$op_1", universe: "$UniverseOperationEvalTimes", ...)` (`V8-01`).
2. **Se houver *Sale/Sharing* (`CcpaOperationInvolvesSale` / `Sharing`):** respeite opt-outs manuais (`CcpaConsumerOptedOutOfSaleSharing`) e GPC (`CcpaGpcSignalActiveForSubject`) — restauração via `CcpaConsumerSubsequentOptIn` requer consentimento válido cobrindo **todas** as finalidades, com `granted_at` estritamente igual a `opted_in_at` e (para `< 13`) representação verificada (`V8-02`) — além de opt-in afirmativo cobrindo todas as finalidades para menores `< 16` (`< 13` parental, `13–15` próprio ou parental).
3. **Se houver SPI (`$CcpaSpiCategoryScheme`):** livre até que o consumidor exerça `CcpaConsumerLimitedSpiUse` (que não é disparado por GPC isolado); havendo limitação ativa, todas as `OperationHasPurpose` devem estar cobertas por `CcpaOperationPurposePermittedForSpi` (§ 7027(m)) ou por consentimento subsequente válido em todas as finalidades não permitidas (`V8-02`).

---

## 8. Operação sob Reino Unido UK GDPR / DUAA 2025 (`uk::gdpr`)

**Portas alvo:**
- Operação: `forma::privacy::uk::gdpr::legal_bases::AuthorizeUkGdprOperation` (`--arg op=$op_1`)
- Transferência: `forma::privacy::uk::gdpr::rights_transfers_dpia::AuthorizeUkGdprTransferOperation` (`--arg transfer=$tr_1`)
- Sobre o Molde #1: utilize `UkGdprArt6AllowedKind`. Para **`$UkGdprArt6fLegitimateInterests`**, adicione `UkGdprLiaBalancingClaimed(operation, basis, assessment)`. Para **`$UkGdprArt6eaRecognisedLegitimateInterest`**, adicione `UkDuaaRliCategoryClaimed` com categoria do Anexo 1 (sem LIA, mas proibido se houver `UkDuaaSignificantAdmOperation` — DUAA Art. 22B(4)). Se houver `UkDuaaSignificantAdmOperation`, inclua `UkDuaaArt22cSafeguardsClaimed` favorável (e Art. 9(2)(a)/(g) se envolver `$UkGdprSpecialCategoryScheme`). Em transferências Cap. V / Sch. 7, feche `$UniverseTransferConditions` e declare instrumento (`UkGdprIdtaAdopted` + `UkGdprTraClaimed` ou regulamento de adequação).

---

## 9. Operação sob Japão APPI (`jp::appi`)

**Portas alvo:**
- Operação: `forma::privacy::jp::appi::governance::AuthorizeJpAppiOperation` (`--arg op=$op_1`)
- Transferência: `forma::privacy::jp::appi::transfers_breach::AuthorizeJpAppiTransferOperation` (`--arg transfer=$tr_1`)
- Não requer base legal europeia no Molde #1: declare `JpAppiPurposeNoticeClaimed(operation, assessment)` favorável e competente. Para `$JpAppiSpecialCareScheme` (Art. 20(2)), obtenha consentimento válido para **todos** os titulares ou `JpAppiSpecialCareExceptionClaimed`; para fornecimento a terceiros (`JpAppiOperationInvolvesThirdPartyProvision`), o opt-out (`JpAppiOptOutFilingSubmitted`) é **vedado** em *Special Care*; em Art. 41 pseudoanonimizado, declare `JpAppiArt41SafeguardsClaimed`. Em transferências Art. 28, feche `$UniverseTransferConditions` e declare PPC Adequacy, Equivalent System + monitoramento ou consentimento universal acompanhado de `JpAppiForeignSystemInfoProvided`.

---

## 10. Operação sob Índia DPDP (`ind::dpdp`)

> **Convenção léxica (`CL-09`):** o namespace usa **`ind`** (não `in`) porque `in` é palavra reservada do lexer do FormaSL.

**Portas alvo:**
- Operação: `forma::privacy::ind::dpdp::governance::AuthorizeInDpdpOperation` (`--arg op=$op_1`)
- SDF / Transferência: `forma::privacy::ind::dpdp::sdf_transfers::AuthorizeInDpdpSdfCompliance` / `AuthorizeInDpdpTransferOperation`
- Use exclusivamente `$InDpdpSec6Consent` + `InDpdpSec5NoticeClaimed(operation, assessment)` (ou uso legítimo taxativo `Sec. 7`, rejeitando Legítimo Interesse europeu). Para menores `< 18` (`InDpdpProtectedChildSubject`), exige `InDpdpVpcRecorded` verificado e **proíbe** `InDpdpChildBehavioralTracking` / anúncios direcionados. Para `InDpdpSignificantDataFiduciary`, exige `InDpdpIndiaDpoAppointed`, `InDpdpIndependentDataAuditorAppointed` e `InDpdpSdfDpiaClaimed`.

---

## 11. Operação sob Canadá PIPEDA (`ca::pipeda`) & Quebec Law 25 (`ca::qc::law25`)

- **PIPEDA (`ca::pipeda::governance::AuthorizePipedaOperation`):** declare `PipedaAppropriatePurposeClaimed(operation, assessment)` (Sec. 5(3)) e consentimento apropriado (`PipedaImpliedConsentRecorded` para dados comuns ou `PipedaExpressConsentRecorded` cobrindo todos os titulares em dados `$PipedaSensitivityScheme`, ou exceção Sec. 7). Transferências exigem `PipedaComparableProtectionClaimed` e fechamento em `$UniverseTransferConditions`.
- **Quebec Law 25 (`ca::qc::law25::governance::AuthorizeQcLaw25Operation`):** exige consentimento destacado (`QcLaw25ConsentPresentedSeparately`) + `QcLaw25ManifestConsentRecorded` (ou `QcLaw25ExpressConsentRecorded` para `$QcLaw25SensitiveScheme`), parental para `< 14` (`QcLaw25MinorUnder14`), `QcLaw25PrivacyByDefaultClaimed` para produto tecnológico público, `QcLaw25TrackingOptInRecorded` quando houver rastreamento/perfilamento e `QcLaw25Sec12_1SafeguardsClaimed` em ADM; transferências fora de Quebec (`AuthorizeQcLaw25TransferOperation`) exigem `QcLaw25Sec17PiaClaimed` + `QcLaw25Sec17WrittenAgreementExecuted` + fechamento em `$UniverseTransferConditions`.

---

## 12. Operação sob Brasil ECA Digital (`br::eca_digital`)

**Portas alvo:**
- Operação: `forma::privacy::br::eca_digital::governance::AuthorizeEcaDigitalOperation` (`--arg op=$op_1`)
- Risco algorítmico: `forma::privacy::br::eca_digital::governance::AuthorizeEcaDigitalRiskAssessmentRequired` (`--arg op=$op_1`)
- Compõe diretamente sobre uma operação já admissível na **LGPD (`LgpdOperationAdmissible`)** (Molde #1 + Art. 14 se `< 18` via `AdolescentDataSubject`/`ChildDataSubject`).
- Em `EcaDigitalAgeGatedServiceOperation`, declare `EcaDigitalAgeAssuranceClaimed` com método confiável (`$EcaAgeMethodDocumentVerification`, `$EcaAgeMethodPrivacyPreservingBiometric`, `$EcaAgeMethodTechnicalEstimation` ou `$EcaAgeMethodAppStoreOsAgeSignal` sem `EcaDigitalAgeSignalExposesExcessiveIdentity`) — `$EcaAgeMethodSimpleSelfDeclaration` falha fechado — e acrescente `EcaDigitalProviderOwnVerificationCompleted` em `EcaDigitalStrictlyProhibitedMinorContent` (Decreto nº 12.880/2026). Para serviços que abrangem menores (`EcaDigitalMinorUnder18` ou `EcaDigitalMinorAccessibleService`), exige `EcaDigitalHighPrivacyDefaultsClaimed` favorável e veda `EcaDigitalBehavioralProfilingOfMinor`, `EcaDigitalTargetedAdsToMinor` e `EcaDigitalManipulativeDarkPatternOrLootBox`.
