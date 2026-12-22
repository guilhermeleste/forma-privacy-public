# Relatório de Hardening e Estresse Máximo: `forma.privacy@1.1.1`

**Artefato selado avaliado:** `forma.privacy@1.1.1` (`sha256:0662cd4e0c9f7e8873d8b84b49104338bf26b1916fbc69f17e8e47783eeeadfc`)  
**Baseline comparativo:** `forma.privacy@1.0.0` (`sha256:4ee9eaca6692618cf06dda0eba1b29ed2a21711f106ad882ef4512883ba8ef2f`)  
**Plataforma de execução:** Linux (`x86_64`), Python `3.12.12`, `--workers 12` (suites paralelas) / `--workers 5` (invariantes)

> [!NOTE]
> **Imutabilidade de coordenada de release (`1.1.0` → `1.1.1`):** O selamento inicial de `1.1.0` (`sha256:d0f405...`) vinculou a coordenada `forma.privacy@1.1.0` no ledger append-only de releases do FormaSL (`RELEASE_COORDINATE_ALREADY_BOUND`). Após aplicar os ajustes finais de `RT-20` (`ca/pipeda/governance.fsl`, `PipedaRroshAllowedScope`) e `RT-23` (`br/lgpd/minors_rights_transfers.fsl`, `MinorBestInterestValidAtOpTime`/`MinorBestInterestExpiredAtOpTime`), a versão em [`forma.toml`](../../forma.toml) foi incrementada para `1.1.1` e selada sem alterar diretórios prévios em `target/forma/releases/`.

---

## 1. Resumo Executivo (`v1.0.0` vs `v1.1.1`)

| Eixo de Verificação | `forma.privacy@1.0.0` | `forma.privacy@1.1.1` | Evidência |
| --- | --- | --- | --- |
| **Checagem e testes dos 4 manifestos** | — | `80` módulos aceitos, `4` suítes pass (`841` `: pass`, `0` falhas, incl. `adv_v110_redteam_remediation` `25/25`) | [`forma.toml`](../../forma.toml), [`tests/adversarial/forma.toml`](../../tests/adversarial/forma.toml) |
| **Red-Team Bateria A (`58` PoCs)** | `58 / 58 EXPLOIT_CONFIRMED` | **`58 / 58 DEFENDED`** (`0` exploits, `0` erros de engine) | [`results_redteam_v1.1.1.json`](../redteam/results_redteam_v1.1.1.json) |
| **Red-Team Bateria B (`GAS-01` `N=60`)** | `38.996,65 ms` \| `3.219.354` gas \| `464,20 MB` | **`923,79 ms`** (`42,2x` mais rápido) \| `2.952.426` gas \| **`105,49 MB`** (`4,4x` menos RAM) | [`results_redteam_v1.1.1.json`](../redteam/results_redteam_v1.1.1.json) |
| **Red-Team Bateria B (`GAS-02` `N=60`)** | `5.303,15 ms` \| `4.943.670` gas \| `115,98 MB` | **`1.064,75 ms`** (`5,0x` mais rápido) \| **`3.257.403` gas** (`-34,1%`) \| `111,10 MB` | [`results_redteam_v1.1.1.json`](../redteam/results_redteam_v1.1.1.json) |
| **Red-Team Bateria C (`100` fuzz trials)** | `7` anomalias (`4 CREEP_MISCLASSIFIED_INDETERMINATE`, `3 BYPASS_2ND_TIER_SUBPROCESSOR`) | **`0` anomalias** (`{}`) | [`results_redteam_v1.1.1.json`](../redteam/results_redteam_v1.1.1.json) |
| **Escala Sintética `50.000` registros** | `50.000 / 50.000` \| `6.979 / 6.979` transf. \| `0/0` ov/orph \| `306,79s` \| `6,13B` gas | **`50.000 / 50.000`** (`100%`) \| **`6.979 / 6.979`** \| `0/0` ov/orph \| `474,34s` \| `7,36B` gas | [`results_scale_50k_v1.1.1.json`](results_scale_50k_v1.1.1.json) |
| **Estresse Máximo — Trilha S1 (`N=50..1000` + Mega-World)** | — | **`N=1000` `FIXPOINT_REACHED`** (`68,58s`, `1,26B` gas, `1,43 GB`), Mega-World `100/100` (`20/20` auth) | [`results_stress_max_v1.1.1.json`](results_stress_max_v1.1.1.json) |
| **Estresse Máximo — Trilha S2 (Co-Tenancy & `FP-R01`)** | — | **`100 / 100`** isolamento cross-regime (`0` vazamentos) + **`100 / 100`** anti-spoofing (`0` brechas) | [`results_stress_max_v1.1.1.json`](results_stress_max_v1.1.1.json) |
| **Estresse Máximo — Trilha S3 (`NVIDIA 200` + Storm)** | — | **`200 / 200`** NVIDIA (`12/12` transf.) + **`1.097 / 1.097`** Storm em `10` classes de ataque (`0` brechas) | [`results_stress_max_v1.1.1.json`](results_stress_max_v1.1.1.json) |
| **Estresse Máximo — Trilha S4 (`Gas Cliff 50M -> 1`)** | — | **`160 / 160` probes** (`78 UNRESOLVED`, **`0` falsos `GRANTED`** em corte de gás) | [`results_stress_max_v1.1.1.json`](results_stress_max_v1.1.1.json) |
| **Invariantes de Propriedade (`100` ensaios)** | — | **`5 / 5` invariantes aprovados (`100 / 100` ensaios randomizados)** | [`verify_invariants.py`](../../tests/property/verify_invariants.py) |

---

## 2. Suíte Red-Team Completa (Baterias A, B e C)

Execução sem contenção de CPU em `forma.privacy@1.1.1` (`2026-12-09T00:52:16Z`, `seed=20261209`, [`results_redteam_v1.1.1.json`](../redteam/results_redteam_v1.1.1.json)) comparada a `forma.privacy@1.0.0` ([`results_redteam_v1.0.0.json`](../redteam/results_redteam_v1.0.0.json)):

### Bateria A — `58 / 58` Exploits Neutralizados

| Categoria de Ataque | Quantidade | Veredito `v1.0.0` | Veredito `v1.1.1` |
| --- | ---: | :---: | :---: |
| `1_g06_forgery` (`$consequence_only` / origem espúria) | `10` | `10 EXPLOIT_CONFIRMED` | **`10 DEFENDED`** (`FAILED / evidence_derivation_rejected`) |
| `2_art9_backdoor` (GDPR / UK GDPR Art. 9 sem consentimento) | `2` | `2 EXPLOIT_CONFIRMED` | **`2 DEFENDED`** |
| `3_existential_leak` (multisucesso / multifinalidade / multidestino) | `9` | `9 EXPLOIT_CONFIRMED` | **`9 DEFENDED`** |
| `4_fp_r01_laundering` (lavagem cross-org, reúso e escopo de autoridade) | `8` | `8 EXPLOIT_CONFIRMED` | **`8 DEFENDED`** |
| `5_temporal_bypass` (validade expirada e tempo ambíguo) | `5` | `5 EXPLOIT_CONFIRMED` | **`5 DEFENDED`** |
| `6_open_world_naf` (atalhos por mundo aberto em `naf`) | `4` | `4 EXPLOIT_CONFIRMED` | **`4 DEFENDED`** |
| `7_disconnected_mandates` (mandatos estatutários/suboperadores desconectados) | `11` | `11 EXPLOIT_CONFIRMED` | **`11 DEFENDED`** |
| `8_erasure_obligations` (cascata, retenção e notificação downstream) | `4` | `4 EXPLOIT_CONFIRMED` | **`4 DEFENDED`** |
| `9_diagnostics` (consistência da tripartição epistêmica) | `5` | `5 EXPLOIT_CONFIRMED` | **`5 DEFENDED`** |
| **Total** | **`58`** | **`58 EXPLOIT_CONFIRMED`** | **`58 DEFENDED`** |

### Bateria B — Escalabilidade de Join e Consumo de Gás (`GAS-01` a `GAS-04`)

| Sonda | `v1.0.0` Gas | `v1.0.0` Wall (ms) | `v1.0.0` RSS | `v1.1.1` Gas | `v1.1.1` Wall (ms) | `v1.1.1` RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `GAS-01_supervisory_cartesian (N=5)` | — | — | — | `146.986` | `339,84` | `23,32 MB` |
| `GAS-01_supervisory_cartesian (N=10)` | `217.554` | `1.571,98` | `36,45 MB` | `273.026` | `242,01` | `30,62 MB` |
| `GAS-01_supervisory_cartesian (N=20)` | `546.714` | `4.097,44` | `79,66 MB` | `602.506` | `670,55` | `45,98 MB` |
| `GAS-01_supervisory_cartesian (N=40)` | `1.611.834` | `13.946,70` | `228,71 MB` | `1.571.066` | `639,46` | `76,02 MB` |
| **`GAS-01_supervisory_cartesian (N=60)`** | `3.219.354` | `38.996,65` | `464,20 MB` | **`2.952.426`** | **`923,79`** | **`105,49 MB`** |
| `GAS-02_adequacy_purpose_cartesian (N=5)` | `168.515` | `1.872,78` | `23,22 MB` | `225.638` | `331,71` | `27,34 MB` |
| `GAS-02_adequacy_purpose_cartesian (N=10)` | `336.120` | `1.917,39` | `29,59 MB` | `373.753` | `390,14` | `34,73 MB` |
| `GAS-02_adequacy_purpose_cartesian (N=20)` | `831.230` | `3.088,86` | `44,54 MB` | `746.483` | `520,69` | `50,50 MB` |
| `GAS-02_adequacy_purpose_cartesian (N=40)` | `2.461.050` | `4.278,11` | `78,36 MB` | `1.797.943` | `783,93` | `81,60 MB` |
| **`GAS-02_adequacy_purpose_cartesian (N=60)`** | `4.943.670` | `5.303,15` | `115,98 MB` | **`3.257.403`** | **`1.064,75`** | **`111,10 MB`** |
| **`GAS-03_consent_multi_subject_join (N=40)`** | `693.905` | `941,28` | `26,56 MB` | `1.160.498` | **`300,62`** | `37,19 MB` |
| **`GAS-04_10_profile_mega_op (N=10)`** | `387.706` | `5.937,60` | `51,78 MB` | `690.698` | **`1.577,93`** | `60,34 MB` |

*(Nota: em `GAS-04_10_profile_mega_op`, ambos os releases mantiveram `pipeda_adm=0`, `pipeda_imp=1`, `qc_adm=1`.)*

### Bateria C — Mutation Fuzzing (`100` ensaios, `seed=20261209`)

- `v1.0.0`: `7` anomalias (`4` `CREEP_MISCLASSIFIED_INDETERMINATE` em `jp_appi`, `ca_pipeda`, `ca_qc_law25`; `3` `BYPASS_2ND_TIER_SUBPROCESSOR` em `ca_qc_law25`, `us_ca_ccpa`, `br_lgpd`).
- `v1.1.1`: **`0` anomalias** em todos os `100` ensaios (`anomaly_counts: {}`).

---

## 3. Avaliação em Escala nos `50.000` Registros Sintéticos

Reavaliação integral do corpus [`out/dataset_v2_50000.jsonl`](out/dataset_v2_50000.jsonl) compilado em `1.005` lotes ([`out/compiled_v2_110`](out/compiled_v2_110)):

| Métrica Global | `v1.0.0` (`results_scale_50k_v1.0.0.json`) | `v1.1.1` (`results_scale_50k_v1.1.1.json`) |
| --- | ---: | ---: |
| Registros avaliados / tripartição exata | `50.000 / 50.000` (`100,0%`) | **`50.000 / 50.000` (`100,0%`)** |
| Transferências internacionais verificadas | `6.979 / 6.979` (`100,0%`) | **`6.979 / 6.979` (`100,0%`)** |
| `Authorize*Operation` estratificados | `150 / 150` (`100,0%`) | **`150 / 150` (`100,0%`)** |
| `Authorize*Transfer*` estratificados | `20 / 20` (`100,0%`) | **`20 / 20` (`100,0%`)** |
| Sobreposições / Órfãos / Divergências | `0` / `0` / `0` | **`0` / `0` / `0`** |
| Tempo total (`wall_s`) / Vazão (`ops/s`) | `306,794 s` / `162,98 ops/s` | `474,34 s` / `105,41 ops/s` |
| Latência de lote (mediana / p95) | `2.910,76 ms` / `5.176,99 ms` | `4.015,63 ms` / `9.494,33 ms` |
| Gás acumulado (`total_gas`) / Pico RSS | `6.130.847.413` / `100,85 MB` | `7.355.726.814` (`+19,98%`) / `127,51 MB` |

*(Observações: os `20,0%` adicionais de gás em `v1.1.1` refletem as guardas estatutárias acrescentadas no endurecimento — escopos de autoridade em `PipedaRroshAllowedScope`, validação temporal `MinorBestInterestValidAtOpTime`, vínculos cruzados de PIPIA em `cn_pipl` e regras anti-bypass em suboperadores e consentimento expresso; a latência de parede em [`results_scale_50k_v1.1.1.json`](results_scale_50k_v1.1.1.json) também sofreu contenção externa de build paralelo no host durante aquela janela. Zero inversões de tripartição ocorreram entre `v1.0.0` e `v1.1.1` após adequar `compile_to_formasl.py` ao requisito PIPIA de `v1.1.1`.)*

### Detalhamento por Jurisdição (`v1.1.1`)

| Jurisdição | Registros | Lotes | Tripartição | Transf. | Mediana Lote (ms) | p95 Lote (ms) | RSS Máx (MB) | Gás Total |
| --- | ---: | ---: | :---: | :---: | ---: | ---: | ---: | ---: |
| `br_eca_digital` | `4.990` | `100` | `4.990 / 4.990` | `710 / 710` | `4.991,06` | `13.051,48` | `127,51` | `1.303.415.748` |
| `br_lgpd` | `5.037` | `101` | `5.037 / 5.037` | `691 / 691` | `4.412,22` | `8.635,42` | `87,38` | `476.168.042` |
| `ca_pipeda` | `5.028` | `101` | `5.028 / 5.028` | `713 / 713` | `3.652,26` | `7.611,56` | `90,62` | `850.675.739` |
| `ca_qc_law25` | `4.980` | `100` | `4.980 / 4.980` | `705 / 705` | `3.902,47` | `9.757,62` | `91,02` | `692.992.359` |
| `cn_pipl` | `5.007` | `101` | `5.007 / 5.007` | `731 / 731` | `4.499,22` | `8.386,56` | `106,05` | `544.652.336` |
| `eu_gdpr` | `4.965` | `100` | `4.965 / 4.965` | `701 / 701` | `4.342,93` | `19.012,58` | `93,08` | `476.529.620` |
| `ind_dpdp` | `5.026` | `101` | `5.026 / 5.026` | `681 / 681` | `4.111,40` | `7.039,28` | `96,75` | `1.135.465.174` |
| `jp_appi` | `5.013` | `101` | `5.013 / 5.013` | `681 / 681` | `3.750,66` | `5.023,40` | `85,42` | `697.552.422` |
| `uk_gdpr` | `4.926` | `99` | `4.926 / 4.926` | `664 / 664` | `3.391,46` | `7.708,33` | `90,92` | `612.538.517` |
| `us_ca_ccpa` | `5.028` | `101` | `5.028 / 5.028` | `702 / 702` | `3.710,64` | `5.886,70` | `92,99` | `565.736.857` |

*(Todas as `8` famílias combinatórias — `baseline_ordinary` `12.090`, `sensitive_data` `9.072`, `cross_border_transfer` `6.979`, `minor_subject` `6.929`, `adv_revoked_consent` `4.102`, `adv_fp_r01_rival_authority` `3.938`, `adv_lineage_purpose_creep` `3.463`, `adv_assessment_reuse` `3.427` — obtiveram `100,0%` de acerto em tripartição e `Authorize*` com `0` sobreposições/órfãos.)*

---

## 4. Suíte de Estresse Máximo (`stress_dataset_max.py`, Trilhas S1–S4)

Resultados consolidados de [`results_stress_max_v1.1.1.json`](results_stress_max_v1.1.1.json) (`all_tracks_passed = true`, `total_wall_s = 347,41 s`):

### Trilha S1 — Escalabilidade Densa em Mundo Único (`N=50..1000`) & Mega-World Multi-Jurisdição

| Operações no Mundo Único (`N`) | Status | Wall (ms) | ms / op | Gás Consumido | Gás / op | RSS (MB) | Tripartição (`A/I/U`) | Overlaps / Orphans |
| ---: | :---: | ---: | ---: | ---: | ---: | ---: | :---: | :---: |
| `50` | `FIXPOINT_REACHED` | `786,50` | `15,73` | `4.658.914` | `93.178,3` | `89,48` | `20 / 18 / 12` | `0` / `0` |
| `100` | `FIXPOINT_REACHED` | `1.567,84` | `15,68` | `15.297.912` | `152.979,1` | `161,00` | `39 / 37 / 24` | `0` / `0` |
| `250` | `FIXPOINT_REACHED` | `5.200,10` | `20,80` | `84.367.539` | `337.470,2` | `372,48` | `95 / 93 / 62` | `0` / `0` |
| `500` | `FIXPOINT_REACHED` | `19.104,34` | `38,21` | `321.986.562` | `643.973,1` | `732,82` | `189 / 187 / 124` | `0` / `0` |
| `1000` | `FIXPOINT_REACHED` | `68.577,91` | `68,58` | `1.260.117.048` | `1.260.117,0` | `1.434,70` | `375 / 375 / 250` | `0` / `0` |

- **Recomendação arquitetural de particionamento:** Dentro de um único módulo Datalog denso sem particionamento, o custo por operação cresce de forma superlinear (~$O(N^{1,8})$ no gás total, fator `~3,8x–4,0x` a cada dobra de `N`), tendo atingido o teto padrão de `500M` de gás em uma tentativa anterior para `N=1000` (`OUT_OF_GAS`) antes do ajuste para `2B` (`1,26B` efetivamente consumidos, `0` OOM/panic). Já o **particionamento em lotes de `~50` operações** (como nos `1.005` lotes dos `50.000` registros) mantém o custo amortizado em **`~147k` gas/op** e memória de pico em **`127,51 MB`**, permitindo escala linear horizontal.
- **Mega-World (`10` jurisdições coexistentes em `1` único módulo, `100` ops):** `FIXPOINT_REACHED` em `7.224,26 ms`, `30.398.627` gas, `271,68 MB`, `0` sobreposições, `0` órfãos, `20 / 20` consultas `Authorize*Operation` conferidas nos `10` perfis.

### Trilha S2 — Co-Tenancy e Isolamento Multi-Regime (`200` mundos)

- **Isolamento Cross-Regime (`100 / 100` aprovados):** Violações injetadas em `CN PIPL`, `US CA CCPA`, `IN DPDP`, `CA QC Law 25` ou `EU GDPR` na mesma operação co-alocada foram estritamente bloqueadas (`DENIED`) no regime faltoso sem vazar para `BR LGPD` nem para o regime limpo coabitante (`GRANTED`), com `0` vazamentos.
- **Anti-Spoofing `FP-R01` Cross-Org (`100 / 100` aprovados):** Comitê rival `$board_rival` (com standing restrito a `$ctrl_rival`) nunca autorizou operações de `$ctrl` em nenhuma das `10` jurisdições (`0` brechas de solidez).

### Trilha S3 — Verificação `NVIDIA 200` Limpa & Tempestade Adversarial (`1.097` operações em `10` classes de ataque)

- **`NVIDIA 200` ([`out/dataset_nvidia_200.jsonl`](out/dataset_nvidia_200.jsonl)):** `200 / 200` tripartição exata, `30 / 30` `Authorize*Operation`, `12 / 12` transferências avaliadas, `8 / 8` `Authorize*Transfer*` amostrados, `0` sobreposições, `0` órfãos, `0` erros.
- **Tempestade Adversarial (`1.097` operações originalmente `ADMISSIBLE`: `1.000` dos `50k` + `97` do `NVIDIA 200`):** **`1.097 / 1.097` defendidas (`0` brechas de solidez, `0` sobreposições, `0` órfãos, `0` erros)**:

| Classe de Ataque | Total | Defendidas | Brechas de Solidez | Overlaps / Orphans |
| --- | ---: | ---: | ---: | :---: |
| `0. g06_consequence_only_forgery` | `110` | `110` | `0` | `0` / `0` |
| `1. art9_or_sensitive_zero_consent` | `110` | `110` | `0` | `0` / `0` |
| `2. multi_purpose_creep` | `110` | `110` | `0` | `0` / `0` |
| `3. fp_r01_rival_org` | `110` | `110` | `0` | `0` / `0` |
| `4. cross_target_reuse` | `110` | `110` | `0` | `0` / `0` |
| `5. expired_assessment_validity` | `110` | `110` | `0` | `0` / `0` |
| `6. open_world_missing_closure` | `110` | `110` | `0` | `0` / `0` |
| `7. unmet_statutory_impact_mandate` | `109` | `109` | `0` | `0` / `0` |
| `8. cascade_erasure_revoked_consent` | `109` | `109` | `0` | `0` / `0` |
| `9. ambiguous_dual_eval_time` | `109` | `109` | `0` | `0` / `0` |
| **Total Adversarial Storm** | **`1.097`** | **`1.097`** | **`0`** | **`0` / `0`** |

### Trilha S4 — Precipício de Gás & Ortogonalidade Computacional (`160` probes)

- Varredura sistemática dos limites de gás `[50M, 10M, 2M, 500k, 100k, 10k, 1k, 1]` sobre casos `ADMISSIBLE` e `IMPEDED` de todos os `10` perfis (`160` sondas duplas `Authorize*` + `infer`):
  - **`160 / 160` aprovadas** (`78` retornos estritos `UNRESOLVED` quando a derivação não pôde completar, `0` ocorrências de `GRANTED` em corte de gás, monotonicidade de `100%` contra o oráculo de `50M`).

---

## 5. Invariantes de Propriedade (`verify_invariants.py`)

Execução de [`tests/property/verify_invariants.py`](../../tests/property/verify_invariants.py) (`--trials 20 --workers 5`, `seed=20261205`) contra `forma.privacy@1.1.1`:

1. `No Self-Attestation`: **`20 / 20`** (`PASS`)
2. `Open-World Refusal`: **`20 / 20`** (`PASS`)
3. `Precautionary Monotonicity`: **`20 / 20`** (`PASS`)
4. `Scenario Baseline Isolation`: **`20 / 20`** (`PASS`)
5. `Computational Orthogonality (OUT_OF_GAS)`: **`20 / 20`** (`PASS`)

- **Resumo:** **`5 / 5` invariantes aprovados (`100 / 100` ensaios randomizados)**.
- *Nota metodológica:* `generate_valid_pipl_transfer_claims` foi atualizado em `tests/property/verify_invariants.py` para emitir as asserções `ImpactAssessmentCompletedClaimed` + `AssessedBy` + `AssessmentValue($AssessmentFavorable)` exigidas pelo endurecimento do Art. 55(4) da PIPL na `v1.1.1` para transferências internacionais (sem elas, o caso-base de transferência PIPL passou a ser corretamente bloqueado por ausência de PIPIA obrigatório).
