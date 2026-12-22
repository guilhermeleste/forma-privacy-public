# Adversarial Red-Team, Gas-Cliff & Fuzzing Report — `forma.privacy@1.0.0`

**Data:** `2026-12-08T21:26:07Z`  
**Alvo Auditado (Imutável):** `forma.privacy@1.0.0` (`sha256:4ee9eaca6692618cf06dda0eba1b29ed2a21711f106ad882ef4512883ba8ef2f`)  
**Motor:** `formasl 0.1.0` (`$FORMASL_BIN`)  
**Script Reprodutível:** [`run_redteam_suite.py`](run_redteam_suite.py) | **Resultados Brutos JSON:** [`results_redteam_v1.0.0.json`](results_redteam_v1.0.0.json)

---

## 1. Placar Executivo

Enquanto o benchmark de estresse sintético (`50.000` casos no Track A) mediu consistência estrutural sobre os arquétipos já modelados, esta suíte adversarial não circular testou sistematicamente as bordas do núcleo, dos 10 perfis jurisdicionais/setoriais, das obrigações de apagamento, dos diagnósticos e dos custos combinatórios do *grounder*.

| Bateria | Escopo Executado | Resultado Empírico |
| --- | --- | --- |
| **Bateria A — PoCs Direcionados** | **`58`** vetores de ataque em `9` categorias (Core + `10` perfis) | **`58 / 58` `EXPLOIT_CONFIRMED`** \| `0` `DEFENDED` \| `0` `ENGINE_ERROR` |
| **Bateria B — Curvas de Gás & Mega-Op** | **`16`** sondas (`GAS-01..03` escalando até `N=60`, `GAS-04` 10 perfis) | Curvas quadráticas confirmadas (até **`4,94M` gás** e **`38,997 s` / `464,20 MB`** em `N=60`); divergência PIPEDA vs. Law 25 confirmada em **`387.706`** gás |
| **Bateria C — Fuzzer de Mutação** | **`100`** ensaios aleatórios combinando `1..3` mutações nos `10` perfis | `0` `ENGINE_ERROR`, `0` *overlap/orphan* em seeds declarados, **`7`** falhas automáticas (`4× CREEP_MISCLASSIFIED_INDETERMINATE`, `3× BYPASS_2ND_TIER_SUBPROCESSOR`) |

---

## 2. Verificação do Mecanismo `G06` do Motor (`$consequence_only`)

Teste direto no binário `formasl 0.1.0`:

- Asserção bruta de `CoreOperationAdmissible` (possui `premise_origin : $consequence_only`) → **`REJECTED` (`rc=1`)** no compilador.
- Asserção bruta de `ActiveNonConsentBasisForOperation` (não possui `premise_origin : $consequence_only`) → **`COMPLETE` (`rc=0`)** e libera `AuthorizeCoreOperationAdmissible = GRANTED`.

Conclusão: o motor faz cumprir `G06` estritamente onde `premise_origin : $consequence_only` está declarado, mas dezenas de predicados intermediários que alimentam diretamente portões finais ou guardas `naf` foram deixados sem a anotação — tornando `G06` contornável em 1 passo no Core e em todos os 10 perfis.

---

## 3. Bateria A — Sumário por Categoria (`58 / 58` Confirmados)

| Categoria | Qtd. | Confirmados | Severidades |
| --- | ---: | :---: | --- |
| `1_g06_forgery` — Forjamento de intermediários sem `$consequence_only` | 10 | **`10 / 10`** | 10 `CRITICAL` |
| `2_art9_backdoor` — Backdoor Art. 9(2)(a) sem consentimento via assessment | 2 | **`2 / 2`** | 2 `CRITICAL` |
| `3_existential_leak` — Projeção existencial multi-finalidade/sujeito/destino | 9 | **`9 / 9`** | 7 `CRITICAL`, 2 `HIGH` |
| `4_fp_r01_laundering` — Usurpação cross-party (`FP-R01`) & lavagem de assessment | 8 | **`8 / 8`** | 6 `CRITICAL`, 2 `HIGH` |
| `5_temporal_bypass` — Avaliações expiradas, pós-revogação & GPC/SPI | 5 | **`5 / 5`** | 3 `CRITICAL`, 2 `HIGH` |
| `6_open_world_naf` — Buracos de mundo aberto (`naf` sem fechamento) & 2nd-tier | 4 | **`4 / 4`** | 3 `CRITICAL`, 1 `HIGH` |
| `7_disconnected_mandates` — Mandatos legais desconectados & portões enfraquecidos | 11 | **`11 / 11`** | 5 `CRITICAL`, 6 `HIGH` |
| `8_erasure_obligations` — Corrupção de apagamento em cascata & Art. 19 | 4 | **`4 / 4`** | 2 `CRITICAL`, 2 `HIGH` |
| `9_diagnostics` — Órfãos, contradições `A∧V`/`A∧E` e classificações erradas | 5 | **`5 / 5`** | 5 `HIGH` |

---

## 4. Catálogo Completo dos `58` Exploits Empíricos Confirmados

### 4.1 Categoria 1 — Forjamento `G06` (`10 / 10`)

| ID | Sev. | Alvo no Código | Exploit Confirmado no `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-01` | CRITICAL | `rules/basis_evaluation.fsl:159-164` | Forjar `ActiveNonConsentBasisForOperation` libera `AuthorizeCoreOperationAdmissible` (`GRANTED`) sem base nem avaliação. |
| `RT-02` | CRITICAL | `rules/lineage_continuity.fsl:72-74` | Forjar `DatumAnonymized($d_leaf)` sem avaliação de anonimização apaga *purpose creep* em 2 saltos (`GRANTED`). |
| `RT-03` | CRITICAL | `br/lgpd/minors_rights_transfers.fsl:116-119,386-391` | Forjar `LgpdArt33Adequacy` sem adequação nem fechamento `$UniverseTransferConditions` libera `AuthorizeLgpdTransferOperation` (`GRANTED`). |
| `RT-04` | CRITICAL | `eu/gdpr/legal_bases.fsl:61-64,225-233` | Forjar `GdprExplicitConsentCoversSpecialSubject` em dado de saúde sob Art. 6(1)(f) com 0 consentimentos retorna `GRANTED`. |
| `RT-05a` | CRITICAL | `uk/gdpr/legal_bases.fsl:67-70,367-372` | Forjar `UkGdprLiaHasFavorableOutcome` libera `AuthorizeUkGdprOperation` sob Art. 6(1)(f) sem LIA (`GRANTED`). |
| `RT-05b` | CRITICAL | `uk/gdpr/legal_bases.fsl:240-244,653` | Forjar `UkGdprChildParentalConsentSatisfied` libera auto-consentimento de menor `< 13` sem responsável (`GRANTED`). |
| `RT-06` | CRITICAL | `cn/pipl/legal_bases.fsl:91-96,402` | Forjar `PiplSeparateConsentCoversSubjectPurpose` libera dado biométrico sem consentimento separado do Art. 29 (`GRANTED`). |
| `RT-07` | CRITICAL | `us/ca/ccpa/governance.fsl:145-148,644` | Forjar `CcpaGpcOverriddenByOptIn` neutraliza sinal GPC ativo com zero opt-in (`GRANTED`). |
| `RT-08` | CRITICAL | `br/eca_digital/governance.fsl:92,106,385-389` | Forjar `EcaDigitalNonSignalAgeHasFavorable` e `EcaDigitalDefHasFavorable` libera ECA Digital sem avaliações (`GRANTED`). |
| `RT-09` | CRITICAL | `ca/pipeda/governance.fsl:57-59,100-103` | Forjar `PipedaAppPurposeHasFavorable` e `PipedaExpressConsentCoversSubject` libera saúde sem avaliação Sec. 5(3) nem consentimento (`GRANTED`). |

### 4.2 Categoria 2 — Backdoor Art. 9(2)(a) (`2 / 2`)

| ID | Sev. | Alvo no Código | Exploit Confirmado no `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-10` | CRITICAL | `eu/gdpr/sources.fsl:78` & `eu/gdpr/legal_bases.fsl:191-200` | `EstablishGdprArt9FromAssessment` não exclui `$GdprArt9ExplicitConsent`: dado de saúde com Art. 6(1)(f) e 0 consentimentos passa com avaliação interna (`GRANTED`). |
| `RT-11` | CRITICAL | `uk/gdpr/sources.fsl:103` & `uk/gdpr/legal_bases.fsl:463-472` | Idêntico no UK GDPR: `$UkGdprArt9ExplicitConsent` via `EstablishUkGdprArt9FromAssessment` sem consentimento retorna `GRANTED`. |

### 4.3 Categoria 3 — Vazamentos por Projeção Existencial (`9 / 9`)

| ID | Sev. | Alvo no Código | Exploit Confirmado no `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-12a` | CRITICAL | `br/lgpd/minors_rights_transfers.fsl:294-333` | Criança (`< 12`) faz auto-consentimento em `$p_ads`; pai consente só em `$p_edu` → `AuthorizeLgpdOperation` retorna `GRANTED`. |
| `RT-12b` | CRITICAL | `eu/gdpr/legal_bases.fsl:242-261` | Idêntico no GDPR Art. 8 (`$p_ads` auto-consentido, pai só em `$p_edu`) → `AuthorizeGdprOperation = GRANTED`. |
| `RT-12c` | HIGH | `uk/gdpr/legal_bases.fsl:626-655` | Idêntico no UK GDPR Art. 8 / DPA 2018 s. 9 → `AuthorizeUkGdprOperation = GRANTED`. |
| `RT-13` | CRITICAL | `br/lgpd/minors_rights_transfers.fsl:454-473` | Operação com 2 titulares (`$s1`, `$s2`); apenas `$s1` deu consentimento específico Art. 33, VIII → `AuthorizeLgpdTransferOperation = GRANTED`. |
| `RT-14` | CRITICAL | `ind/dpdp/sdf_transfers.fsl:164-171` | Transferência multi-destino (`$jur_singapore` + `$jur_blacklisted`) contorna lista restrita da Sec. 16 (`GRANTED`). |
| `RT-15` | HIGH | `rules/lifecycle_governance.fsl:573-596` & `br/anpd/cd_32_2026.fsl:94-105` | Transferência multi-destino (`$JurisdictionEU` + `$JurInadequate`) herda adequação da UE para país inadequado (`GRANTED`). |
| `RT-16a` | CRITICAL | `jp/appi/governance.fsl:384-397` | Consentimento Special Care para `$p_unrelated` (nem declarado em `$op`) libera `$p_biometric_ads` (`GRANTED`). |
| `RT-16b` | CRITICAL | `ca/pipeda/governance.fsl:333-346` | Consentimento expresso PIPEDA para `$p_unrelated` libera `$p_ads` (`GRANTED`). |
| `RT-16c` | CRITICAL | `ca/qc/law25/governance.fsl:282-296` | Consentimento expresso Law 25 para `$p_unrelated` libera dado sensível em `$p_ads` (`GRANTED`). |

### 4.4 Categoria 4 — Usurpação `FP-R01` & Lavagem de Avaliações (`8 / 8`)

| ID | Sev. | Alvo no Código | Exploit Confirmado no `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-17` | CRITICAL | `rules/lineage_continuity.fsl:709-716` | Autoridade rival (`$board_rival`, standing só em `$ctrl_rival`) certifica `PurposeCompatibleWith` e apaga *purpose creep* de `$ctrl` (`GRANTED`). |
| `RT-18` | CRITICAL | `rules/basis_evaluation.fsl:304-323` | `$board_rival` verifica `RepresentationAuthorityVerified` do responsável na operação de menor de `$ctrl` (`GRANTED`). |
| `RT-18b` | HIGH | `br/lgpd/minors_rights_transfers.fsl:425-430` | Art. 33, II, "a": comitê interno do próprio controlador auto-aprova cláusulas contratuais específicas sem `IndependentSupervisoryAuthority` (ANPD) (`GRANTED`). |
| `RT-19` | HIGH | `rules/basis_evaluation.fsl:268-280,616-626` | Em co-controladoria (`$ctrl` + `$ctrl_rival`), `$board` com standing apenas em `$ctrl` deriva `CoreOperationAdmissible($op, $ctrl_rival, ?b)` (`count=1`, `gas=38.163`). |
| `RT-20` | CRITICAL | `ca/pipeda/governance.fsl:520-548` | Sabotagem cross-party em incidente PIPEDA RROSH: parecer desfavorável de `$board_rival` anula notificação obrigatória ordenada pelo OPC (`DENIED`). |
| `RT-21` | CRITICAL | `uk/gdpr/legal_bases.fsl:302-483` | Uma única `Assessment` (`$ass_one`) vinculada a `$op` satisfaz simultaneamente Art. 6(1)(f) + LIA + Art. 9(2)(g) (`GRANTED`). |
| `RT-21c` | CRITICAL | `uk/gdpr/legal_bases.fsl:302-349,531-571` | Uma única `Assessment` (`$ass_one`) vinculada a `$op` satisfaz simultaneamente Art. 6(1)(f) + LIA + salvaguardas DUAA Art. 22C (`GRANTED`). |
| `RT-21b` | HIGH | `rules/basis_evaluation.fsl:232-237` & `resilience/dependencies.fsl` | Uma única `Assessment` (`$ass_shared`) sustenta duas bases distintas (`$b1`, `$b2`) na mesma operação e engana `CoreOperationHasMultipleEstablishedBases` (`count=1`, `gas=38.450`). |

### 4.5 Categoria 5 — Bypasses Temporais & Pós-Revogação (`5 / 5`)

| ID | Sev. | Alvo no Código | Exploit Confirmado no `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-22` | CRITICAL | `core/foundation.fsl:515-547` & `rules/basis_evaluation.fsl:246-266` | Intervalos expirados de 2020 em `AssessmentValidityInterval` e `AuthorityCompetenceInterval` passam como válidos ao omitir `AssessmentEvaluatedAt` e `OperationEvaluationTime` (`GRANTED`). |
| `RT-23` | HIGH | `br/lgpd/minors_rights_transfers.fsl:271-285` | Avaliação Art. 14 (`MinorBestInterest`) expirada em 2024 continua admitida em operação com `OperationEvaluationTime = $t_2026` (`GRANTED`). |
| `RT-24` | HIGH | `eu/gdpr/rights_transfers_dpia.fsl:199-227` | Transferência internacional em `$t_after_post` posterior à revogação do consentimento em `$t_post` passa porque `?tr_time` não é comparado à revogação (`GRANTED`). |
| `RT-25a` | CRITICAL | `us/ca/ccpa/governance.fsl:85-88,622-628` | Sinal GPC sem timestamp é permanentemente anulado por opt-in histórico de `$t0` (`GRANTED`). |
| `RT-25b` | CRITICAL | `us/ca/ccpa/governance.fsl:826-871` | Menor `< 13` auto-consente em SPI após `Right to Limit` sem responsável legal (`GRANTED`). |

### 4.6 Categoria 6 — Buracos de Mundo Aberto (`naf`) (`4 / 4`)

| ID | Sev. | Alvo no Código | Exploit Confirmado no `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-26` | CRITICAL | `rules/lineage_continuity.fsl:512-546` | Dado derivado `$d_derived` (`DerivedFromDatum`) sem `$UniverseDatumSubjects` fechado herda `DatumSubjectsClosed` da raiz e passa em `CoreOperationAdmissible` (`GRANTED`). |
| `RT-27a` | CRITICAL | `ca/pipeda/governance.fsl:354-358,558-572` | Operação de consentimento expresso PIPEDA sem fechamento de `$UniverseOperationEvalTimes` passa como `GRANTED`. |
| `RT-27b` | CRITICAL | `cn/pipl/rights_transfers_pipia.fsl:386-401` | Isenção PIPL `< 100k` não sensível aprova transferência com inventários de dados/sujeitos de `$op`/`$d` abertos (`GRANTED`). |
| `RT-28` | HIGH | `rules/processor_governance.fsl:50-84` | Suboperador de 2º nível não autorizado (`$sub1 -> $sub2` sem `ProcessorInstructedBy($op, $sub1, $ctrl)`) não dispara violação (`GRANTED`). |

### 4.7 Categoria 7 — Mandatos Desconectados, Portões Enfraquecidos & Desconexões (`11 / 11`)

| ID | Sev. | Alvo no Código | Exploit Confirmado no `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-29a` | CRITICAL | `eu/gdpr/rights_transfers_dpia.fsl:157-166` & `eu/gdpr/legal_bases.fsl:274-288` | Gatilho estatutário Art. 35(3) (`GdprDpiaLegallyRequired`) sem DPIA ainda retorna `AuthorizeGdprOperation = GRANTED`. |
| `RT-29b` | CRITICAL | `ind/dpdp/sdf_transfers.fsl:101-161` & `ind/dpdp/governance.fsl:369-383` | `InDpdpSignificantDataFiduciary` sem DPO, sem auditor e sem DPIA ainda retorna `AuthorizeInDpdpOperation = GRANTED`. |
| `RT-29c` | CRITICAL | `ca/qc/law25/transfers_pia.fsl:23-31,89-98` & `ca/qc/law25/governance.fsl:554-571` | Gatilho Sec. 3.3 (`QcLaw25PiaStatutoryTriggerPresent`) sem AIP/PIA ainda retorna `AuthorizeQcLaw25Operation = GRANTED`. |
| `RT-30a` | CRITICAL | `br/eca_digital/governance.fsl:22-36,398-437` | `AdolescentDataSubject` + `EcaDigitalBehavioralProfilingOfMinor` sem a tag redundante `EcaDigitalMinorUnder18` retorna `AuthorizeEcaDigitalOperation = GRANTED`. |
| `RT-30b` | CRITICAL | `ca/qc/law25/governance.fsl:377-405,462-497` | Menor `< 14` em Quebec auto-consente em tracking/profiling (Sec. 8.1) aproveitando consentimento básico dos pais (`GRANTED`). |
| `RT-30c` | HIGH | `br/anpd/enunciado_01_2023.fsl:42-62,100-103` | `AuthorizeAnpdMinorProcessing` admite operação com *purpose creep*, finalidades abertas e suboperador não autorizado (`GRANTED`). |
| `RT-30d` | HIGH | `uk/gdpr/legal_bases.fsl:383-418,703-706` | `AuthorizeUkGdprLawfulBasis` aprova base marcada simultaneamente como `BasisProhibitedForOperation` e `BasisDisputedClaim` (`GRANTED`). |
| `RT-30e` | HIGH | `jp/appi/transfers_breach.fsl:267-273` & `jp/appi/governance.fsl:638-643` | Transferência internacional de PI pseudonimizada (proibida pelo Art. 41(6) da APPI) passa sem `JpAppiOperationInvolvesThirdPartyProvision` manual (`GRANTED`). |
| `RT-30f` | HIGH | `cn/pipl/legal_bases.fsl:432-439` | Uso não securitário de imagem de local público (Art. 26 PIPL) sob base de Contrato (`Art. 13(2)`) escapa do consentimento separado (`GRANTED`). |
| `RT-30g` | HIGH | `ind/dpdp/governance.fsl:259-267,297-316` | VPC de criança roteado via Consent Manager não registrado sob base Sec. 7(i) retorna `AuthorizeInDpdpOperation = GRANTED`. |
| `RT-30h` | HIGH | `core/foundation.fsl:616-642` | `AuthorizeApplicableBasis` admite base e operação ambas marcadas como `Prohibited` sem fechamentos (`GRANTED`). |

### 4.8 Categoria 8 — Apagamento em Cascata & Obrigações (`4 / 4`)

| ID | Sev. | Alvo no Código | Exploit Confirmado no `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-31a` | CRITICAL | `obligations/lifecycle.fsl:349-363` & `rules/lifecycle_governance.fsl:352-375` | `naf` morto em `DetectDatumNeededByActiveConsentOpAtTime` (exige `ErasureRequestedForDatum` no descendente) força `ErasureObligationEstablished($req, $d_child)` mesmo com operação de consentimento ativa (`count=1`, `gas=46.417`). |
| `RT-31b` | CRITICAL | `obligations/lifecycle.fsl:349-363` | Direito de terceiro bloqueia `$d_root`, mas descendente `$d_child` ainda recebe `ErasureObligationEstablished` (`count=1`, `gas=35.649`). |
| `RT-31c` | HIGH | `rules/lifecycle_governance.fsl:352-375` | Consentimento ativo de `$s2` na mesma operação bloqueia indevidamente o pedido de apagamento legítimo de `$s1` após revogação (`count=0`, `gas=53.681`). |
| `RT-31d` | HIGH | `uk/gdpr/rights_transfers_dpia.fsl:167-173` & `obligations/lifecycle.fsl:366-373` | Escusa estrangeira (`$ForeignExcuseKind`) suprime `DownstreamNotificationObligationEstablished` no core e derruba `AuthorizeUkGdprArt19NotificationRequired` (`DENIED`). |

### 4.9 Categoria 9 — Diagnósticos & Tripartição (`5 / 5`)

| ID | Sev. | Alvo no Código | Exploit Confirmado no `$FORMASL` |
| --- | :---: | --- | --- |
| `RT-32a` | HIGH | `br/eca_digital/diagnostics.fsl:145-173,231-251` | Operação declarada apenas por `EcaDigitalAgeGatedServiceOperation` gera violação ativa (`1`), mas fica **órfã** na tripartição (`A=0, I=0, U=0`, `gas=50.186`). |
| `RT-32b` | HIGH | `jp/appi/diagnostics.fsl:446-451` | Exceção estatutária Art. 27(1) + opt-out ativo gera simultaneamente `DiagnosedAdmissible=1` e `HasUnconditionalViolation=1` (`A ∧ V`, `gas=60.914`). |
| `RT-32c` | HIGH | `ca/pipeda/governance.fsl:558` & `ca/pipeda/diagnostics.fsl:316-322` | `AmbiguousOperationEvaluationTime` dispara `DiagnosedAdmissible=1` junto com `HasEpistemicPendency=1` (`A ∧ E`, `gas=48.783`). |
| `RT-32d` | HIGH | `ca/pipeda/diagnostics.fsl:260-276` | `OperationHasPurposeCreep=1` com avaliação Sec. 5(3) pendente é rebaixado para `Indeterminate=1` em vez de `SubstantivelyImpeded` (`Impeded=0`, `gas=46.485`). |
| `RT-32e` | HIGH | `uk/gdpr/diagnostics.fsl:308-317` | ADM proibido em categoria especial (`UkDuaaSpecialAdmRestrictionViolated=1`) com salvaguardas Art. 22C pendentes cai em `Indeterminate=1` (`Impeded=0`, `gas=66.595`). |

---

## 5. Bateria B — Curvas de Explosão de Gás (`GAS-01`..`GAS-03`) & Mega-Operação (`GAS-04`)

As medições confirmam crescimento superlinear / quadrático nas regras sem variável de junção ou com produtos cartesianos sob o *grounder* do Layer 0 (`teto = 50.000.000` gás, timeout `45 s`):

| Sonda | Regra-Alvo / Causa | `N` | Status | Gás Consumido | Parede (`ms`) | RSS máx (`MB`) |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| `GAS-01` | `DeriveAuthorityCompetentViaSupervisory` (`N` autoridades × `N` alvos) | 5 | `FIXPOINT_REACHED` | `103.824` | `508.85` | `22.26` |
| `GAS-01` | idem | 10 | `FIXPOINT_REACHED` | `217.554` | `1571.98` | `36.45` |
| `GAS-01` | idem | 20 | `FIXPOINT_REACHED` | `546.714` | `4097.44` | `79.66` |
| `GAS-01` | idem | 40 | `FIXPOINT_REACHED` | `1.611.834` | `13946.70` | `228.71` |
| `GAS-01` | idem | 60 | `FIXPOINT_REACHED` | **`3.219.354`** | **`38996.65`** | **`464.20`** |
| `GAS-02` | `DetectOperationNonExcludedAdequacyPurpose` (produto cartesiano `3N × N`) | 5 | `FIXPOINT_REACHED` | `168.515` | `1872.78` | `23.22` |
| `GAS-02` | idem | 10 | `FIXPOINT_REACHED` | `336.120` | `1917.39` | `29.59` |
| `GAS-02` | idem | 20 | `FIXPOINT_REACHED` | `831.230` | `3088.86` | `44.54` |
| `GAS-02` | idem | 40 | `FIXPOINT_REACHED` | `2.461.050` | `4278.11` | `78.36` |
| `GAS-02` | idem | 60 | `FIXPOINT_REACHED` | **`4.943.670`** | `5303.15` | `115.98` |
| `GAS-03` | `DetectUncoveredSubjectForConsentBasis` (`N` sujeitos × `3` fins × `3N-1` cons.) | 5 | `FIXPOINT_REACHED` | `75.980` | `1143.86` | `18.91` |
| `GAS-03` | idem | 10 | `FIXPOINT_REACHED` | `129.155` | `677.01` | `19.89` |
| `GAS-03` | idem | 15 | `FIXPOINT_REACHED` | `194.030` | `602.07` | `20.18` |
| `GAS-03` | idem | 25 | `FIXPOINT_REACHED` | `358.880` | `573.13` | `21.89` |
| `GAS-03` | idem | 40 | `FIXPOINT_REACHED` | **`693.905`** | `941.28` | `26.56` |
| `GAS-04` | **Mega-operação simultânea nos 10 perfis + divergência PIPEDA vs. QC Law 25** | 10 | `FIXPOINT_REACHED` | `387.706` | `5937.60` | `51.78` |

**Destaques da Bateria B:**
1. Em `GAS-01`, multiplicar a instância por `12×` (`N=5 -> 60`) multiplicou o gás por **`31,0×`**, o tempo de parede por **`76,6×`** (beirando `39 s` com apenas 60 alvos!) e a memória RAM por **`20,9×` (`464,20 MB`)**.
2. Em `GAS-02`, o produto cartesiano `OperationHasPurpose × AdequacyInstrumentSource` escalou **`29,3×`** em gás (`168.515 -> 4.943.670`), ainda que apenas 1 operação tivesse transferência declarada.
3. Em `GAS-04`, todos os 10 módulos jurisdicionais compilaram juntos sem conflito de namespace (`387.706` gás), porém um mesmo dado marcado como sensível apenas sob `$PipedaSensitivityScheme` foi bloqueado no PIPEDA (`pipeda_adm=0, pipeda_imp=1`) enquanto aprovado em Quebec Law 25 (`qc_adm=1`), expondo a ausência de ponte entre esquemas de sensibilidade no Canadá.

---

## 6. Bateria C — Fuzzer de Mutação Adversarial (`100` Ensaios nos `10` Perfis)

Configuração: `100` ensaios (`seed=20261209`, `10` por perfil), `1..3` mutações por ensaio escolhidas do pool compatível por perfil (`0` `ENGINE_ERROR`).

- **Invariantes estruturais observados sobre o subconjunto `DeclaredProcessingOperation`:** `Overlap = 0`, `Orphan = 0`, `A ∧ V = 0`, `AUTH_DIAG_DIVERGENCE = 0`.
- **Anomalias de soundness/diagnóstico capturadas automaticamente (`7` ensaios):**
  - **`4× CREEP_MISCLASSIFIED_INDETERMINATE`** nos ensaios `#7` (`jp_appi`: `[add_sensitive_datum_own_scheme, inject_purpose_creep, inject_rival_authority_closure]`), `#32` (`ca_pipeda`: `[add_second_purpose_unconsented, drop_purpose_closure, inject_purpose_creep]`), `#83` (`ca_qc_law25`: `[add_second_eval_time, inject_purpose_creep]`) e `#87` (`jp_appi`: `[add_second_eval_time, inject_prohibited_basis, inject_purpose_creep]`). Confirma que `jp_appi`, `ca_pipeda` e `ca_qc_law25` classificam desvio ativo de finalidade como `EpistemicallyIndeterminate` em vez de `SubstantivelyImpeded` sempre que há qualquer pendência epistêmica.
  - **`3× BYPASS_2ND_TIER_SUBPROCESSOR`** nos ensaios `#13` (`ca_qc_law25`), `#69` (`us_ca_ccpa`) e `#81` (`br_lgpd`), onde `$op` permanece `GRANTED` apesar de engajamento de suboperador de 2º nível não autorizado.

---

## 7. Roadmap Cirúrgico de Endurecimento para `v1.1.0`

Agrupando os 58 exploits + anomalias por causa raiz sistêmica, **10 correções estruturais** eliminam toda a classe de vulnerabilidades:

1. **Varrer `premise_origin : $consequence_only` (`G06`):** Adicionar `$consequence_only` em todas as relações intermediárias derivadas de satisfação, cobertura, anonimização, validade de consentimento, isenções e supressões de resiliência no Core e nos 10 perfis (`RT-01`..`RT-09`).
2. **Excluir `ExplicitConsent` das regras de avaliação Art. 9 (`RT-10`, `RT-11`):** Negar `ExplicitConsentKindTag` em `EstablishGdprArt9FromAssessment` e `EstablishUkGdprArt9FromAssessment`, alinhando com os módulos `resilience.fsl`.
3. **Quantificação universal para finalidade, sujeito, destino e tempo (`RT-12`..`RT-16`, `RT-24`, `RT-25b`):**
   - Vincular explicitamente `OperationHasPurpose` + cobertura universal (`naf *UncoveredPurpose*`) em todas as regras de consentimento de menores (LGPD/GDPR/UK/QC/DPDP) e consentimentos especiais (APPI/PIPEDA/Law 25/CCPA SPI).
   - Aplicar cobertura universal por sujeito em `LgpdArt33SpecificConsent` (`RT-13`) e por destino (`naf TransferHasUnapprovedDestination` / `InDpdpTransferHasRestrictedDestination`) em `DeriveTransferAdequacyValid` e `DeriveInDpdpTransferPermitted` (`RT-14`, `RT-15`).
   - Verificar revogação e validade no instante `TransferOccurredAt` + escopo `OperationProcessesDatum` em transferências (`RT-24`).
4. **Endurecer `FP-R01`, co-controladoria e lavagem cross-gate (`RT-17`..`RT-21c`, `RT-18b`):**
   - Exigir `AuthorityCompetentForOperation` / `AuthorityCompetentForTarget` em `CompatiblePurposePairSatisfiesBound`, `DeriveVerifiedLegalRepresentation` e incidentes (com prioridade precaucionária no PIPEDA RROSH / QC Law 25 e exigência de `IndependentSupervisoryAuthority` no LGPD Art. 33 II "a").
   - Manter binding por controlador `(auth, ctrl)` até `AdmittedBasisAssessment` (`RT-19`).
   - Impedir reuso da mesma `Assessment` entre bases diferentes na mesma operação (`?op1 != ?op2 or ?b1 != ?b2`) e entre predicados/portões distintos (`AssessmentDedicatedTo*` ou `ScopeIs*` específicos).
5. **Fechamento temporal e fechamento de mundo em `ValidWorldClosure` / `OperationEvalTimes` (`RT-22`, `RT-23`, `RT-25a`, `RT-26`, `RT-27`):**
   - Verificar `AssessmentValidityInterval` e `AuthorityCompetenceInterval` contra `OperationEvaluationTime` / `TransferOccurredAt` em todos os perfis (falhando fechado quando o intervalo existir e não houver timestamp de avaliação/operação).
   - Timestampar `CcpaGpcSignalActiveForSubject` ou impedir override por opt-in anterior.
   - Exigir fechamento explícito `$UniverseDatumSubjects` no próprio nó derivado em `PropagateDatumSubjectsClosed` (`RT-26`), `$UniverseOperationEvalTimes` nas operações/perfis de consentimento (`RT-27a`), e `OperationCoreClosuresValid` na isenção CN PIPL `< 100k` (`RT-27b`).
6. **Cadeia completa de suboperadores (`RT-28`, Bateria C):** Generalizar `processor_governance.fsl` para exigir cadeia autorizada fechada em qualquer profundidade (`SubprocessorEngagedBy` por suboperador de nível $\ge 1$ ou por processador sem instrução).
7. **Conectar mandatos legais e fechar portas enfraquecidas (`RT-29a`..`RT-30h`):**
   - Conectar DPIA obrigatório (EU GDPR Art. 35, UK GDPR), SDF (IN DPDP Sec. 10), PIA (QC Law 25 Sec. 3.3 + declaração biométrica CAI), risco ECA Digital e LGPD ↔ ECA Digital (`ChildDataSubject`/`AdolescentDataSubject` alimentando cobertura menor ECA).
   - Endurecer `AuthorizeAnpdMinorProcessing`, `AuthorizeUkGdprLawfulBasis`, `AuthorizeApplicableBasis`, PIPL Art. 26 e DPDP VPC via Consent Manager.
8. **Corrigir apagamento em cascata e Art. 19 (`RT-31a`..`RT-31d`):** Remover `ErasureRequestedForDatum` de `DetectDatumNeededByActiveConsentOpAtTime`, exigir `ErasureObligationEstablished` na raiz em `DeriveDescendantErasureObligation`, vincular `EffectivePersonalDatumSubject` na checagem de consentimento ativo e validar `UkGdprArt19ExcuseKindAllowed` antes da supressão no core.
9. **Alinhar diagnósticos à tripartição (`RT-32a`..`RT-32e`, Bateria C):** Incluir `DeclaredProcessingOperation` para operações ECA/ADM/proibidas, filtrar opt-out quando há consentimento/exceção Art. 27 na APPI (`A ∧ V`), integrar `AmbiguousOperationEvaluationTime` na admissibilidade não-consentimento (`A ∧ E`), e injetar `CoreOperationHasUnconditionalViolation` (incl. `OperationHasPurposeCreep`) + `UkDuaaSpecialAdmRestrictionViolated` em todos os diagnósticos jurisdicionais.
10. **Eliminar produtos cartesianos (`GAS-01`, `GAS-02`):** Substituir `DeriveAuthorityCompetentViaSupervisory` por derivação sob demanda ligada a `AssessedBy` / `WorldClosureAttestation` ativos e restringir `DetectOperationNonExcludedAdequacyPurpose` apenas a operações com `TransferForOperation` e ao instrumento efetivamente usado na transferência.
