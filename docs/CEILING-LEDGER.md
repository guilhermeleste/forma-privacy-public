# FormaPrivacy — Registro de Limites e Contraexemplos (`CEILING-LEDGER`)

## Protocolo

O FormaPrivacy não cria infraestrutura paralela (crates Rust, runtime, persistência ou mecanismos preventivos) para contornar supostas limitações do ecossistema. Toda insuficiência da linguagem, da CLI, do executor ou das realizações deve ser registrada aqui **apenas após reprodução por contraexemplo mínimo executável**, com indicação do componente dono da responsabilidade no DAG do ecossistema.

Cada entrada registra: **Identificador**, **Componente dono**, **Estado atual**, **Contraexemplo reproduzível**, **Comportamento observado vs. esperado** e **Resolução verificada no Layer 0**.

---

## `CL-00` — `*.test.toml` v1 não possuía campo/vocabulário para veredictos normativos finos — `RESOLVED`

- **Componente dono:** `guilhermeleste/FormaSL` (`crates/project/src/testspec.rs` e `crates/project/src/testrun.rs`).
- **Baseline de reprodução:** `FormaSL @ e00420f5c4af34b787db5115f7fb8fcd0244608b`.
- **Resolução no Layer 0:** **RESOLVED** integrado em `master @ 043d44a17` (commit **`7f1c4b42c`**, WP-R02): `APPLICATION_STATUS_VOCABULARY` foi estendido com todo o vocabulário T05 rev1 (`GRANTED`, `DENIED`, `UNRESOLVED`, `ADMITTED`, `CONDITIONAL`, `TRANSFORM_EXECUTED`, `COMPOSED`, `INSTANTIATED`, etc.), permitindo que todas as suítes `*.test.toml` do `FormaPrivacy` assertem diretamente `GRANTED`, `DENIED`, `UNRESOLVED`, `COMPOSED`, `INSTANTIATED` e `TRANSFORM_EXECUTED`.
- **Contraexemplo histórico (E0–E6):** em `e00420f5c`, `APPLICATION_STATUS_VOCABULARY` aceitava apenas 6 status legados (`MATCH_COMPLETE`, `QUERY_COMPLETE`, `FIXPOINT_REACHED`, `OUT_OF_GAS`, `UNSUPPORTED`, `REJECTED`), exigindo conferência adicional em `formasl run --format json --schema-revision 1`.

---

## `CL-01` — `formasl check --package` e `formasl package seal` não fechavam sobre `std::world::*` nem dependências — `RESOLVED`

- **Componente dono:** `guilhermeleste/FormaSL` (`crates/project/src/paths.rs`, `crates/cli/src/project_cmd.rs` e `crates/project/src/seal.rs`).
- **Baseline de reprodução:** `FormaSL @ e00420f5c4af34b787db5115f7fb8fcd0244608b`.
- **Resolução no Layer 0:** **RESOLVED** integrado em `master @ 043d44a17` (commits **`87826d127`** e **`043d44a17`**): `check --package` e `package seal` resolvem exatamente as dependências declaradas e materializam os módulos `std::*` exigidos sem empacotar arquivos de `stdlib` dentro do pacote selado; `formasl package verify <dir>` executa verificação somente leitura fora de qualquer diretório de projeto e sem mutar `forma.lock`.
- **Contraexemplo histórico (E0/E6):** em `e00420f5c`, `formasl check --package` falhava com `UNRESOLVED_REFERENCE` em `std::world::party::Role` e `formasl package seal` falhava com `PUBLICATION_RESOLUTION_FAILURE`.

---

## `CL-02` — `*.test.toml` `realize-status` divergia do schema `rev1` de `machine_realize_rev1` — `RESOLVED`

- **Componente dono:** `guilhermeleste/FormaSL` (`crates/project/src/testrun.rs`).
- **Baseline de reprodução:** `FormaSL @ e00420f5c4af34b787db5115f7fb8fcd0244608b`.
- **Resolução no Layer 0:** **RESOLVED** integrado em `master @ 043d44a17` (commit **`7f1c4b42c`**, WP-R02): `testrun.rs` passou a ler `.outcome.status` (com fallback para formatos legados `.realization.status` / `.status`) e comparação case-insensitive (`eq_ignore_ascii_case`), validando nativamente `realize-status = "bound"` e `realize-status = "rejected"` em `examples/tests/p06.test.toml`.
- **Contraexemplo histórico (E4):** em `e00420f5c`, `formasl realize --format json --schema-revision 1` emitia `outcome.status = "BOUND" | "REJECTED"`, enquanto `formasl test` procurava apenas `.realization.status` / `.status` em minúsculas e falhava com `mismatch`.

---

## `CL-03` — `transform ... using <Relação>` resolvia apenas declarações locais ao módulo do `transform` — `RESOLVED`

- **Componente dono:** `guilhermeleste/FormaSL` (`crates/api/src/query_bridge.rs`, `crates/api/src/transform_bridge.rs`, `crates/api/src/executor.rs`, `crates/api/src/run/dispatch.rs`).
- **Baseline de reprodução:** `FormaSL @ e00420f5c4af34b787db5115f7fb8fcd0244608b`.
- **Resolução no Layer 0:** **RESOLVED** integrado em `master @ 043d44a17` (commit **`88f833a7d`**, WP-R03): a resolução de `transform ... using` passou a percorrer todos os módulos de `CheckedProgram::programs()`. Validado em `b2_transform_resolves_imported_source_domain_across_modules` (FormaSL) e em `examples/tests/p06.test.toml::p06_cross_module_transform_executed` (`DeriveOperationDatumLineage` sobre `forma::privacy::core::processing::OperationProcessesDatum` retornando `TRANSFORM_EXECUTED`).
- **Contraexemplo histórico (E4):** em `e00420f5c`, `formasl run --app DeriveOperationDatumLineage` com `using` importado falhava em execução com `TRANSFORM_FAILED`.

---

## `CL-04` — Execução de `scenario` sob `mask` não projetava o estado mascarado em regiões embutidas (`let ... = App()`) — `RESOLVED`

- **Componente dono:** `guilhermeleste/FormaSL` (`crates/api/src/executor.rs`, `crates/api/src/scenario_kernel.rs`, `crates/api/src/run_families/revision_scenario.rs`, `crates/api/src/run/dispatch.rs`, `crates/api/src/consumer_adapter.rs`).
- **Baseline de reprodução:** `FormaSL @ e00420f5c4af34b787db5115f7fb8fcd0244608b`.
- **Contraexemplo / defeito reproduzido:** em `examples/sources/p07_normative_scenario_simulation.fsl`, o cenário `SimulateAnpd32Suspension` executa `mask $AnpdRes32Instrument` e avalia `let $sim_eu = AuthorizeEuBaseline()`. Sob `e00420f5c`, `scenario` só tomava decisões em regiões embutidas sobre o substrato completo sem respeitar a projeção de claims/ocorrências filtrada pelo contexto do cenário (`project_claim_programs` / `project_substrate`).
- **Resolução no Layer 0:** **RESOLVED** integrado em `master @ 043d44a17` (commits **`88f833a7d`** e **`043d44a17`**): execução de regiões embutidas em cenários instancia um executor isolado no contexto do cenário sobre `project_claim_programs` e `project_substrate`, projetando retenções **`MASK`** tanto sobre termos lexicais/literais quanto sobre termos `Ref` (`query_value_designation` alinhada a `claim_role_designations`), sem mutar o baseline. Escopo explicitado: a projeção automática de `SUBSTITUTE` em consumidores de claims permanece fora do escopo de `CL-04`.

---

## `CL-05` — Vinculação dinâmica e identidade semântica tipada entre inferência e autorização — `RESOLVED`

- **Componente dono:** `guilhermeleste/FormaSL` (`master @ dc918e144`, integrando a Emenda Normativa 51 e as ondas estruturais 1–4; consumidor `forma.privacy@0.3.0`).
- **Baseline de reprodução:** `FormaSL @ 043d44a17457b2de7cdbf474949eb6a4097d2b97` (limites residuais `L0-01`–`L0-03` apontados na auditoria sobre `feat/cl05-contains-bound @ d0537cf66` em `forma.privacy@0.2.0`/`0.2.1`).
- **Contraexemplo histórico (v0.1.0 / T-01):** em `043d44a17`, `contains(atom: $v, value: "literal")` aceitava apenas literais estáticos no lado direito; e no protótipo intermediário `d0537cf66` (`v0.2.0`/`v0.2.1`), `PureCondition::ContainsBound` dependia de projeção textual UTF-8 unária (`String` sets/scalars).
- **Resolução definitiva no Layer 0 (`FormaSL master @ dc918e144`) e adoção em `forma.privacy@0.3.0` (`sha256:27f773bea9e65d852fd9ea2860c412bf4a8d2caa628693ff1285a3a3bea9293c`):**
  1. **Eliminação integral do protótipo escalar:** todas as **13/13 políticas exportadas** do `forma.privacy@0.3.0` migraram de `contains(atom: ..., bound: ...)` para átomos de evidência tipados da Emenda 51 (`where $...`), acompanhadas por **16 portas `infer` (`Check...`) e 16 portas `authorize` autossustentadas (`Authorize...`)** parametrizadas e exportadas diretamente pela biblioteca (consumíveis sem edição de código-fonte da biblioteca via `--arg`, `--inputs` e `*.test.toml` `args` + `[[case.fact]]`, emitindo `FSL-GOV-CANDIDATE-V2`).
  2. **Fechamento de `L0-01` (`SemanticReference != StringLiteral`, `G03`):** `goal_roles_match` preserva exatamente as classes tipadas `Designator`, `Reference` e `Literal` e o fechamento explícito de `subtype` (recusando `specializes` sem `subtype` em tempo de execução com `FAILED`). Verificado nas testemunhas `g03_subtype_reference_matches_reference_granted`, `g03_designator_does_not_match_reference_denied`, `g03_string_literal_does_not_match_reference_denied` e `g03_specializes_without_subtype_rejected_failed` em [adv_amendment51_evidence_binding.test.toml](../tests/adversarial/tests/adv_amendment51_evidence_binding.test.toml).
  3. **Fechamento de `L0-02` (Origem relacional e fronteira de consequência, `G06`):** **23 relações derivadas** de decisão e competência na biblioteca agora declaram **`premise_origin : $consequence_only`**, fazendo o runtime rejeitar (`aggregate-status = "rejected"`) qualquer injeção direta de fatos dinâmicos ou estáticos tentando forjar conclusões derivadas (`g06_direct_consequence_only_*_rejected`), reter uniformemente estatutos `comunicado` / `fonte_revogada` (`g06_withheld_statutes_comunicado_and_revogada_denied`) e impedir que relações não-admissíveis satisfaçam portas `Check...` (`l0_02_non_admissible_relation_never_satisfies_check_lgpd_denied`).
  4. **Fechamento de `L0-03` (Correspondência atômica de tuplas n-árias, `G02`):** parâmetros compostos em `infer` + `authorize` casam atomicamente a mesma tupla derivada em [legal_bases.fsl](../sources/forma/privacy/br/lgpd/legal_bases.fsl) (`AuthorizeLgpdOperationWithBasis`), [lifecycle_governance.fsl](../sources/forma/privacy/rules/lifecycle_governance.fsl) (`AuthorizeErasureForDatum`) e [enunciado_01_2023.fsl](../sources/forma/privacy/br/anpd/enunciado_01_2023.fsl) (`AuthorizeAnpdMinorOperationForSubject`), bloqueando combinações cruzadas em um mesmo mundo (`g02_nary_*_cross_pair_denied`).
  5. **Continuidade contextual (`G04`) e `OUT_OF_GAS -> UNRESOLVED` (`G08`):** verificadas nativamente em `adv_amendment51_evidence_binding` (`g04_*`, `g08_out_of_gas_unresolved_continuity`) e em consumidor externo isolado em `/tmp` importando o pacote selado `forma.privacy@0.3.0`.

---

## `CL-06` — Crescimento quadrático `O(N^2)` de consumo de gás na avaliação bottom-up de equijoins no Layer 0 — `OPEN (LAYER 0 ENGINE)`

- **Componente dono:** `guilhermeleste/FormaSL` (avaliador / grounder bottom-up de regras R2).
- **Baseline de reprodução:** `FormaSL master @ dc918e144` (binário `--release`).
- **Contraexemplo mínimo executável (~20 linhas `.fsl`):** um único módulo declarando `N` pares disjuntos `R(x: $k_i, y: $a_i)` e `S(x: $k_i, z: $b_i)` e uma única regra equijoin escopada pela chave `?k` (`when R(x: ?k, y: ?a) when S(x: ?k, z: ?b) derive positive J(x: ?k, y: ?a, z: ?b)`), avaliada via `infer AllJ() using T { goal J(x: ?k, y: ?a, z: ?b) }`.
- **Comportamento observado vs. esperado:**
  - Medição exata reproduzida: `N = 10` → `1.970` gás (`10` matches); `N = 25` → `10.550` gás (`25` matches); `N = 50` → `39.850` gás (`50` matches); `N = 100` → `154.700` gás (`100` matches).
  - Curva exata: $G(N) = 15 N^2 + 47 N$ (`diff = 0` em todos os 4 pontos), provando que o termo quadrático $120 N^2$ observado em `benchmarks/scalability/results_v0.2.1.json` / `results_v0.3.0.json` decorre do algoritmo de junção/grounding sem índice por variável ligada (e/ou reavaliação de ponto fixo) no Layer 0, não de produto cartesiano nas regras `.fsl` da Parte A.
  - O `forma-privacy` elimina produtos cartesianos evitáveis em suas regras (ex.: escopo por `ConsentScopedToOperation` na `v0.3.1`), mas não introduz gambiarras para contornar o custo quadrático do motor.
- **Resolução esperada no Layer 0:** indexação por variável ligada (hash-join) e/ou avaliação semi-naive/orientada a meta no avaliador R2 do `FormaSL`.

---

## `CL-07` — `transform ... using <Relação>` lê exclusivamente o substrato base (`assert claim`), não relações derivadas por regras R2 — `OPEN (LANGUAGE / RUNTIME BOUNDARY)`

- **Componente dono:** `guilhermeleste/FormaSL` (`crates/api/src/transform_bridge.rs`, `crates/api/src/executor.rs`).
- **Baseline de reprodução:** `FormaSL master @ dc918e144` (binário `--release`).
- **Contraexemplo mínimo executável (~15 linhas `.fsl`):** módulo com `BaseItem(item: $i1 | $i2)` (`assert claim`), `rule DeriveFromBase` derivando `DerivedItem(item: ?x)` e `transform TxOverDerived using DerivedItem { match { pattern ?p: DerivedItem(item: ?it) } ... }` em paralelo a `transform TxOverBase using BaseItem`.
- **Comportamento observado vs. esperado:**
  - `TxOverBase` retorna `aggregate_status = "COMPLETE"`, `status = "TRANSFORM_EXECUTED"`, `constructs = 1`.
  - `TxOverDerived` retorna `aggregate_status = "REJECTED"`, `status = "TRANSFORM_FAILED"`, `constructs = 0` (e `transform` tampouco aceita parâmetros de execução `--arg`, retornando `UNSUPPORTED_APPLICATION_ARGUMENTS`).
- **Impacto arquitetural no FormaPrivacy:** módulos de impacto em cascata, obrigações e resiliência (`impact/`, `obligations/`, `resilience/`) são modelados puramente sobre `rule` / `infer` / `authorize` da Emenda 51, sem acoplar materialização obrigacional a `transform` sobre saídas de `infer`.

---

## `CL-08` — Custo fixo de carregamento e verificação de pacote completo (`~300–430 ms` por invocação CLI) — `OPEN (LAYER 0 PERFORMANCE)`

- **Componente dono:** `guilhermeleste/FormaSL` (carregamento de pacote selado e verificador/compilador por invocação CLI `formasl run`).
- **Baseline de reprodução:** `FormaSL master @ dc918e144` consumindo `forma.privacy@0.7.0` (`30` módulos, `429` relações; `benchmarks/scalability/results_v0.7.0.json`) → `forma.privacy@1.0.0` (`70` módulos, `1.169` relações; `benchmarks/scalability/results_v1.0.0.json`) vs. `forma.privacy@0.3.0` (`19` módulos, `287` relações; `benchmarks/scalability/results_v0.3.0.json`).
- **Comportamento observado:**
  - Enquanto o consumo determinístico de gás em operações LGPD permaneceu constante bit-a-bit entre `v0.7.1`, `v0.8.0` (`36` módulos) e `v1.0.0` (`70` módulos, `1.169` relações — `23.852` → `3.047.847` na Parte A, `26.129` → `391.807` na Parte B e `194.567` → `6.795.917` na Parte C), o tempo mediano de parede em `1` operação saltou de `97,15 ms` (`v0.3.0`, `19` módulos) para `133,68 ms` (`v1.0.0`, `70` módulos) e na tripartição `100` ops para `1131,40 ms`.
  - Isso decorre do fato de cada invocação CLI recompilar e reverificar todos os módulos importados da biblioteca a partir do zero.
- **Resolução esperada no Layer 0:** cache de IR verificado / artefato pré-compilado associado ao pacote selado (mantendo semântica determinística de verificação), sem alterar o comportamento ou a modularização dos fontes `.fsl` do `FormaPrivacy`.

---

## `CL-09` — Lexer do Layer 0 reserva `in` como palavra-chave em caminhos de módulo — `OPEN (LAYER 0 LEXER)`

- **Componente dono:** `guilhermeleste/FormaSL` (lexer / parser de identidades de módulo em `.fsl`).
- **Baseline de reprodução:** `FormaSL master @ dc918e144` durante a implementação do perfil da Índia (DPDP Act 2023) na `v0.9.3`.
- **Contraexemplo mínimo executável (3 linhas `.fsl`):**
  ```fsl
  module forma::privacy::in::dpdp {
      content InProbe
  }
  ```
- **Comportamento observado vs. esperado:** o lexer interpreta o segmento `in` como palavra-chave da linguagem em vez de identificador de módulo válido, impedindo o padrão ISO-3166-1 alfa-2 (`forma::privacy::in::*`) em simetria com `br`, `eu`, `cn`, `us`, `uk`, `jp` e `ca`.
- **Contorno limpo adotado no FormaPrivacy (Layer 1A):** utilização consistente do código ISO-3166-1 alfa-3 **`ind`** em todo o perfil indiano (`forma::privacy::ind::dpdp::{sources, governance, sdf_transfers, diagnostics, resilience}` e alvo `[targets.ind_dpdp]`), preservando sintaxe padrão sem qualquer alteração no compilador.
