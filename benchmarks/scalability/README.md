# FormaPrivacy — Benchmark Exploratório de Escalabilidade (`v1.0.0` e Histórico `v0.8.0` / `v0.7.1` / `v0.7.0` / `v0.3.0` / `v0.2.1`)

Este diretório versiona o *harness* reprodutível ([bench_scalability.py](bench_scalability.py)) e os dados brutos da caracterização exploratória de escalabilidade sobre o pacote selado `forma.privacy@1.0.0` ([results_v1.0.0.json](results_v1.0.0.json)), além das séries históricas `v0.8.0` ([results_v0.8.0.json](results_v0.8.0.json)), `v0.7.1` ([results_v0.7.1.json](results_v0.7.1.json)), `v0.7.0` ([results_v0.7.0.json](results_v0.7.0.json)), `v0.3.0` ([results_v0.3.0.json](results_v0.3.0.json)) e `v0.2.1` ([results_v0.2.1.json](results_v0.2.1.json)).

Na `v1.0.0`, o benchmark preserva integralmente a **Parte A** (operações `1`–`100` invocando diretamente `AuthorizeLgpdOperation --arg op=$op_0`), a **Parte B** (profundidade de linhagem `1`–`10` saltos invocando `AuthorizeLgpdOperation --arg op=$op_ok`) e a **Parte C** sobre `[targets.diagnostics]` (`BatchDiagnosticsTripartition` verificando precisão exata na tripartição `Admissible / SubstantivelyImpeded / EpistemicallyIndeterminate` em `10`, `50` e `100` operações).

## Comando de Reprodução (`v1.0.0`)

```bash
python3 -B benchmarks/scalability/bench_scalability.py \
  $FORMASL_BIN \
  $REPO_ROOT/target/forma/releases/sha256:4ee9eaca6692618cf06dda0eba1b29ed2a21711f106ad882ef4512883ba8ef2f \
  --runs 3 \
  --json-out benchmarks/scalability/results_v1.0.0.json
```

## Metadados do Ambiente (`results_v1.0.0.json`)

| Parâmetro | Valor registrado |
| --- | --- |
| Timestamp UTC | `2026-12-08T18:56:44Z` |
| Plataforma | `Linux-7.0.0-48-generic-x86_64-desconhecido-with-glibc2.43` |
| Kernel | `7.0.0-48-generic` |
| CPU | `13th Gen Intel(R) Core(TM) i7-13620H` (`16` CPUs lógicos) |
| Python | `3.14.4` |
| CLI | `formasl 0.1.0` (binário `--release` de `FormaSL master @ dc918e144`) |
| Pacote selado | `forma.privacy@1.0.0` (`sha256:4ee9eaca6692618cf06dda0eba1b29ed2a21711f106ad882ef4512883ba8ef2f`) |
| Provider `stdlib` | `sha256:7c086881d332d57a94136af6c326b1383189d6531c38d700740e78f2ca24e4cc` |
| Repetições por ponto | `N = 3` (`median`, `min`, `max` + todas as execuções brutas no JSON) |

## Parte A — Escala por Quantidade de Operações (`1` a `100` ops, `v1.0.0`)

| Ops | `Batch` med (ms) [min–máx] | `AuthorizeLgpdOperation` med (ms) [min–máx] | RSS `Batch` med (MB) | RSS `Auth` med (MB) | Gás `Batch` | Precisão | Status |
| ---: | :---: | :---: | ---: | ---: | ---: | :---: | :---: |
| 1 | `133.68` [`128.46–136.29`] | `139.85` [`135.87–140.01`] | `18.93` | `19.09` | `23.852` | `1 / 1` | `GRANTED` |
| 10 | `176.35` [`171.63–181.64`] | `188.26` [`188.26–205.22`] | `21.11` | `21.25` | `107.007` | `5 / 5` | `GRANTED` |
| 25 | `285.68` [`283.12–299.31`] | `277.87` [`267.81–345.83`] | `31.93` | `32.36` | `330.522` | `13 / 13` | `GRANTED` |
| 50 | `467.92` [`465.42–497.06`] | `522.65` [`481.91–554.51`] | `51.63` | `51.47` | `940.047` | `25 / 25` | `GRANTED` |
| 100 | `1037.89` [`1003.11–1088.81`] | `1011.19` [`997.21–1098.50`] | `89.39` | `89.38` | `3.047.847` | `50 / 50` | `GRANTED` |

## Parte B — Escala por Profundidade de Linhagem (`1` a `10` saltos lineares, `v1.0.0`)

| Saltos | `Infer` med (ms) [min–máx] | `AuthorizeLgpdOperation` med (ms) [min–máx] | RSS `Infer` med (MB) | RSS `Auth` med (MB) | Gás `Infer` | Status |
| ---: | :---: | :---: | ---: | ---: | ---: | :---: |
| 1 | `142.82` [`122.80–158.46`] | `161.73` [`142.58–162.60`] | `19.05` | `18.96` | `26.129` | `GRANTED` |
| 3 | `137.73` [`127.75–140.37`] | `140.38` [`135.18–167.43`] | `19.02` | `19.09` | `65.516` | `GRANTED` |
| 5 | `138.51` [`129.23–138.95`] | `146.10` [`140.79–163.90`] | `19.08` | `18.88` | `123.172` | `GRANTED` |
| 8 | `149.79` [`140.48–163.44`] | `168.42` [`143.22–174.05`] | `18.98` | `19.06` | `258.136` | `GRANTED` |
| 10 | `145.94` [`143.77–160.87`] | `168.63` [`163.23–169.61`] | `18.94` | `19.27` | `391.807` | `GRANTED` |

## Parte C — Tripartição Diagnóstica de Portfólio (`10`, `50` e `100` ops, `v1.0.0`)

Carga mista distribuída igualmente entre **Admissível** (`i mod 3 == 0`), **Substancialmente Impedida** por desvio de finalidade (`i mod 3 == 1`) e **Epistemicamente Indeterminada** por omissão de `$UniverseOperationPurposes` (`i mod 3 == 2`), avaliada via `BatchDiagnosticsTripartition` com 3 metas simultâneas (`LgpdOperationDiagnosedAdmissible`, `LgpdOperationSubstantivelyImpeded`, `LgpdOperationEpistemicallyIndeterminate`):

| Ops | `Diag` med (ms) [min–máx] | RSS med (MB) | Gás `Diag` | Tripartição (`Adm / Imp / Ind`) |
| ---: | :---: | ---: | ---: | :---: |
| 10 | `208.58` [`205.16–233.88`] | `22.47` | `194.567` | `4 / 3 / 3` |
| 50 | `548.48` [`506.07–564.70`] | `54.87` | `1.992.401` | `17 / 17 / 16` |
| 100 | `1131.40` [`1114.64–1228.19`] | `95.71` | `6.795.917` | `34 / 33 / 33` |

## Síntese Empírica (`v0.8.0` → `v1.0.0` e Referências `CL-06` / `CL-08`)

- **Sobrecarga marginal zero em gás ao praticamente dobrar a biblioteca (`36` → `70` módulos):** embora o pacote selado tenha crescido de `36` módulos / `563` relações (`v0.8.0`) para **`70` módulos / `1.169` relações** (`v1.0.0`, incorporando `uk::gdpr`, `jp::appi`, `ind::dpdp`, `ca::pipeda`, `ca::qc::law25`, `br::eca_digital` e paridade completa de diagnósticos e resiliência nas 10 jurisdições), o consumo determinístico de gás nas Partes A, B e C permaneceu **exatamente idêntico bit-a-bit** à `v0.8.0` e à `v0.7.1` (`23.852` → `3.047.847` na Parte A, `26.129` → `391.807` na Parte B e `194.567` → `6.795.917` na Parte C), com **`100%`** de precisão semântica em todas as escalas (`1/1`, `5/5`, `13/13`, `25/25`, `50/50`, `GRANTED` em Partes A–B e `4/3/3`, `17/17/16`, `34/33/33` na Parte C).
- **Latência e custos de Layer 0 (`CL-06` e `CL-08`):** os tempos medianos de parede em `v1.0.0` mantiveram-se próximos à `v0.8.0` (`133,68 ms` → `1037,89 ms` na Parte A, `142,82 ms` → `145,94 ms` na Parte B e `208,58 ms` → `1131,40 ms` na Parte C; RSS estável entre `18,93 MB` e `95,71 MB`), preservando integralmente o comportamento descrito em `CL-06` (equijoin $O(N^2)$ no avaliador Layer 0) e `CL-08` (piso fixo de carregamento/recompilação por invocação CLI em [CEILING-LEDGER.md](../../docs/CEILING-LEDGER.md)).
