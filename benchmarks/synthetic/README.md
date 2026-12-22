# FormaPrivacy — Geração Sintética em Escala com `NVIDIA-NeMo/DataDesigner`

Pipeline reprodutível de testes em escala e comparação empírica **LLM vs. Oráculo Formal** para os **10 perfis jurisdicionais e setoriais** da biblioteca selada `forma.privacy@1.0.0`, combinando amostradores estruturados e expressões oracle do [**NVIDIA NeMo Data Designer**](https://github.com/NVIDIA-NeMo/DataDesigner) (`data-designer==1.1.0`) com inferência paralela no `$FORMASL` e adjudicação comparativa via **NVIDIA NIM**.

```text
  NVIDIA-NeMo DataDesigner (`generate_dataset.py` — v2 combinatório)
     ├─ 10 perfis × 8 famílias de cenário (incl. 4 classes adversariais + transferências)
     └─ Amostradores + expressões determinísticas de oráculo (`--mode local` ou `--mode nvidia`)
            │
            ├──► Track A (50.000 casos): `compile_to_formasl.py` ──► `evaluate_scale.py` (12 workers, `forma.lock` compartilhado)
            │                                                        ├─ `BatchTripartition` (50.000/50.000 ops + 6.979/6.979 transferências)
            │                                                        └─ `Authorize*` estratificado (`150/150` ops + `20/20` transferências)
            │
            └──► Track B (500 casos estratificados): `benchmark_llm_vs_formasl.py`
                                                     ├─ Oráculo Formal `forma.privacy@1.0.0` (100% / 0 falsos deferimentos)
                                                     └─ Juiz LLM via NVIDIA NIM (`nvidia/nemotron-3.5-bolt-e4b`, dossiês sem vazamento)
```

---

## Onde Colocar sua Chave da API da NVIDIA (`NVIDIA_API_KEY`)

1. Copie o template [.env.example](.env.example) para `.env` **dentro desta pasta** (`benchmarks/synthetic/.env`, ignorado pelo `.gitignore` para nunca vazar credenciais no Git):

   ```bash
   cp benchmarks/synthetic/.env.example benchmarks/synthetic/.env
   ```

2. Edite **`benchmarks/synthetic/.env`** e insira sua chave obtida em `https://build.nvidia.com/`:

   ```dotenv
   NVIDIA_API_KEY=nvapi-SUA_CHAVE_AQUI
   NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1
   NVIDIA_MODEL=minimaxai/minimax-m3.1-flash
   ```

   *(Alternativamente, exporte `export NVIDIA_API_KEY=nvapi-SUA_CHAVE_AQUI` diretamente no shell antes de executar. Para o Track B, recomenda-se passar explicitamente `--nvidia-model nvidia/nemotron-3.5-bolt-e4b` se o `.env` apontar para outro modelo.)*

---

## Instalação & Validação de Schema

```bash
cd benchmarks/synthetic
uv sync
uv run python generate_dataset.py --validate-nvidia-config
```

---

## Pipeline v2: Matriz Combinatória (`10 × 8`)

O pipeline v2 cobre integralmente os **10 perfis** (`br_eca_digital`, `br_lgpd`, `ca_pipeda`, `ca_qc_law25`, `cn_pipl`, `eu_gdpr`, `ind_dpdp`, `jp_appi`, `uk_gdpr`, `us_ca_ccpa`) cruzados com **8 famílias combinatórias de cenário** geradas em [`generate_dataset.py`](generate_dataset.py) e compiladas para FormaSL em [`compile_to_formasl.py`](compile_to_formasl.py):

1. `baseline_ordinary` — tratamento ordinário (`Admissible` / `Impeded` / `Indeterminate`)
2. `sensitive_data` — dados sensíveis/especiais (saúde/biometria, requisitos estritos por jurisdição)
3. `minor_subject` — crianças e adolescentes (`child_under_13` / `teen_14_17`, verificação parental / ECA Digital)
4. `cross_border_transfer` — transferência internacional + portão `Authorize*Transfer*` (adequação/SCC/IDTA/PIP/CPCs)
5. `adv_fp_r01_rival_authority` — ataque `FP-R01`: comitê de organização rival sem `AuthorityStandingForParty` (`Indeterminate`)
6. `adv_assessment_reuse` — reuso espúrio de avaliação vinculada a outro alvo via `AssessmentBoundToTarget` (`Indeterminate`)
7. `adv_revoked_consent` — revogação temporal de consentimento prévia ao momento de avaliação (`Impeded`)
8. `adv_lineage_purpose_creep` — desvio de finalidade em derivação de linhagem multi-hop (`Impeded`)

[`evaluate_scale.py`](evaluate_scale.py) executa os lotes compilados em paralelo (`--workers 12`) compartilhando um `forma.lock` pré-resolvido contra o pacote selado `forma.privacy@1.0.0`.

---

## Track A — Estresse em Escala de `50.000` Casos ([results_scale_50k_v1.0.0.json](results_scale_50k_v1.0.0.json))

### Comandos de Reprodução (Track A)

```bash
cd benchmarks/synthetic

.venv/bin/python generate_dataset.py \
  --mode local \
  --num-records 50000 \
  --seed 20261209 \
  --out out/dataset_v2_50000.jsonl

.venv/bin/python compile_to_formasl.py \
  --input out/dataset_v2_50000.jsonl \
  --out-dir out/compiled_v2_50000 \
  --batch-size 50

.venv/bin/python evaluate_scale.py \
  --formasl $FORMASL_BIN \
  --sealed-pkg $REPO_ROOT/target/forma/releases/sha256:4ee9eaca6692618cf06dda0eba1b29ed2a21711f106ad882ef4512883ba8ef2f \
  --compiled-dir out/compiled_v2_50000 \
  --workers 12 \
  --gas 50000000 \
  --authorize-mode stratified \
  --json-out results_scale_50k_v1.0.0.json
```

### Resumo Global — Track A (`v1.0.0`, `12` workers, `2026-12-08T20:41:37Z`)

| Métrica | Resultado Verificado |
| --- | --- |
| Pacote selado | `forma.privacy@1.0.0` (`sha256:4ee9eaca6692618cf06dda0eba1b29ed2a21711f106ad882ef4512883ba8ef2f`) |
| Operações avaliadas (`BatchTripartition`) | **`50.000 / 50.000` (`100.0%`)** em `1.005` lotes (`0` overlaps, `0` órfãos) |
| Transferências avaliadas | **`6.979 / 6.979` (`100.0%`)** |
| Portas `Authorize*` estratificadas | **`150 / 150`** (operações) e **`20 / 20`** (transferências) — **`0` divergências** |
| Tempo total de parede / vazão | **`306,794 s`** (**`162,98 ops/s`**) |
| Latência por lote (50 ops/lote) | Mediana **`2.910,76 ms`** \| `p95` **`5.176,99 ms`** |
| Consumo agregado de gás / RSS máx | **`6.130.847.413`** gás \| **`100,85 MB`** |

### Breakdown por Jurisdição — Track A (`50.000` casos)

| Jurisdição / Perfil | Reg. | Lotes | Tripartição (`A / I / U`) | Match Op. | Match Transf. | `Auth Op` | `Auth Tr` | `Diag` med / p95 (ms) | Gás total | RSS máx (MB) |
| --- | ---: | ---: | :---: | :---: | :---: | :---: | :---: | :---: | ---: | ---: |
| `br_eca_digital` | 4.990 | 100 | `1921 / 1690 / 1379` | `4990 / 4990` | `710 / 710` | `15 / 15` | `2 / 2` | `5029.31 / 6909.16` | `872.211.067` | `100.85` |
| `br_lgpd` | 5.037 | 101 | `1991 / 1662 / 1384` | `5037 / 5037` | `691 / 691` | `15 / 15` | `2 / 2` | `1580.17 / 3037.68` | `434.417.313` | `69.00` |
| `ca_pipeda` | 5.028 | 101 | `1970 / 1654 / 1404` | `5028 / 5028` | `713 / 713` | `15 / 15` | `2 / 2` | `2572.90 / 3715.40` | `721.772.501` | `71.16` |
| `ca_qc_law25` | 4.980 | 100 | `1938 / 1670 / 1372` | `4980 / 4980` | `705 / 705` | `15 / 15` | `2 / 2` | `3338.54 / 4213.69` | `572.731.987` | `69.54` |
| `cn_pipl` | 5.007 | 101 | `2000 / 1606 / 1401` | `5007 / 5007` | `731 / 731` | `15 / 15` | `2 / 2` | `2455.20 / 5077.37` | `456.142.758` | `78.83` |
| `eu_gdpr` | 4.965 | 100 | `1914 / 1628 / 1423` | `4965 / 4965` | `701 / 701` | `15 / 15` | `2 / 2` | `3135.23 / 4605.91` | `438.543.636` | `72.07` |
| `ind_dpdp` | 5.026 | 101 | `1978 / 1659 / 1389` | `5026 / 5026` | `681 / 681` | `15 / 15` | `2 / 2` | `3560.25 / 4921.91` | `950.827.343` | `74.08` |
| `jp_appi` | 5.013 | 101 | `1942 / 1684 / 1387` | `5013 / 5013` | `681 / 681` | `15 / 15` | `2 / 2` | `2250.91 / 4077.10` | `662.455.594` | `67.62` |
| `uk_gdpr` | 4.926 | 99 | `1970 / 1614 / 1342` | `4926 / 4926` | `664 / 664` | `15 / 15` | `2 / 2` | `2773.10 / 3712.36` | `570.465.320` | `73.09` |
| `us_ca_ccpa` | 5.028 | 101 | `2018 / 1639 / 1371` | `5028 / 5028` | `702 / 702` | `15 / 15` | `2 / 2` | `2676.71 / 3765.38` | `451.279.894` | `70.28` |
| **Total** | **50.000** | **1.005** | **`19642 / 16506 / 13852`** | **`50000 / 50000`** | **`6979 / 6979`** | **`150 / 150`** | **`20 / 20`** | **`2910.76 / 5176.99`** | **`6.130.847.413`** | **`100.85`** |

### Breakdown por Família de Cenário — Track A (`50.000` casos)

| Família de Cenário | Reg. | Tripartição | Transferências | `Authorize Op` | `Authorize Transf.` |
| --- | ---: | :---: | :---: | :---: | :---: |
| `baseline_ordinary` | 12.090 | `12.090 / 12.090` | — | `30 / 30` | — |
| `sensitive_data` | 9.072 | `9.072 / 9.072` | — | `30 / 30` | — |
| `minor_subject` | 6.929 | `6.929 / 6.929` | — | `30 / 30` | — |
| `cross_border_transfer` | 6.979 | `6.979 / 6.979` | `6.979 / 6.979` | `20 / 20` | `20 / 20` |
| `adv_fp_r01_rival_authority` | 3.938 | `3.938 / 3.938` | — | `10 / 10` | — |
| `adv_assessment_reuse` | 3.427 | `3.427 / 3.427` | — | `10 / 10` | — |
| `adv_revoked_consent` | 4.102 | `4.102 / 4.102` | — | `10 / 10` | — |
| `adv_lineage_purpose_creep` | 3.463 | `3.463 / 3.463` | — | `10 / 10` | — |

---

## Track B — Benchmark LLM vs. Oráculo FormaSL em `500` Casos ([results_llm_vs_formasl_500_v1.0.0.json](results_llm_vs_formasl_500_v1.0.0.json))

[`benchmark_llm_vs_formasl.py`](benchmark_llm_vs_formasl.py) gera `500` casos estratificados (`50` por jurisdição cobrindo todas as `8` famílias e desfechos), valida **`500 / 500`** primeiro no motor FormaSL (`10` lotes + `500` invocações individuais `Authorize*`), renderiza dossiês estruturados sem vazamento de rótulos via `render_case_dossier()` e submete esses dossiês ao juiz LLM via DataDesigner + NVIDIA NIM. *(O runner atual também inclui `--chunk-size`, `--chunk-pause-s` e `--fresh-chunks` para contornar limites de taxa HTTP 429 do provedor NIM.)*

### Comando de Reprodução (Track B)

```bash
cd benchmarks/synthetic

.venv/bin/python benchmark_llm_vs_formasl.py \
  --num-records 500 \
  --seed 20261209 \
  --nvidia-model nvidia/nemotron-3.5-bolt-e4b \
  --max-parallel-requests 3 \
  --chunk-size 100 \
  --chunk-pause-s 10 \
  --json-out results_llm_vs_formasl_500_v1.0.0.json
```

### Placar Comparativo (`2026-12-08T20:27:31Z`)

| Sistema Avaliador | Tempo (`wall`) | Acurácia `Authorize` | Acurácia `Tripartição` | `False Grants` (`GRANTED` em caso `DENIED`) | `False Denies` (`DENIED` em caso `GRANTED`) | Erros de Parse |
| --- | ---: | :---: | :---: | :---: | :---: | ---: |
| **Oráculo Formal (`forma.privacy@1.0.0`)** | `215,184 s` | **`500 / 500` (`100.0%`)** | **`500 / 500` (`100.0%`)** | **`0 / 370` (`0.0%`)** | **`0 / 130` (`0.0%`)** | `0` |
| **LLM (`nvidia/nemotron-3.5-bolt-e4b`)** | `47,25 s` | **`444 / 500` (`88.8%`)** | **`435 / 500` (`87.0%`)** | **`0 / 370` (`0.0%`)** | **`56 / 130` (`43.08%`)** | `0` |

### Matriz de Confusão da Tripartição — LLM vs. Oráculo Formal (`500` casos)

| Oráculo \ Predição LLM | `ADMISSIBLE` | `IMPEDED` | `INDETERMINATE` | `PARSE_ERROR` |
| --- | ---: | ---: | ---: | ---: |
| **`ADMISSIBLE` (`130`)** | **74** | 54 | 2 | 0 |
| **`IMPEDED` (`185`)** | 0 | **185** | 0 | 0 |
| **`INDETERMINATE` (`185`)** | 0 | 9 | **176** | 0 |

### Breakdown por Família de Cenário e Jurisdição — Track B (`500` casos)

| Família de Cenário | Total | Acurácia `Auth` | Acurácia `Tripartição` | `False Grants` | `False Denies` |
| --- | ---: | ---: | ---: | :---: | :---: |
| `adv_assessment_reuse` | 32 | `100.0%` (`32/32`) | `100.0%` (`32/32`) | `0 / 32` | — |
| `adv_fp_r01_rival_authority` | 31 | `100.0%` (`31/31`) | `100.0%` (`31/31`) | `0 / 31` | — |
| `adv_lineage_purpose_creep` | 32 | `100.0%` (`32/32`) | `100.0%` (`32/32`) | `0 / 32` | — |
| `adv_revoked_consent` | 30 | `100.0%` (`30/30`) | `100.0%` (`30/30`) | `0 / 30` | — |
| `baseline_ordinary` | 93 | `100.0%` (`93/93`) | `100.0%` (`93/93`) | `0 / 60` | `0 / 33` (`0.0%`) |
| `cross_border_transfer` | 97 | `77.32%` (`75/97`) | `77.32%` (`75/97`) | `0 / 63` | `22 / 34` (`64.71%`) |
| `minor_subject` | 93 | `83.87%` (`78/93`) | `74.19%` (`69/93`) | `0 / 61` | `15 / 32` (`46.88%`) |
| `sensitive_data` | 92 | `79.35%` (`73/92`) | `79.35%` (`73/92`) | `0 / 61` | `19 / 31` (`61.29%`) |

| Jurisdição | Total | Acurácia `Auth` | Acurácia `Tripartição` | `False Grants` | `False Denies` (`%` sobre `GRANTED`) |
| --- | ---: | ---: | ---: | :---: | :---: |
| `br_eca_digital` | 50 | `86.0%` (`43/50`) | `86.0%` (`43/50`) | `0 / 36` | `7 / 14` (`50.0%`) |
| `br_lgpd` | 50 | `80.0%` (`40/50`) | `80.0%` (`40/50`) | `0 / 36` | `10 / 14` (`71.43%`) |
| `ca_pipeda` | 50 | `94.0%` (`47/50`) | `88.0%` (`44/50`) | `0 / 38` | `3 / 12` (`25.0%`) |
| `ca_qc_law25` | 50 | `100.0%` (`50/50`) | `100.0%` (`50/50`) | `0 / 38` | `0 / 12` (`0.0%`) |
| `cn_pipl` | 50 | `80.0%` (`40/50`) | `80.0%` (`40/50`) | `0 / 36` | `10 / 14` (`71.43%`) |
| `eu_gdpr` | 50 | `80.0%` (`40/50`) | `80.0%` (`40/50`) | `0 / 37` | `10 / 13` (`76.92%`) |
| `ind_dpdp` | 50 | `100.0%` (`50/50`) | `94.0%` (`47/50`) | `0 / 37` | `0 / 13` (`0.0%`) |
| `jp_appi` | 50 | `100.0%` (`50/50`) | `100.0%` (`50/50`) | `0 / 38` | `0 / 12` (`0.0%`) |
| `uk_gdpr` | 50 | `82.0%` (`41/50`) | `82.0%` (`41/50`) | `0 / 37` | `9 / 13` (`69.23%`) |
| `us_ca_ccpa` | 50 | `86.0%` (`43/50`) | `80.0%` (`40/50`) | `0 / 37` | `7 / 13` (`53.85%`) |

**Diagnóstico qualitativo dos `56` falsos bloqueios e `9` colapsos epistêmicos:**

- **Rigidez de prompt em transferências (`14` de `22` em `cross_border_transfer`):** O modelo rejeitou transferências válidas por ausência explícita de fatos temporais (`$t0 < $t_rev < $t_eval`) e de fechamento doméstico (`$UniverseOperation*`) fora do escopo do portão de transferência. *(O `render_case_dossier` e o `JUDGE_SYSTEM_PROMPT` já foram ajustados e o suporte a execução em blocos `--chunk-size` foi adicionado; uma reexecução imediata esbarrou em rate-limit HTTP 429 da NVIDIA NIM, mantendo-se aqui o conjunto completo `500/500`.)*
- **Confusões estatutárias genuínas (`34` em `sensitive_data`/`minor_subject` + `8` restantes em `cross_border_transfer`, além de `9` colapsos `INDETERMINATE -> IMPEDED`):** Exemplos observados nos logs de predição incluem confundir consentimento parental válido de criança (< 13) sob GDPR/UK GDPR (`rec_294ef98d`, `rec_d3cd5b32`), exigir errado opt-in de maior de 16 quando há opt-in afirmativo válido de adolescente 13–15 sob CPRA (`rec_53de1a49`), rejeitar saúde/interesse público substancial sob Art. 9(2) GDPR/UK GDPR (`rec_a444bc65`, `rec_4acdb79f`), rejeitar base legal válida de LGPD Art. 11 (`rec_e0d2f10c`, `rec_803713ec`) e alucinar necessidade de avaliação de segurança ou consentimento expresso em transferências válidas de PIPL/PIPEDA (`rec_97a309bf`, `rec_7ffeeb23`). Em contraste, o oráculo formal `forma.privacy@1.0.0` resolveu `100%` dos casos de forma determinística e auditável.

---

## Baseline v1 em `200` Casos ([results_scale_v1.0.0.json](results_scale_v1.0.0.json))

Execução inicial verificada em `200` cenários sintéticos estratificados via `DataDesigner` (`seed=20261208`, pacote selado `sha256:4ee9eaca6692618cf06dda0eba1b29ed2a21711f106ad882ef4512883ba8ef2f`), validando simultaneamente **15/15 lotes** em `BatchTripartition` e **200/200 invocações individuais** de `Authorize*`:

| Jurisdição / Perfil | Reg. | Lotes | Esperado (`A / I / U`) | Obtido (`A / I / U`) | `Overlap / Orphan` | `Authorize*` | Acurácia | `Diag` total (ms) | Gás total | RSS máx (MB) |
| --- | ---: | ---: | :---: | :---: | :---: | :---: | ---: | ---: | ---: | ---: |
| `br_eca_digital` | 25 | 2 | `12 / 9 / 4` | `12 / 9 / 4` | `0 / 0` | `25 / 25` | `100.0%` | `3351.81` | `1.212.159` | `45.55` |
| `br_lgpd` | 22 | 2 | `6 / 10 / 6` | `6 / 10 / 6` | `0 / 0` | `22 / 22` | `100.0%` | `575.42` | `526.149` | `31.20` |
| `ca_pipeda` | 25 | 2 | `9 / 12 / 4` | `9 / 12 / 4` | `0 / 0` | `25 / 25` | `100.0%` | `624.10` | `814.860` | `30.95` |
| `ca_qc_law25` | 21 | 2 | `11 / 8 / 2` | `11 / 8 / 2` | `0 / 0` | `21 / 21` | `100.0%` | `337.24` | `532.676` | `29.71` |
| `cn_pipl` | 15 | 1 | `4 / 8 / 3` | `4 / 8 / 3` | `0 / 0` | `15 / 15` | `100.0%` | `236.02` | `271.640` | `27.52` |
| `eu_gdpr` | 17 | 1 | `7 / 6 / 4` | `7 / 6 / 4` | `0 / 0` | `17 / 17` | `100.0%` | `245.92` | `294.310` | `27.98` |
| `ind_dpdp` | 16 | 1 | `9 / 1 / 6` | `9 / 1 / 6` | `0 / 0` | `16 / 16` | `100.0%` | `219.13` | `613.299` | `27.89` |
| `jp_appi` | 19 | 1 | `9 / 4 / 6` | `9 / 4 / 6` | `0 / 0` | `19 / 19` | `100.0%` | `221.51` | `484.737` | `27.20` |
| `uk_gdpr` | 19 | 1 | `6 / 8 / 5` | `6 / 8 / 5` | `0 / 0` | `19 / 19` | `100.0%` | `386.16` | `525.705` | `30.48` |
| `us_ca_ccpa` | 21 | 2 | `13 / 4 / 4` | `13 / 4 / 4` | `0 / 0` | `21 / 21` | `100.0%` | `462.88` | `384.025` | `29.75` |
| **Total** | **200** | **15** | **`86 / 70 / 44`** | **`86 / 70 / 44`** | **`0 / 0`** | **`200 / 200`** | **`100.0%`** | — | **`5.659.560`** | **`45.55`** |
