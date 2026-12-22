Translation mirror of the normative ../CEILING-LEDGER.md (Portuguese is the original; numbers and code are authoritative in both).

# FormaPrivacy — Ceiling & Counterexample Ledger (`CEILING-LEDGER`)

## Protocol

FormaPrivacy does not create parallel infrastructure (Rust crates, runtime, persistence or preventive mechanisms) to circumvent alleged limitations of the ecosystem. Every insufficiency of the language, of the CLI, of the executor or of the realizations must be recorded here **only after reproduction by a minimal executable counterexample**, with an indication of the component owning the responsibility in the ecosystem DAG.

Each entry records: **Identifier**, **Owning component**, **Current state**, **Reproducible counterexample**, **Observed vs. expected behavior** and **Resolution verified in Layer 0**.

---

## `CL-00` — `*.test.toml` v1 had no field/vocabulary for fine normative verdicts — `RESOLVED`

- **Owning component:** `guilhermeleste/FormaSL` (`crates/project/src/testspec.rs` and `crates/project/src/testrun.rs`).
- **Reproduction baseline:** `FormaSL @ e00420f5c4af34b787db5115f7fb8fcd0244608b`.
- **Resolution in Layer 0:** **RESOLVED** integrated in `master @ 043d44a17` (commit **`7f1c4b42c`**, WP-R02): `APPLICATION_STATUS_VOCABULARY` was extended with the entire T05 rev1 vocabulary (`GRANTED`, `DENIED`, `UNRESOLVED`, `ADMITTED`, `CONDITIONAL`, `TRANSFORM_EXECUTED`, `COMPOSED`, `INSTANTIATED`, etc.), allowing all `FormaPrivacy` `*.test.toml` suites to assert `GRANTED`, `DENIED`, `UNRESOLVED`, `COMPOSED`, `INSTANTIATED` and `TRANSFORM_EXECUTED` directly.
- **Historical counterexample (E0–E6):** in `e00420f5c`, `APPLICATION_STATUS_VOCABULARY` accepted only 6 legacy statuses (`MATCH_COMPLETE`, `QUERY_COMPLETE`, `FIXPOINT_REACHED`, `OUT_OF_GAS`, `UNSUPPORTED`, `REJECTED`), requiring an additional cross-check in `formasl run --format json --schema-revision 1`.

---

## `CL-01` — `formasl check --package` and `formasl package seal` did not close over `std::world::*` nor over dependencies — `RESOLVED`

- **Owning component:** `guilhermeleste/FormaSL` (`crates/project/src/paths.rs`, `crates/cli/src/project_cmd.rs` and `crates/project/src/seal.rs`).
- **Reproduction baseline:** `FormaSL @ e00420f5c4af34b787db5115f7fb8fcd0244608b`.
- **Resolution in Layer 0:** **RESOLVED** integrated in `master @ 043d44a17` (commits **`87826d127`** and **`043d44a17`**): `check --package` and `package seal` now resolve exactly the declared dependencies and materialize the required `std::*` modules without packaging `stdlib` files inside the sealed package; `formasl package verify <dir>` runs read-only verification outside any project directory and without mutating `forma.lock`.
- **Historical counterexample (E0/E6):** in `e00420f5c`, `formasl check --package` failed with `UNRESOLVED_REFERENCE` on `std::world::party::Role` and `formasl package seal` failed with `PUBLICATION_RESOLUTION_FAILURE`.

---

## `CL-02` — `*.test.toml` `realize-status` diverged from the `rev1` schema of `machine_realize_rev1` — `RESOLVED`

- **Owning component:** `guilhermeleste/FormaSL` (`crates/project/src/testrun.rs`).
- **Reproduction baseline:** `FormaSL @ e00420f5c4af34b787db5115f7fb8fcd0244608b`.
- **Resolution in Layer 0:** **RESOLVED** integrated in `master @ 043d44a17` (commit **`7f1c4b42c`**, WP-R02): `testrun.rs` started reading `.outcome.status` (with fallback to the legacy formats `.realization.status` / `.status`) and case-insensitive comparison (`eq_ignore_ascii_case`), natively validating `realize-status = "bound"` and `realize-status = "rejected"` in `examples/tests/p06.test.toml`.
- **Historical counterexample (E4):** in `e00420f5c`, `formasl realize --format json --schema-revision 1` emitted `outcome.status = "BOUND" | "REJECTED"`, while `formasl test` looked only for `.realization.status` / `.status` in lowercase and failed with `mismatch`.

---

## `CL-03` — `transform ... using <Relação>` resolved only declarations local to the `transform` module — `RESOLVED`

- **Owning component:** `guilhermeleste/FormaSL` (`crates/api/src/query_bridge.rs`, `crates/api/src/transform_bridge.rs`, `crates/api/src/executor.rs`, `crates/api/src/run/dispatch.rs`).
- **Reproduction baseline:** `FormaSL @ e00420f5c4af34b787db5115f7fb8fcd0244608b`.
- **Resolution in Layer 0:** **RESOLVED** integrated in `master @ 043d44a17` (commit **`88f833a7d`**, WP-R03): the resolution of `transform ... using` now walks all modules of `CheckedProgram::programs()`. Validated in `b2_transform_resolves_imported_source_domain_across_modules` (FormaSL) and in `examples/tests/p06.test.toml::p06_cross_module_transform_executed` (`DeriveOperationDatumLineage` over `forma::privacy::core::processing::OperationProcessesDatum` returning `TRANSFORM_EXECUTED`).
- **Historical counterexample (E4):** in `e00420f5c`, `formasl run --app DeriveOperationDatumLineage` with an imported `using` failed at execution with `TRANSFORM_FAILED`.

---

## `CL-04` — `scenario` execution under `mask` did not project the masked state in embedded regions (`let ... = App()`) — `RESOLVED`

- **Owning component:** `guilhermeleste/FormaSL` (`crates/api/src/executor.rs`, `crates/api/src/scenario_kernel.rs`, `crates/api/src/run_families/revision_scenario.rs`, `crates/api/src/run/dispatch.rs`, `crates/api/src/consumer_adapter.rs`).
- **Reproduction baseline:** `FormaSL @ e00420f5c4af34b787db5115f7fb8fcd0244608b`.
- **Counterexample / reproduced defect:** in `examples/sources/p07_normative_scenario_simulation.fsl`, the scenario `SimulateAnpd32Suspension` executes `mask $AnpdRes32Instrument` and evaluates `let $sim_eu = AuthorizeEuBaseline()`. Under `e00420f5c`, `scenario` decided embedded regions only over the complete substrate, without respecting the claims/occurrences projection filtered by the scenario context (`project_claim_programs` / `project_substrate`).
- **Resolution in Layer 0:** **RESOLVED** integrated in `master @ 043d44a17` (commits **`88f833a7d`** and **`043d44a17`**): execution of embedded regions in scenarios now instantiates an isolated executor in the scenario context over `project_claim_programs` and `project_substrate`, projecting **`MASK`** retentions over both lexical/literal terms and `Ref` terms (`query_value_designation` aligned with `claim_role_designations`), without mutating the baseline. Explicit scope: the automatic projection of `SUBSTITUTE` in claims consumers remains outside the scope of `CL-04`.

---

## `CL-05` — Dynamic binding and typed semantic identity between inference and authorization — `RESOLVED`

- **Owning component:** `guilhermeleste/FormaSL` (`master @ dc918e144`, integrating Normative Amendment 51 and structural waves 1–4; consumer `forma.privacy@0.3.0`).
- **Reproduction baseline:** `FormaSL @ 043d44a17457b2de7cdbf474949eb6a4097d2b97` (residual limits `L0-01`–`L0-03` pointed out in the audit over `feat/cl05-contains-bound @ d0537cf66` in `forma.privacy@0.2.0`/`0.2.1`).
- **Historical counterexample (v0.1.0 / T-01):** in `043d44a17`, `contains(atom: $v, value: "literal")` accepted only static literals on the right-hand side; and in the intermediate prototype `d0537cf66` (`v0.2.0`/`v0.2.1`), `PureCondition::ContainsBound` depended on unary UTF-8 textual projection (`String` sets/scalars).
- **Definitive resolution in Layer 0 (`FormaSL master @ dc918e144`) and adoption in `forma.privacy@0.3.0` (`sha256:27f773bea9e65d852fd9ea2860c412bf4a8d2caa628693ff1285a3a3bea9293c`):**
  1. **Integral elimination of the scalar prototype:** all **13/13 exported policies** of `forma.privacy@0.3.0` migrated from `contains(atom: ..., bound: ...)` to typed evidence atoms of Amendment 51 (`where $...`), accompanied by **16 `infer` ports (`Check...`) and 16 self-sustained `authorize` ports (`Authorize...`)** parameterized and exported directly by the library (consumable without editing the library's source code via `--arg`, `--inputs` and `*.test.toml` `args` + `[[case.fact]]`, emitting `FSL-GOV-CANDIDATE-V2`).
  2. **Closure of `L0-01` (`SemanticReference != StringLiteral`, `G03`):** `goal_roles_match` preserves exactly the typed classes `Designator`, `Reference` and `Literal` and the explicit closure of `subtype` (refusing `specializes` without `subtype` at execution time with `FAILED`). Verified in the witnesses `g03_subtype_reference_matches_reference_granted`, `g03_designator_does_not_match_reference_denied`, `g03_string_literal_does_not_match_reference_denied` and `g03_specializes_without_subtype_rejected_failed` in [adv_amendment51_evidence_binding.test.toml](../../tests/adversarial/tests/adv_amendment51_evidence_binding.test.toml).
  3. **Closure of `L0-02` (Relational origin and consequence frontier, `G06`):** **23 decision- and competence-derived relations** in the library now declare **`premise_origin : $consequence_only`**, making the runtime reject (`aggregate-status = "rejected"`) any direct injection of dynamic or static facts attempting to forge derived conclusions (`g06_direct_consequence_only_*_rejected`), uniformly retain the statutes `comunicado` / `fonte_revogada` (`g06_withheld_statutes_comunicado_and_revogada_denied`) and prevent non-admissible relations from satisfying `Check...` ports (`l0_02_non_admissible_relation_never_satisfies_check_lgpd_denied`).
  4. **Closure of `L0-03` (Atomic matching of n-ary tuples, `G02`):** composite parameters in `infer` + `authorize` atomically match the same derived tuple in [legal_bases.fsl](../../sources/forma/privacy/br/lgpd/legal_bases.fsl) (`AuthorizeLgpdOperationWithBasis`), [lifecycle_governance.fsl](../../sources/forma/privacy/rules/lifecycle_governance.fsl) (`AuthorizeErasureForDatum`) and [enunciado_01_2023.fsl](../../sources/forma/privacy/br/anpd/enunciado_01_2023.fsl) (`AuthorizeAnpdMinorOperationForSubject`), blocking crossed combinations within one same world (`g02_nary_*_cross_pair_denied`).
  5. **Contextual continuity (`G04`) and `OUT_OF_GAS -> UNRESOLVED` (`G08`):** verified natively in `adv_amendment51_evidence_binding` (`g04_*`, `g08_out_of_gas_unresolved_continuity`) and in an isolated external consumer under `/tmp` importing the sealed package `forma.privacy@0.3.0`.

---

## `CL-06` — Quadratic `O(N^2)` gas-consumption growth in bottom-up equijoin evaluation in Layer 0 — `OPEN (LAYER 0 ENGINE)`

- **Owning component:** `guilhermeleste/FormaSL` (bottom-up evaluator / grounder of R2 rules).
- **Reproduction baseline:** `FormaSL master @ dc918e144` (`--release` binary).
- **Minimal executable counterexample (~20 `.fsl` lines):** a single module declaring `N` disjoint pairs `R(x: $k_i, y: $a_i)` and `S(x: $k_i, z: $b_i)` and a single equijoin rule scoped by the key `?k` (`when R(x: ?k, y: ?a) when S(x: ?k, z: ?b) derive positive J(x: ?k, y: ?a, z: ?b)`), evaluated via `infer AllJ() using T { goal J(x: ?k, y: ?a, z: ?b) }`.
- **Observed vs. expected behavior:**
  - Exact reproduced measurement: `N = 10` → `1.970` gas (`10` matches); `N = 25` → `10.550` gas (`25` matches); `N = 50` → `39.850` gas (`50` matches); `N = 100` → `154.700` gas (`100` matches).
  - Exact curve: $G(N) = 15 N^2 + 47 N$ (`diff = 0` on all 4 points), proving that the quadratic term $120 N^2$ observed in `benchmarks/scalability/results_v0.2.1.json` / `results_v0.3.0.json` stems from the join/grounding algorithm without bound-variable indexing (and/or fixpoint re-evaluation) in Layer 0, not from cartesian products in the `.fsl` rules of Part A.
  - `forma-privacy` eliminates avoidable cartesian products in its rules (e.g., scoping via `ConsentScopedToOperation` in `v0.3.1`), but introduces no workarounds to bypass the engine's quadratic cost.
- **Expected resolution in Layer 0:** bound-variable indexing (hash-join) and/or semi-naive/meta-directed evaluation in the R2 evaluator of `FormaSL`.

---

## `CL-07` — `transform ... using <Relação>` reads exclusively the base substrate (`assert claim`), not relations derived by R2 rules — `OPEN (LANGUAGE / RUNTIME BOUNDARY)`

- **Owning component:** `guilhermeleste/FormaSL` (`crates/api/src/transform_bridge.rs`, `crates/api/src/executor.rs`).
- **Reproduction baseline:** `FormaSL master @ dc918e144` (`--release` binary).
- **Minimal executable counterexample (~15 `.fsl` lines):** module with `BaseItem(item: $i1 | $i2)` (`assert claim`), `rule DeriveFromBase` deriving `DerivedItem(item: ?x)` and `transform TxOverDerived using DerivedItem { match { pattern ?p: DerivedItem(item: ?it) } ... }` in parallel to `transform TxOverBase using BaseItem`.
- **Observed vs. expected behavior:**
  - `TxOverBase` returns `aggregate_status = "COMPLETE"`, `status = "TRANSFORM_EXECUTED"`, `constructs = 1`.
  - `TxOverDerived` returns `aggregate_status = "REJECTED"`, `status = "TRANSFORM_FAILED"`, `constructs = 0` (and `transform` likewise does not accept execution parameters `--arg`, returning `UNSUPPORTED_APPLICATION_ARGUMENTS`).
- **Architectural impact on FormaPrivacy:** the cascading-impact, obligations and resilience modules (`impact/`, `obligations/`, `resilience/`) are modeled purely over `rule` / `infer` / `authorize` of Amendment 51, without coupling obligation materialization to `transform` over `infer` outputs.

---

## `CL-08` — Fixed cost of loading and verifying the complete package (`~300–430 ms` per CLI invocation) — `OPEN (LAYER 0 PERFORMANCE)`

- **Owning component:** `guilhermeleste/FormaSL` (loading of the sealed package and verifier/compiler per `formasl run` CLI invocation).
- **Reproduction baseline:** `FormaSL master @ dc918e144` consuming `forma.privacy@0.7.0` (`30` modules, `429` relations; `benchmarks/scalability/results_v0.7.0.json`) → `forma.privacy@1.0.0` (`70` modules, `1.169` relations; `benchmarks/scalability/results_v1.0.0.json`) vs. `forma.privacy@0.3.0` (`19` modules, `287` relations; `benchmarks/scalability/results_v0.3.0.json`).
- **Observed behavior:**
  - While the deterministic gas consumption in LGPD operations remained bit-for-bit constant between `v0.7.1`, `v0.8.0` (`36` modules) and `v1.0.0` (`70` modules, `1.169` relations — `23.852` → `3.047.847` in Part A, `26.129` → `391.807` in Part B and `194.567` → `6.795.917` in Part C), the median wall time in `1` operation jumped from `97,15 ms` (`v0.3.0`, `19` modules) to `133,68 ms` (`v1.0.0`, `70` modules) and to `1131,40 ms` in the `100`-op tripartition.
  - This stems from the fact that every CLI invocation recompiles and reverifies all imported modules of the library from scratch.
- **Expected resolution in Layer 0:** verified-IR cache / precompiled artifact associated with the sealed package (keeping deterministic verification semantics), without altering the behavior or the modularization of the `.fsl` sources of `FormaPrivacy`.

---

## `CL-09` — Layer 0 lexer reserves `in` as a keyword in module paths — `OPEN (LAYER 0 LEXER)`

- **Owning component:** `guilhermeleste/FormaSL` (lexer / parser of module identities in `.fsl`).
- **Reproduction baseline:** `FormaSL master @ dc918e144` during the implementation of the India profile (DPDP Act 2023) in `v0.9.3`.
- **Minimal executable counterexample (3 `.fsl` lines):**
  ```fsl
  module forma::privacy::in::dpdp {
      content InProbe
  }
  ```
- **Observed vs. expected behavior:** the lexer interprets the segment `in` as a language keyword instead of a valid module identifier, preventing the ISO-3166-1 alpha-2 pattern (`forma::privacy::in::*`) in symmetry with `br`, `eu`, `cn`, `us`, `uk`, `jp` and `ca`.
- **Clean workaround adopted in FormaPrivacy (Layer 1A):** consistent use of the ISO-3166-1 alpha-3 code **`ind`** throughout the Indian profile (`forma::privacy::ind::dpdp::{sources, governance, sdf_transfers, diagnostics, resilience}` and target `[targets.ind_dpdp]`), preserving standard syntax without any change to the compiler.
