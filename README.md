# FormaPrivacy — public audit edition (`forma.privacy` v1.1.1)

> **Licença / License:** esta edição pública é **CC BY-NC-ND 4.0** — publicada **exclusivamente
> para avaliação e auditoria** (leia, copie, execute, analise para esse fim; proibidos uso
> comercial e derivados; outros usos exigem licença escrita separada; texto legal integral em
> [LICENSE](LICENSE)). **License:** this public edition is **CC BY-NC-ND 4.0**, published
> **exclusively for evaluation and audit** (read/copy/execute/analyze for that purpose; no
> commercial use, no derivatives; any other use requires a separate written license; full legal
> text in [LICENSE](LICENSE)). A biblioteca semântica formaliza recortes estruturais de regimes de
> privacidade para análise e engenharia; não constitui assessoria nem certificação jurídica. / This
> semantic library formalizes structural slices of privacy regimes for analysis and engineering; it
> is not legal advice and not certification. *(The upstream private lineage records Apache-2.0 for
> the library itself; see [docs/PROVENANCE.md](docs/PROVENANCE.md) for the licensing of this
> edition.)*

> **EN.** This is the public, audit-oriented edition of **FormaPrivacy**: a computable, versioned,
> reusable semantic library that formalizes the *structural* slices of ten personal-data protection
> regimes (Brazil LGPD/ANPD, Brazil ECA Digital, EU GDPR, China PIPL, California CCPA/CPRA, UK
> GDPR/DUAA 2025, Japan APPI, India DPDP, Canada PIPEDA, Quebec Law 25) in **FormaSL** — a
> declarative semantic language in which laws become typed rules, executable gates, and auditable
> authorizations. The library contains **no Rust code, no runtime, no database and no application**:
> it declares *what privacy compliance means* in machine-checkable form, and the FormaSL engine
> computes queries, inferences, hypothetical simulations and authorization verdicts over that
> declaration. This edition was published for independent review: the semantic corpus is
> byte-identical to the maintainer's release tree; only maintainer-local absolute paths in benchmark
> scripts and this README were sanitized (see [docs/PROVENANCE.md](docs/PROVENANCE.md)).

> **PT.** Esta é a edição pública e auditável do **FormaPrivacy**: biblioteca semântica computável,
> versionada e reutilizável que formaliza os recortes *estruturais* de dez regimes de proteção de
> dados pessoais em **FormaSL** — linguagem semântica declarativa na qual a lei vira regra tipada,
> porta executável e autorização auditável. A biblioteca **não contém Rust, runtime, banco de dados
> ou aplicação**: ela declara *o que significa conformidade* em forma mecanicamente verificável, e o
> motor FormaSL computa consultas, inferências, simulações hipotéticas e vereditos de autorização
> sobre essa declaração. Nesta edição, o corpus semântico é byte-idêntico à árvore de release do
> mantenedor; apenas caminhos absolutos locais em scripts de benchmark e este README foram
> sanitizados (ver [docs/PROVENANCE.md](docs/PROVENANCE.md)).

---

## English

### What this is, in one paragraph

FormaPrivacy encodes each privacy regime as FormaSL *theories, relations, typed policies and
parameterized gates*: a processing operation is described by facts (data, purposes, legal bases,
rights requests, transfers, incidents, children's exposure…), and the library derives — strictly
and fail-closed — whether an operation is `Admissible`, `SubstantivelyImpeded`, or
`EpistemicallyIndeterminate`, which obligation fired, which transfer route is valid, whether an
erasure request cascades, and whether an authority may authorize an action. Substantive legal
judgments (fines, proportionality balancing, regulator discretion) are deliberately **not**
simulated: they enter only as externally *admitted, situated evidence* (`AdmittedAssessment`) with
verified standing. The library is a semantic substrate for engineering and auditing.

### How it is organized

| Area | Path | What it holds |
|---|---|---|
| Agnostic core | `sources/forma/privacy/core/`, `rules/` | Roles, personal data, processing, legal bases, disclosure, lifecycle; jurisdiction-independent evaluation rules. |
| 10 regime profiles | `sources/forma/privacy/{br,eu,cn,us,uk,jp,ind,ca}/` | Per-regime modules: sources, legal bases/governance, rights/transfers, diagnostics, resilience — including ANPD resolutions `CD 02/2022`, `Enunciado 01/2023`, `CD 15/18/19/2024`, `CD 32/2026` and the EU adequacy decision for Brazil (`Decisão UE 2026/179`). |
| Cross-cutting | `diagnostics/`, `impact/`, `obligations/`, `resilience/` | Tripartition diagnostics, erasure-cascade impact, net obligations, single-point normative dependencies. |
| Reference realization | `realizations/` | `.fsp` plans binding the semantics to named platform engines + one negative falsifier. |
| Executable examples | `examples/` | Learning ladder `p00`–`p10` + domain fixtures (health, education AI, global multi-jurisdiction SaaS). |
| Verification | `tests/` | Root suite, witness package, **24-surface adversarial battery**, randomized property harness. |
| Empirical evidence | `benchmarks/` | Scalability (`v0.2.1`→`v1.0.0`), synthetic stress (`50.000` cases), adversarial red-team (`58` PoCs + fuzz). |
| Normative docs | `docs/` (+ English mirrors in `docs/en/`) | Semantic contract, coverage matrix, ceiling ledger, roadmap, fact-shape ingestion guide. |

Scale at a glance (self-verifiable on this tree): **70 `.fsl` source modules**, **163 `Check…`
inference gates** and **69 `Authorize…` gates** (`grep -c` of `infer`/`authorize` declarations under
`sources/`), **24 adversarial test surfaces** (`tests/adversarial/sources/`). The library's
documented internal coordinates (e.g. **1,169 relations**, **297 `premise_origin :
$consequence_only`**, **62 typed policies**, measured over the sealed v1.0.0 IR) are recorded in
[`docs/COVERAGE-MATRIX.md`](docs/COVERAGE-MATRIX.md) and the version log in `docs/ROADMAP.md`.

### Verification record (what an auditor can rely on)

- **841 native declarative cases pass** (`80` modules accepted across 4 manifests; includes the
  `adv_v110_redteam_remediation` suite `25/25`) — `formasl test` (evidence:
  `benchmarks/synthetic/STRESS-REPORT-v1.1.1.md`, cross-checked by the maintainer on this public
  tree, 22-12-2026 — see [docs/PROVENANCE.md](docs/PROVENANCE.md)).
- **Adversarial red-team, v1.1.1: `58/58 DEFENDED`, 0 exploits, 0 engine errors** — the same 58
  proof-of-concept attacks were `58/58 EXPLOIT_CONFIRMED` at v1.0.0 and were remediated **in the
  `.fsl` semantics** (not patched around); 100 randomized fuzz trials produce **0 anomalies**
  (`7` anomalies at v1.0.0 → `0` at v1.1.1). Raw results:
  `benchmarks/redteam/results_redteam_v1.1.1.json`; v1.0.0 baseline:
  [`benchmarks/redteam/REDTEAM-REPORT-v1.0.0.md`](benchmarks/redteam/REDTEAM-REPORT-v1.0.0.md).
- **Performance hardening evidence**: red-team battery GAS-01 runs `42,2×` faster and `4,4×` leaner
  in RAM at equal semantics; GAS-02 `5,0×` faster and `-34,1%` gas
  (`benchmarks/redteam/results_redteam_v1.1.1.json`).
- **Scale stability**: zero gas overhead growing from `36` to `70` regime modules
  (`benchmarks/scalability/`); `50.000`-case synthetic stress with exact reconciliation
  (`benchmarks/synthetic/`).
- **LLM comparison experiment**: `benchmarks/synthetic/benchmark_llm_vs_formasl.py` +
  `results_llm_vs_formasl_500_v1.0.0.json` (500 cases, deterministic engine vs. LLM baseline).
- **Property testing**: 5 safety invariants × randomized trials
  (`tests/property/verify_invariants.py`).
- **Immutable release coordinates**: sealed digest per version — `1.0.0`
  `sha256:4ee9eaca6692618cf06dda0eba1b29ed2a21711f106ad882ef4512883ba8ef2f`, `1.1.1`
  `sha256:0662cd4e0c9f7e8873d8b84b49104338bf26b1916fbc69f17e8e47783eeeadfc` (full table in
  [docs/PROVENANCE.md](docs/PROVENANCE.md)).

### What is claimed vs. what is not

- **Claimed**: executable formalization of *structural slices* of the ten regimes. The
  [coverage matrix](docs/COVERAGE-MATRIX.md) marks every topic `MODELADO` /
  `PARCIALMENTE_MODELADO` / `EXCLUIDO` and names the pinned statute/instrument per profile.
- **Not claimed**: full coverage of any regime; legal advice; certification; substitution for an
  ANPD/DPA/court judgment. Substantive legal assessment enters only as qualified external evidence
  admitted through standing-checked gates.
- **Known limits are public**: the [ceiling ledger](docs/CEILING-LEDGER.md) records every
  reproduced toolchain/semantic limitation (`CL-00`–`CL-09`) with a minimal executable
  counterexample and the owning ecosystem component — a deliberate honesty protocol: no parallel
  infrastructure is built to hide ceilings.

### Reading order for an evaluator

1. [`docs/en/SEMANTIC-CONTRACT.md`](docs/en/SEMANTIC-CONTRACT.md) — invariants and the typing principle.
2. [`docs/en/COVERAGE-MATRIX.md`](docs/en/COVERAGE-MATRIX.md) — exactly what is modeled per regime.
3. [`docs/en/CEILING-LEDGER.md`](docs/en/CEILING-LEDGER.md) — reproduced limits and their status.
4. [`docs/en/REDTEAM-REPORT-v1.0.0.md`](docs/en/REDTEAM-REPORT-v1.0.0.md) + [`benchmarks/redteam/`](benchmarks/redteam/) — how it was attacked, how it was defended, how it was retested at v1.1.1.
5. [`docs/en/FACT-SHAPES.md`](docs/en/FACT-SHAPES.md) — how a real system feeds facts into the library.
6. [`docs/en/ROADMAP.md`](docs/en/ROADMAP.md) — the version-by-version evolution record.

### Reproducing (toolchain note)

Commands run from the repository root with the `formasl` CLI (package `formasl-cli`, repository
`guilhermeleste/FormaSL` — **currently private**; request a binary from the maintainer). The
semantic corpus and every `*.test.toml` case are fully readable and hand-auditable without any
tool.

```bash
# 1. static elaboration: package + every declared target (16 target sets in forma.toml)
formasl check --package --locked
for t in core rules br diagnostics obligations resilience eu cn us_ca uk jp \
         ind_dpdp ca_pipeda ca_qc_law25 br_eca_digital all; do
  formlas check --target "$t"
done

# 2. full declarative battery (root, witness, examples, adversarial manifests)
formasl test --locked
formasl test --manifest-path tests/witness/forma.toml
formasl test --manifest-path examples/forma.toml
formasl test --manifest-path tests/adversarial/forma.toml

# 3. randomized property harness (5 invariants x 20 trials = 100 trials)
python3 -B tests/property/verify_invariants.py --formasl "$(command -v formlas)" --seed 20261205 --trials 20

# 4. package seal + independent verify
formasl package seal
formasl package verify target/forma/releases/<digest printed by seal>
```

> **Seal-digest caveat (honest disclosure).** Unlike the FormaSL *content* (byte-identical here),
> a release digest also folds in per-source references recorded in `.forma/source-ledger.json`,
> which this repository does **not** track. A fresh `package seal` on this public tree therefore
> succeeds but may print a different digest than the recorded v1.1.1 release id; equality of the
> *elaborated semantic subject* is verified by `check`/`test`, which are content-determined. The
> recorded digests remain the canonical coordinates of the campaign seals
> ([docs/PROVENANCE.md](docs/PROVENANCE.md)).

### Relationship to the private development repository

`guilhermeleste/forma-privacy` (private) is the development lineage (campaign process, CI). This
public edition carries the released artifact: `forma.toml`/`forma.lock` (v1.1.1), the complete
`sources/` (70 `.fsl` modules), `realizations/`, `examples/`, `tests/`, `benchmarks/` and `docs/`
(Portuguese originals + English mirrors in `docs/en/`). Excluded: `.github/` (private CI runners).
Edited: maintainer-local absolute paths in benchmark scripts/results and this README. Verification
procedure and per-file SHA-256 manifest: [docs/PROVENANCE.md](docs/PROVENANCE.md).

---

## Português

### O que é isto, em um parágrafo

O FormaPrivacy codifica cada regime de privacidade como *teorias, relações, políticas tipadas e
portas parametrizadas* em FormaSL: uma operação de tratamento é descrita por fatos (dados,
finalidades, bases legais, pedidos de direitos, transferências, incidentes, exposição de
crianças…), e a biblioteca deriva — de forma estrita e fail-closed — se a operação é `Admissible`,
`SubstantivelyImpeded` ou `EpistemicallyIndeterminate`, qual obrigação disparou, qual rota de
transferência é válida, se um pedido de eliminação cascateia e se uma autoridade pode autorizar uma
ação. Juízos jurídico-materiais (multas, ponderação de proporcionalidade, discricionariedade de
agências) **não** são simulados deliberadamente: ingressam apenas como evidência externa
*admitida e situada* (`AdmittedAssessment`) com legitimidade verificada. A biblioteca é um substrato
semântico para engenharia e auditoria.

### Como está organizado

| Área | Caminho | Conteúdo |
|---|---|---|
| Núcleo agnóstico | `sources/forma/privacy/core/`, `rules/` | Papéis, dado pessoal, tratamento, bases legais, divulgação, ciclo de vida; regras de avaliação independentes de jurisdição. |
| 10 perfis de regime | `sources/forma/privacy/{br,eu,cn,us,uk,jp,ind,ca}/` | Módulos por regime: fontes, bases legais/governança, direitos/transferências, diagnósticos, resiliência — incluindo resoluções ANPD `CD 02/2022`, `Enunciado 01/2023`, `CD 15/18/19/2024`, `CD 32/2026` e a Decisão de adequação UE 2026 para o Brasil. |
| Transversais | `diagnostics/`, `impact/`, `obligations/`, `resilience/` | Diagnóstico por tripartição, impacto de eliminação em cascata, obrigações líquidas, dependências normativas de ponto único. |
| Realização de referência | `realizations/` | Planos `.fsp` vinculando a semântica a motores nomeados da plataforma + 1 falseador negativo. |
| Exemplos executáveis | `examples/` | Escada pedagógica `p00`–`p10` + fixtures de domínio (saúde, IA educacional, SaaS global multinjurisdição). |
| Verificação | `tests/` | Suíte raiz, pacote testemunha, **bateria adversarial em 24 alvos** e verificador aleatorizado de propriedades. |
| Evidência empírica | `benchmarks/` | Escalabilidade (`v0.2.1`→`v1.0.0`), estresse sintético (`50.000` casos) e red-team adversarial (`58` PoCs + fuzz). |
| Documentos normativos | `docs/` (espelhos em inglês em `docs/en/`) | Contrato semântico, matriz de cobertura, registro de limites, roadmap e guia de ingestão de fatos. |

Escala auto-verificável nesta árvore: **70 módulos `.fsl`**, **163 portas `Check…`** e **69 portas
`Authorize…`** (`grep -c` das declarações `infer`/`authorize` sob `sources/`), **24 superfícies
adversariais** (`tests/adversarial/sources/`). As coordenadas internas documentadas da biblioteca
(p.ex. **1.169 relações**, **297 `premise_origin : $consequence_only`**, **62 políticas tipadas**,
medidas sobre o IR selado da v1.0.0) estão em [`docs/COVERAGE-MATRIX.md`](docs/COVERAGE-MATRIX.md)
e no log versionado de [`docs/ROADMAP.md`](docs/ROADMAP.md).

### Registro de verificação (no que o auditor pode se apoiar)

- **841 casos declarativos nativos aprovados** (`80` módulos aceitos em 4 manifestos; inclui a
  suíte `adv_v110_redteam_remediation` `25/25`) — `formasl test` (evidência:
  `benchmarks/synthetic/STRESS-REPORT-v1.1.1.md`, reconfirmada pelo mantenedor nesta árvore pública
  em 22/12/2026 — ver [docs/PROVENANCE.md](docs/PROVENANCE.md)).
- **Red-team adversarial, v1.1.1: `58/58 DEFENDED`, 0 exploits, 0 erros de engine** — os mesmos 58
  proof-of-concept eram `58/58 EXPLOIT_CONFIRMED` na v1.0.0 e foram remedados **na semântica
  `.fsl`** (não contornados); 100 ensaios de fuzz aleatorizados produzem **0 anomalias** (`7` na
  v1.0.0 → `0` na v1.1.1). Resultados brutos em `benchmarks/redteam/results_redteam_v1.1.1.json`.
- **Endurecimento de desempenho**: bateria GAS-01 roda `42,2×` mais rápido e com `4,4×` menos RAM
  sob semântica igual; GAS-02 `5,0×` mais rápido e `-34,1%` gás.
- **Estabilidade de escala**: sobrecarga nula de gás ao crescer de `36` para `70` módulos de regime
  (`benchmarks/scalability/`); estresse sintético de `50.000` casos com reconciliação exata.
- **Experimento comparativo LLM**: `benchmarks/synthetic/benchmark_llm_vs_formasl.py` +
  `results_llm_vs_formasl_500_v1.0.0.json` (500 casos, motor determinístico vs. baseline LLM).
- **Teste por propriedades**: 5 invariantes de segurança × ensaios aleatorizados
  (`tests/property/verify_invariants.py`).
- **Coordenadas de release imutáveis**: selo por versão — `1.0.0`
  `sha256:4ee9eaca…`, `1.1.1` `sha256:0662cd4e…` (tabela completa em
  [docs/PROVENANCE.md](docs/PROVENANCE.md)).

### O que é alegado vs. o que não é

- **Alegado**: formalização executável de *recortes estruturais* dos dez regimes. A
  [matriz de cobertura](docs/COVERAGE-MATRIX.md) marca cada tema como `MODELADO` /
  `PARCIALMENTE_MODELADO` / `EXCLUIDO` e nomeia a norma instrumental pinada de cada perfil.
- **Não alegado**: cobertura integral de qualquer regime; assessoria jurídica; certificação;
  substituição de ANPD/autoridade/tribunal. Juízo material entra apenas como evidência externa
  qualificada admitida por portas com legitimidade verificada.
- **Limites conhecidos são públicos**: o [registro de limites](docs/CEILING-LEDGER.md) documenta
  cada insuficiência de toolchain/semântica reproduzida (`CL-00`–`CL-09`) com contraexemplo mínimo
  executável e componente dono — protocolo deliberado de honestidade: nenhuma infraestrutura paralela
  é criada para mascarar tetos.

### Ordem de leitura para o avaliador

Os documentos originais em português (`docs/*.md`) são autoritativos; espelhos completos em inglês
estão em `docs/en/`. A sequência recomendada é a mesma da seção English acima.

### Reprodução (nota de toolchain)

Os comandos da seção English executam sem alteração de semântica nesta raiz. A CLI `formasl`
(pacote `formasl-cli`, repositório `guilhermeleste/FormaSL`) é **ainda privada**; solicite o binário
ao mantenedor. O corpus semântico e todos os casos `*.test.toml` são legíveis e auditáveis à mão
sem nenhuma ferramenta. **Averiguação honesta sobre selos**: o digest de release incorpora as
referências de fonte do `.forma/source-ledger.json`, que este repositório não rastreia; um
`package seal` novo nesta árvore pública pode digerar outro valor — a igualdade do *sujeito
semântico elavorado* é verificada por `check`/`test`, que são determinados pelo conteúdo. Os digests
registrados permanecem as coordenadas canônicas dos selos de campanha.

### Relação com o repositório privado de desenvolvimento

`guilhermeleste/forma-privacy` (privado) é a linhagem de desenvolvimento (processo de campanha, CI).
Esta edição pública carrega o artefato liberado: `forma.toml`/`forma.lock` (v1.1.1), os `sources/`
completos (70 módulos `.fsl`), `realizations/`, `examples/`, `tests/`, `benchmarks/` e `docs/`.
Excluído: `.github/` (runners de CI privados). Editado: caminhos absolutos locais em
scripts/resultados de benchmark (`$REPO_ROOT`, `$FORMASL_BIN`) e este README. Verificação e
manifesto por arquivo: [docs/PROVENANCE.md](docs/PROVENANCE.md).
