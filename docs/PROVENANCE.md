# Proveniência desta edição pública / Provenance of this public edition

**EN** — This document records where the published content comes from, what was changed for
publication, and how an auditor can re-verify the release coordinates.

**PT** — Este documento registra a origem do conteúdo publicado, o que foi alterado para a
publicação e como o auditor pode reverificar as coordenadas de release.

## Origem / Origin

| Field | Value |
|---|---|
| Source repository | `guilhermeleste/forma-privacy` (private, development lineage) |
| Source branch / commit | `master` @ `bcaa167` (release tree `d6ee541` = `release(v1.1.1)`, 2026-12-08) |
| Package | `forma.privacy` **v1.1.1** (`forma.toml`), lockfile `forma.lock` |
| Lock semantic-basis | `f5caea8468abd391f2a6736d8c639b30d1f908a2` |
| Lock stdlib-provider-digest | `sha256:7c086881d332d57a94136af6c326b1383189d6531c38d700740e78f2ca24e4cc` |
| Documented FormaSL base | `master @ dc918e144` (Emenda Normativa 51 + ondas estruturais 1–4) |
| License (this public edition) | **CC BY-NC-ND 4.0** — evaluation/audit purpose grant, full text in `LICENSE` (notice + canonical legal code). The upstream private repository records Apache-2.0 for the library; that reference remains in the untouched normative documents (`docs/*.md`, `docs/en/*.md`); the LICENSE file of **this** edition was changed on 2026-12-22 per owner decision (evaluation-only publication). Copies distributed under the earlier Apache reference within that same day retain those terms; all current and future copies of this edition are CC BY-NC-ND 4.0. |

## O que foi publicado / What was published

Included, byte-identical to `origin/master`: all `sources/` (70 `.fsl`), `realizations/`,
`examples/`, `tests/` (root + witness + adversarial + property), `forma.toml`, `forma.lock`,
`docs/` (Portuguese originals), `benchmarks/` scripts and raw result JSONs, `LICENSE`, `.gitignore`.

Excluded: `.github/` (private CI runners and executor identifiers).

Added by this edition: `README.md` (rewritten bilingually), `docs/en/` (six full English mirrors of
the Portuguese normative documents), `docs/PROVENANCE.md` (this file), `MANIFEST.sha256`
(per-file SHA-256 for every published file except the manifest itself).

## Edições de sanitização / Sanitization edits

Only maintainer-local absolute paths were edited, in exactly these files (all other files are
byte-identical — verified by recursive diff against a fresh `git archive`):

| File | Edit |
|---|---|
| `tests/property/verify_invariants.py` | default paths → `$FORMASL_BIN` / `$REPO_ROOT` placeholders |
| `benchmarks/redteam/REDTEAM-REPORT-v1.0.0.md` | local binary path → `$FORMASL_BIN` |
| `benchmarks/redteam/run_redteam_suite.py` | same |
| `benchmarks/scalability/README.md` | same |
| `benchmarks/synthetic/README.md` | same |
| `benchmarks/synthetic/stress_dataset_max.py` | same |
| `benchmarks/synthetic/benchmark_llm_vs_formasl.py` | same |
| `benchmarks/synthetic/results_stress_max_v1.1.1.json` | recorded release path → `$REPO_ROOT/…` (digest values unchanged) |
| `README.md` | fully replaced by this edition's bilingual README |

No semantic, declarative, benchmark-result-numeric or legal content was modified.

## Coordenadas de release seladas / Sealed release coordinates

Recorded at sealing time in the development repository (canonical coordinates of the campaign):

| Version | Digest (`sha256:…`) | FormaSL base |
|---|---|---|
| `0.1.0` | `e2a4484f5757ab314f701949be2aa860e617bdd3ccfc16c15fa374f2669bc549` | `master @ 043d44a17` |
| `0.2.0` | `336be5323129bed212e5696bc8e503c291b8704df5bc5f67afedc2ed83f91a94` | `feat/cl05-contains-bound @ d0537cf66` |
| `0.2.1` | `bf11e54464fb47e15dd7f5abfa666fd6eb1e45f26613251204e24c5bece2d950` | `feat/cl05-contains-bound @ d0537cf66` |
| `0.3.0` | `27f773bea9e65d852fd9ea2860c412bf4a8d2caa628693ff1285a3a3bea9293c` | `master @ dc918e144` |
| `0.7.0` | `dc0701acefa0bfd5f8f2cf2e5a4992d4593ecd7fab0be19e20ede0e9411ff249` | `master @ dc918e144` |
| `0.7.1` | `5fd681d99f0fedf7c4b473d1ab334b9e056066ea889beb8c48231ac169b796de` | `master @ dc918e144` |
| `0.8.0` | `c7d91907784d5f702f4f5c7e15fd92ee005ad1a40feba34b63bc2f5b37e38339` | `master @ dc918e144` |
| `0.8.1` | `816bca6cca2c15747171a6e9436721657b0568cb87455f752ceaad478ad9c4d2` | `master @ dc918e144` |
| `0.9.0` | `15220cd9292cb8bd8bc34143752f337af21ae82676e465bd0cf6e27f79718465` | `master @ dc918e144` |
| `0.9.1` | `87572ac6925c227841307f07b110df369f2a03cecb0b74adb73706db69663b84` | `master @ dc918e144` |
| `0.9.2` | `726d4e51080485780fc3330efbe78aaafe7f2638d672e2ea46ba42e57ae4024a` | `master @ dc918e144` |
| `0.9.3` | `4dd19bea279a289ded3dcca88ec2d729a7803b74f436ba8196fea5fc31994b3c` | `master @ dc918e144` |
| `0.9.4` | `73e0fd60db78ae23abfa91a07cc5a566dab09b47323e28421d5852c010bc400e` | `master @ dc918e144` |
| `1.0.0` | `4ee9eaca6692618cf06dda0eba1b29ed2a21711f106ad882ef4512883ba8ef2f` | `master @ dc918e144` |
| `1.1.1` | `0662cd4e0c9f7e8873d8b84b49104338bf26b1916fbc69f17e8e47783eeeadfc` | pin `f5caea84…` (see `forma.lock`) |

**Seal reproducibility caveat.** A FormaSL release digest folds in the per-source URN references
recorded in `.forma/source-ledger.json` (proven operationally when auditing the sister package
[`forma-agent-harness`](https://github.com/guilhermeleste/forma-agent-harness), whose ledger is
published). The development repository does **not** track `.forma/` for `forma.privacy`; therefore
a fresh `formasl package seal` on this public tree may print a different digest than the table
above. Content equality of the elaborated semantic subject is what `check`/`test` establish, and
those are content-determined.

## Reexecução registrada / Recorded re-execution

Maintainer re-run on **this published tree**, 2026-12-22, with the `formasl` CLI built from
`FormaSL@dc918e144` (the documented FormaSL base; binary stored reproducibly, `rustc 1.99.1`):

| Gate | Command | Result |
|---|---|---|
| Static elaboration | `formasl check --package --locked` | **80/80 `ACCEPTED`**, exit 0 |
| Root suite | `formasl test --locked` | 2/2 pass |
| Witness package | `formasl test --manifest-path tests/witness/forma.toml --locked` | 12/12 pass |
| Executable examples | `formasl test --manifest-path examples/forma.toml --locked` | 198/198 pass |
| Adversarial battery (24 surfaces) | `formasl test --manifest-path tests/adversarial/forma.toml --locked` | **629/629 pass**, 0 fail |
| **Total declarative cases** | sum of the four suites above | **841/841 pass** — exactly the v1.1.1 recorded figure |
| Property harness | `python3 tests/property/verify_invariants.py --seed 20261205 --trials 20` | **5/5 invariants, 100/100 randomized trials** |
| Seal (fresh ledger) | `formasl package seal` | `sealed sha256:8f8e54918426aa0eb0f33d24a9c7b18771cae0149a308c5a4f515b294c8f1ca2` — **differs** from the recorded `0662cd4e…`, as expected: this tree does not track `.forma/source-ledger.json`, so source URNs were regenerated. Content identity is established by `check`/`test` above (all 841 cases), which are content-determined. |

Publication note: the four Python harnesses previously contained maintainer-local absolute default
paths; they were rewritten to resolve at runtime (`$REPO_ROOT` / `$FORMASL_BIN` environment
overrides, otherwise script-relative repository root) and re-verified working (property harness
100/100 on this tree). Markdown files and result JSONs keep the `$REPO_ROOT`/`$FORMASL_BIN`
placeholders only as prose.

## Como verificar / How to verify

```bash
# 1. per-file manifest of this published tree
sha256sum -c MANIFEST.sha256

# 2. semantic content: any FormaSL >= dc918e144 CLI (request from maintainer while private)
formasl check --package --locked && formlas test --locked

# 3. cross-check the sanitization claim: clone the private tree, re-apply the nine documented
#    path replacements, and diff -r against this repository; diff must be empty.
```
