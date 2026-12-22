# FormaPrivacy — Roadmap de Evolução Semântica (`v0.3.0` → `v1.0.0`)

Este documento registra a execução consolidada do roadmap `v0.3.0` → `v1.0.0` sobre a base tipada da Emenda Normativa 51 (`FormaSL master @ dc918e144`), mantendo integralmente a restrição **Layer 1A em FormaSL puro** (zero crates Rust próprios, zero runtime próprio, zero persistência própria; Python restrito exclusivamente a *harnesses* de benchmark e testes baseados em propriedades em `benchmarks/` e `tests/property/`).

---

## Marco Baseline: `v0.3.0` (`5af6763`)

- **Digest selado:** `sha256:27f773bea9e65d852fd9ea2860c412bf4a8d2caa628693ff1285a3a3bea9293c`
- Integração completa da Emenda Normativa 51: 13/13 políticas tipadas (`where $...`), 16 portas `infer` (`Check...`), 16 portas `authorize` (`Authorize...`) autossustentadas (`FSL-GOV-CANDIDATE-V2`), 23 relações `premise_origin : $consequence_only` e fechamento dos achados de auditoria `FP-R01`–`FP-R05` e `CL-05 RESOLVED`.

---

## Marcos Executados (`v0.3.1` → `v0.7.0`)

### 1. `v0.3.1` (`a1b23d7`) — Limpeza de Joins, Escopo de Disputa por Base e Testemunhas de Layer 0 (`CL-06` / `CL-07`)

- **Testemunhas de Layer 0 em [CEILING-LEDGER.md](CEILING-LEDGER.md):**
  - **`CL-06` (crescimento quadrático de gás em equijoins):** reproduzido fora das regras de domínio com contraexemplo mínimo de 1 regra equijoin (`15 N^2 + 47 N` exato entre `N = 10` e `N = 100`), caracterizando o custo quadrático do avaliador bottom-up do Layer 0 sem gambiarras em `.fsl`.
  - **`CL-07` (`transform ... using <Relação>`):** provado por testemunha mínima que `transform` lê apenas o substrato base (`assert claim`) e não aceita `--arg`. Toda a camada de impacto, obrigações e resiliência foi estruturada sobre `rule` / `infer` / `authorize` puros.
- **Limpeza de joins em `rules/basis_evaluation.fsl` e `rules/lifecycle_governance.fsl`:** escopo explícito por `ConsentScopedToOperation`, `OperationProcessesDatum` e `ErasureRequestedForDatum` nas projeções temporais de consentimento e revogação.
- **Refinamento semântico por base:** substituição de `OperationHasAnyBasisDispute` pela granularidade `BasisEpistemicDisputeForOperation(operation, basis)` (impedindo que uma disputa em base secundária derrube base limpa em paralelo), preservando intencionalmente `LgpdOperationHasSensitiveViolation(operation)` no nível da operação para manter o veto anti-*smuggling* do Art. 11. Separação explícita entre `BasisSubstantivelyRefutedForOperation` e `BasisEpistemicConflictForOperation`.

### 2. `v0.4.0` (`89ba127`) — Diagnóstico Situado de Portfólio, Tripartição Booleana e Contrato de Fatos

- **Módulos adicionados:** `forma::privacy::diagnostics::admissibility` (agnóstico) e `forma::privacy::br::lgpd::diagnostics` (`[targets.diagnostics]`).
- **Tripartição mutuamente exclusiva e exaustiva** sobre toda operação declarada `DeclaredProcessingOperation(?op)` usando negação booleana positiva sobre `HasUnconditionalViolation` ($V$) e `HasEpistemicPendency` ($E$):
  1. **Admissível ($A$):** `CoreOperationDiagnosedAdmissible` / `LgpdOperationDiagnosedAdmissible`;
  2. **Substancialmente Impedida ($\neg A \land (V \lor \neg E)$):** `CoreOperationSubstantivelyImpeded` / `LgpdOperationSubstantivelyImpeded` (inclui violação material positiva *ou* mundo fechado sem pendências e sem base sobrevivente);
  3. **Epistemicamente Indeterminada ($\neg A \land \neg V \land E$):** `CoreOperationEpistemicallyIndeterminate` / `LgpdOperationEpistemicallyIndeterminate`.
- **`BasisCandidateDeficiency` situado** sem mascaramento e sem colocar `OUT_OF_GAS` em relações normativas.
- Documentação de shapes de entrada em [FACT-SHAPES.md](FACT-SHAPES.md).

### 3. `v0.5.0` (`0f8e5c0`) — Impacto em Cascata, Obrigações Líquidas, RIPD Não Automático e Art. 18, § 6º

- **Módulos adicionados:** `forma::privacy::impact::erasure`, `forma::privacy::obligations::lifecycle` e `forma::privacy::br::lgpd::obligations` (`[targets.obligations]`), implementados puramente em `rule` / `infer` / `authorize` (`CL-07`).
- **Separação impacto vs. dever líquido:** `ErasureImpactCandidate` e `DownstreamRecipientNotificationCandidate` distinguem alcance informacional em linhagem não mascarada de `ErasureObligationEstablished`, `RetentionObligationEstablished` e `DownstreamNotificationObligationEstablished` (após retenções próprias e `ThirdPartyRightBlockingErasureAdmitted`).
- **LGPD Art. 18, § 6º:** `LgpdArt18Par6CommunicationRequired` com escusas situadas sob `FP-R01` (`$LgpdArt18Par6ProvenImpossibility` e `$LgpdArt18Par6DisproportionateEffort`).
- **LGPD Arts. 10, § 3º e 38 (RIPD não automático):** separação estrita entre `LgpdRipdRiskTriggerDetected`, `LgpdRipdRecommended` e `LgpdRipdRequestedByAuthority`, nunca derivando obrigatoriedade legal automática apenas por gatilho de risco.

### 4. `v0.6.0` (`5ea3223`) — Sensibilidade Emergente, Incompatibilidade Técnica de Eliminação, Cadeia de Operadores e Resiliência

- **Extensões universais em `core/`:** `$ScopeSensitivityClassification` / `ScopeIsSensitivityClassification` (`foundation.fsl`), `EmergentSensitivityAssessed` (`data.fsl`), `ArtifactSelectiveErasureIncompatible` (`lifecycle.fsl`), e `ProcessorInstructionScope` / `SubprocessorEngagedBy` / `SubprocessorAuthorizedByController` (`roles.fsl`).
- **Regras gerais & BR:**
  - `rules::lineage_continuity` admite `AdmittedEmergentSensitivity` alimentando `EffectiveDatumSensitivity` (qualquer tratamento/cruzamento, não apenas IA), e `br::lgpd::obligations` projeta `LgpdArt11Par1EmergentSensitiveOperation` sob o Art. 11, § 1º da LGPD;
  - `rules::lifecycle_governance` modela `SelectiveErasureTechnicallyIncompatible` sem suspender `ErasureRequest` nem legitimar operação ilicitamente;
  - `rules::processor_governance` verifica conformidade de instrução e suboperação autorizada (`ProcessorGovernancePolicy`), enquanto `br::lgpd::obligations` expõe `LgpdProcessorDeFactoControllerExposure` (Art. 42, § 1º, I);
  - `resilience::dependencies` e `br::lgpd::resilience` (`[targets.resilience]`) diagnosticam ponto único de falha normativa (`HasSingleEstablishedBasis` via desigualdade R2 nativa `where ?b1 != ?b2`, `DependsSolelyOnConsent`, `DependsSolelyOnAdequacy*`) sem migração oportunista de base e sem scores numéricos arbitrários.

### 5. `v0.7.0` — Perfil Par `eu::gdpr`, Testes por Propriedades, Benchmark e Selo Integrado

- **Perfil jurisdicional par `forma::privacy::eu::gdpr::*` (`[targets.eu]`):**
  - `eu::gdpr::sources`: metadados de 6 coordenadas do GDPR (Regulamento (UE) 2016/679) e da Decisão de Execução (UE) 2026/179 (adequação UE → Brasil);
  - `eu::gdpr::legal_bases`: Arts. 6º(1)(a)–(f), Art. 9º (base do Art. 6º + exceção do Art. 9º(2) sobre sensibilidade direta ou emergente) e Art. 8º (consentimento parental para crianças);
  - `eu::gdpr::rights_transfers_dpia`: Art. 17(3), Art. 19, Art. 28, Art. 35 (DPIA estatutário obrigatório contrastando com o RIPD não automático da LGPD) e Capítulo V (Arts. 44–49, inclusive transferência bilateral UE → Brasil via `EuDecision2026_179Instrument` + simulação contrafactual de suspensão).
  - **Critério falseável de independência do núcleo:** `git diff 5ea3223..HEAD -- sources/forma/privacy/core/` igual a **`0` linhas**, comprovando que o núcleo universal construído até a `v0.6.0` acomodou o perfil europeu sem qualquer alteração estrutural em `core/`.
- **Verificação por propriedades (`tests/property/verify_invariants.py`):** 5 invariantes de segurança testadas em grafos aleatorizados (100 ensaios reproduzíveis via `--seed`).
- **Benchmark estendido (`v0.7.0`):** Parte A (escala por operações), Parte B (escala por profundidade de linhagem) e Parte C (tripartição diagnóstica de portfólio em `[targets.diagnostics]`).

### 6. `v0.7.1` — Hardening de Red Team (`V7-01` a `V7-06`)

- **`V7-01` (`AuthorityCompetentForTarget` positivo + propagação de `TargetEffectiveParty`):** propaga controlador de operações e linhagens para `PersonalDatum` e `ErasureRequest` e exige competência positiva (`AuthorityCompetentForTarget`) em fechamentos, anonimização, reidentificação, sensibilidade emergente, incompatibilidade seletiva e eliminação/obrigações — bloqueando ataques cross-organization e falhando fechado para dados/pedidos órfãos não supervisionados.
- **`V7-02` (fechamento universal em transferências):** exige `$UniverseTransferConditions` também em CPCs/SCCs, BCRs/NCGs, cláusulas específicas e consentimento específico (LGPD/ANPD e GDPR).
- **`V7-03` (GDPR Art. 9(2)(a) multi-titular):** exige cobertura universal de todos os titulares com dados especiais da operação (`naf GdprOperationHasUncoveredSpecialSubjectForExplicitConsent`).
- **`V7-04` (cadeia de operadores integrada):** remove `OperationCoreClosuresValid` de `DetectProcessorInstructionDeviation` (expondo desvios e Art. 42, § 1º, I mesmo sob mundo aberto) e conecta `OperationHasProcessorGovernanceViolation` às portas principais e diagnósticos.
- **`V7-05` (multi-menor e Decisão UE 2026/179):** escopa outcomes de melhor interesse por `(operation, subject)` evitando colisão multi-menor em `br::lgpd::diagnostics`; atualiza Decisão (UE) 2026/179 com publicação JOUE `2026-01-28`, exclusões do Art. 4º, III da LGPD e todas as 10 alíneas (a)–(j) do GDPR Art. 9(2).
- **`V7-06` (`CL-08`):** confirma `ROADMAP.md` em UTF-8 válido e registra em [CEILING-LEDGER.md](CEILING-LEDGER.md) (`CL-08`) o custo fixo de carregamento/verificação dos 30 módulos por invocação CLI.

### 7. `v0.8.0` — Perfis Pares China PIPL (`cn::pipl`) e EUA Califórnia CCPA/CPRA (`us::ca::ccpa`)

- **Critério empírico de universalidade do núcleo:** `git diff 407a4fa -- sources/forma/privacy/core/ sources/forma/privacy/rules/` = **`0` linhas**, comprovando que ambos os novos perfis (inclusive um regime *opt-out* sem base jurídica europeia) se apoiam inteiramente sobre `core/`, `rules/`, `impact/` e `obligations/`.
- **Perfil `forma::privacy::cn::pipl::*` (`[targets.cn]`):**
  - `cn::pipl::sources`: metadados de 6 coordenadas da PIPL (2021) + atos CAC/SAMR (`2022`, `2023`, `2024`, `2025` Auditoria de Conformidade e `2025/2026` Certificação Cross-Border).
  - `cn::pipl::legal_bases`: Art. 13(1)–(7) sem Legítimo Interesse, salvaguardas obrigatórias do Art. 28, consentimento separado universal por finalidade (`PiplTriggerIsArt*`) em SPI/partilha/divulgação pública quando baseado em consentimento (Arts. 23, 25, 29), menores `< 14` (Art. 31) e operador Art. 21.
  - `cn::pipl::rights_transfers_pipia`: Art. 47 (restrição armazenamento/segurança), Art. 55 PIPIA obrigatório alimentando `ImpactAssessmentLegallyRequired`, auditoria bienal CAC 2025 (`>10M` ou requisição) e transferências Cap. III sob `$UniverseTransferConditions` com escalação para CIIO/dados importantes/limiar e Art. 39.
- **Perfil `forma::privacy::us::ca::ccpa::*` (`[targets.us_ca]`):**
  - `us::ca::ccpa::sources`: metadados da CCPA (2018), CPRA (2020), ajuste CPI CPPA 2025 (`$26.625M`) e Regulamentos CPPA OAL `2025-09-23` (vigentes `2026-01-01`).
  - `us::ca::ccpa::governance`: *Covered Business* (§ 1798.140(d)), *Notice at Collection*, opt-out de *Sale/Sharing* & GPC (11 CCR § 7025) ortogonal ao *Right to Limit SPI* (§ 1798.121 & § 7027(m)), opt-in de menores `< 13` vs. `13–15` (§ 1798.120(c)), ADMT significativo e admissibilidade *notice-and-choice* sem exigir base legal europeia.
  - `us::ca::ccpa::rights_assessments`: *Service Provider/Contractor* (§ 1798.100(d)), eliminação § 1798.105(c)–(d) e *Risk Assessments* obrigatórios alimentando `ImpactAssessmentLegallyRequired`.
- **Verificação:** `30` casos em `adv_cn_pipl`, `32` casos em `adv_us_ca_ccpa`, extensão do `tests/property/verify_invariants.py` (`100/100`), selo `sha256:c7d91907784d5f702f4f5c7e15fd92ee005ad1a40feba34b63bc2f5b37e38339` e benchmark `results_v0.8.0.json` com sobrecarga zero em gás nos testes LGPD.

### 8. `v0.8.1` — Hardening de Red Team em PIPL e CCPA (`V8-01` a `V8-05`)

- **Critério empírico preservado:** `git diff 407a4fa -- sources/forma/privacy/core/ sources/forma/privacy/rules/` continua igual a **`0` linhas** (total de `36` módulos, **`581` relações** únicas e **`0` duplicatas**).
- **`V8-01` (fechamento temporal na CCPA):** `DeriveCcpaOperationAdmissible` passa a exigir positivamente `OperationEvaluationTime` e `ValidWorldClosure` em `$UniverseOperationEvalTimes`, eliminando o bypass em que a omissão de instante ou fechamento suprimia `OptOutActiveAtEval` e `SpiLimitActiveAtEval`.
- **`V8-02` (vinculação estrita de timestamp, multi-finalidade, revogação, guardas de base e veto `< 13` na CCPA):** `CcpaOptInValidAtEval`, opt-in de menores (`< 13` parental, `13–15` próprio/parental) e `CcpaSpiConsentValidAtEval` vinculam o instante ao `ConsentEffectiveGrant` (impedindo lavagem de timestamp retroativo), exigem cobertura universal por finalidade declarada ou não permitida (`CcpaOptInMissingPurpose`, `CcpaMinorUnder13OptInMissingPurpose`, `CcpaMinor13To15OptInMissingPurpose`, `CcpaSpiConsentMissingUnpermittedPurpose`), bloqueiam auto-override por menores `< 13` em opt-out/GPC e aplicam as 4 guardas negativas (`BasisInvalidated`, `BasisInapplicableForOperation`, `BasisEpistemicDisputeForOperation`, `BasisProhibitedForOperation`).
- **`V8-03` (PIPL Art. 31 multi-finalidade e Art. 26 imagem em local público):** `SatisfyPiplMinorParentalConsent` passa a exigir cobertura parental universal de todas as finalidades (`PiplMinorParentalConsentCoversPurpose` + `naf PiplMinorMissingParentalConsentForPurpose`), e `PiplPublicVenueImageNonSafetyUse` / `PiplTriggerIsArt26PublicImage` passam a exigir consentimento separado do Art. 26 sob Art. 13(1).
- **`V8-04` (`FP-R01` expiração temporal contra instante da operação/transferência):** adiciona checagem `AssessmentValidityInterval` e `AuthorityCompetenceInterval` frente a `OperationEvaluationTime` / `TransferOccurredAt` sobre `CcpaNoticeAtCollectionClaimed`, `CcpaAdmtOptOutExceptionClaimed`, `PiplSensitiveSafeguardsClaimed`, `PiplMinorRulesClaimed` e `PiplCrossBorderExemptionClaimed`.
- **`V8-05` (gatilhos do Art. 55(3), dado de menor `< 14` na transferência e revogação de mecanismo na PIPL):** `ProcessorInstructedBy`, `PiplThirdPartyHandlerSharing` e `PiplPublicDisclosureOperation` auto-derivam `PiplPipiaLegallyRequired`; `DeriveTransferSensitiveFromMinorDatum` bloqueia a isenção `< 100k` não-sensível quando `TransferOfDatum` transporta dado de menor `< 14`; `PiplTransferMechanismRevokedOrExpired` revoga mecanismos do Cap. III; e CAC 2024 Art. 9 passa a registrar `$review_cn_cac_cbdf_sec_assess_3_years` (`$dur_3_years`).
- **Verificação:** `36` novos casos na suíte dedicada `adv_v081_hardening` (`486/486` casos nativos em `root`, `tests/witness`, `examples` e `tests/adversarial`), `5/5` invariantes / `100/100` ensaios aleatorizados em `tests/property/verify_invariants.py` e selo `sha256:816bca6cca2c15747171a6e9436721657b0568cb87455f752ceaad478ad9c4d2`.

---

## Fases 1–4 (`v0.9.0` → `v1.0.0`)

### 9. `v0.9.0` (`67e6934`) — Paridade de Diagnósticos Situados & Resiliência Estrutural

- **Escopo entregue:** paridade completa de `[targets.diagnostics]` e `[targets.resilience]` para `eu::gdpr`, `cn::pipl` e `us::ca::ccpa` (`6` novos módulos), garantindo tripartição booleana mutuamente exclusiva e exaustiva (`Admissible / SubstantivelyImpeded / EpistemicallyIndeterminate`, `0` sobreposições / `0` órfãos) e dependências de ponto único (`DependsSolelyOnConsent`, `DependsSolelyOnAdequacy*`, `DependsSolelyOnOptIn` / `Exemption`).
- **Verificação:** `541/541` casos nativos (`+55` em `adv_v090_diagnostics_resilience_parity`), `5/5` invariantes (`100/100`), `671` relações únicas, selo `sha256:15220cd9292cb8bd8bc34143752f337af21ae82676e465bd0cf6e27f79718465`.

### 10. `v0.9.1` (`80ba0fa`) — Exemplos Executáveis Multi-Jurisdição (`p08`–`p10` & Fixture Global)

- **Escopo entregue:** exemplos executáveis pares `p08_eu_gdpr_governance`, `p09_cn_pipl_governance`, `p10_us_ca_ccpa_optout` e `fixture_global_multijurisdiction` (plataforma SaaS global de telemetria & IA avaliada simultaneamente contra `br::lgpd`, `eu::gdpr`, `cn::pipl` e `us::ca::ccpa`).
- **Verificação:** `624/624` casos nativos (`198` apenas em `examples/`), `5/5` invariantes, selo `sha256:87572ac6925c227841307f07b110df369f2a03cecb0b74adb73706db69663b84`.

### 11. `v0.9.2` (`9588fe9`) — Reino Unido (`uk::gdpr` / DUAA 2025) e Japão (`jp::appi`)

- **Perfil `forma::privacy::uk::gdpr::*` (`[targets.uk]`):** `sources`, `legal_bases`, `rights_transfers_dpia`, `diagnostics`, `resilience` cobrindo Art. 6(1)(ea) RLI (Anexo 1 sem LIA) vs. Art. 6(1)(f) LIA, DUAA Arts. 22A–22D ADM (veto Art. 22B(4) a ADM sob RLI e salvaguardas Art. 22C), Art. 8 `< 13` e transferências DUAA Sch. 7 IDTA+TRA sob `$UniverseTransferConditions`.
- **Perfil `forma::privacy::jp::appi::*` (`[targets.jp]`):** `sources`, `legal_bases`/`governance`, `transfers_breach`, `diagnostics`, `resilience` cobrindo modelo de aviso de finalidade do Art. 21 (sem base legal europeia), Art. 20(2) dados especiais com cobertura universal de titulares, Art. 27(2) proibição de opt-out em dados especiais, Art. 41 pseudoanonimização, Art. 28 fluxos transfronteiriços e Art. 26 notificação de incidentes.
- **Verificação:** `52` módulos, `887` relações únicas, `688/688` casos (`+33` em `adv_uk_gdpr_duaa`, `+31` em `adv_jp_appi`), `0` alterações em `core/` e `rules/`, selo `sha256:726d4e51080485780fc3330efbe78aaafe7f2638d672e2ea46ba42e57ae4024a`.

### 12. `v0.9.3` (`011f136`) — Índia (`ind::dpdp`), Canadá (`ca::pipeda`) e Quebec (`ca::qc::law25`)

- **Convenção léxica documentada (`CL-09`):** adotado código ISO-3166-1 alfa-3 **`ind`** (`forma::privacy::ind::dpdp::*`) porque o lexer do FormaSL reserva `in` como palavra-chave.
- **Perfil `forma::privacy::ind::dpdp::*` (`[targets.ind_dpdp]`):** DPDP Act 2023 + DPDP Rules 2025 (`5` módulos) cobrindo Sec. 5 aviso + Sec. 6 consentimento via Consent Managers registrados, rejeição estrita de Legítimo Interesse, Sec. 7(i) salvaguarda trabalhista e veto a objeção voluntária na Sec. 7(a), Sec. 9 (`< 18` VPC + proibição de rastreamento/anúncios comportamentais), Sec. 10 SDF (DPO local + auditor independente + DPIA obrigatório), Sec. 16 lista negativa de transferências e Sec. 8(6) notificação universal de incidentes.
- **Perfis canadenses (`ca::pipeda` & `ca::qc::law25`):** PIPEDA (`4` módulos: Sec. 5(3) finalidade apropriada bloqueando mesmo consentimento expresso, expresso em sensíveis vs. implícito, transferência sob nível comparável e RROSH Sec. 10.1) e Quebec Law 25 (`5` módulos: Sec. 14 consentimento separado expresso/manifesto, `< 14` parental, Sec. 9.1 *privacy by default*, Sec. 8.1 *opt-in* de rastreamento/perfilamento, Sec. 12.1 ADM, Sec. 3.3/17 PIA + acordo escrito out-of-Quebec e Sec. 3.5 lesão grave).
- **Verificação:** `66` módulos, `1.110` relações únicas, `754/754` casos (`+29` em `adv_in_dpdp`, `+37` em `adv_ca_pipeda_qc_law25`), selo `sha256:4dd19bea279a289ded3dcca88ec2d729a7803b74f436ba8196fea5fc31994b3c`.

### 13. `v0.9.4` (`d0e4d18`) — Extensão Setorial Brasileira **ECA Digital** & Red-Team 6 Regimes

- **Perfil `forma::privacy::br::eca_digital::*` (`[targets.br_eca_digital]`):** `4` módulos compondo diretamente sobre `br::lgpd::legal_bases::LgpdOperationAdmissible` para formalizar a **Lei nº 15.211/2025** e o **Decreto nº 12.880/2026** (veto a autodeclaração simples, regra em 2 camadas de aferição etária com proibição de sinal excessivo de OS/app store e verificação própria obrigatória para conteúdo estritamente proibido 18+, configurações padrão de alta privacidade, proibição absoluta de perfilamento comportamental, anúncios direcionados e dark patterns/loot boxes a `< 18`, e gatilho algorítmico alimentando `ImpactAssessmentLegallyRequired`).
- **Suítes adicionadas:** `adv_br_eca_digital` (`32` casos) e `adv_v094_phase3_redteam` (`29` casos cobrindo spoofing cross-org `FP-R01`, anti-reutilização de avaliações `AmbiguousReused*` e divergência normativa simultânea em 6 regimes sobre um mesmo titular adolescente).
- **Verificação:** `70` módulos, `1.169` relações únicas (`0` duplicatas), `815/815` casos, `0` alterações em `core/` e `rules/`, selo `sha256:73e0fd60db78ae23abfa91a07cc5a566dab09b47323e28421d5852c010bc400e`.

### 14. `v1.0.0` — Release Readiness, Licença Formal e Consolidação Empírica

- **Licenciamento:** arquivo formal `LICENSE` adicionado sob **Apache-2.0**.
- **Escalabilidade e inventário consolidados:** **`70` módulos**, **`1.169` relações únicas** (`0` duplicatas), **`297` relações `premise_origin : $consequence_only`**, **`62` políticas tipadas**, **`163` portas `Check...`** e **`69` portas `Authorize...`** autossustentadas (`FSL-GOV-CANDIDATE-V2`), **`815/815` casos** nativos, **`5/5` invariantes** (`100/100` ensaios) e benchmark atualizado em [results_v1.0.0.json](../benchmarks/scalability/results_v1.0.0.json) mantendo consumo de gás idêntico bit-a-bit à `v0.7.1`/`v0.8.0`.
- **Reconciliação integral da documentação:** `README.md`, `ROADMAP.md`, `COVERAGE-MATRIX.md`, `SEMANTIC-CONTRACT.md`, `FACT-SHAPES.md` e `CEILING-LEDGER.md` (`CL-08` atualizado e registro `CL-09`).
