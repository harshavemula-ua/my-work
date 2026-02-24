# NRDS CFE_NOM EventBridge Schedules

## 1. Schedule Count Summary

### Config A: Testing -- `vpus = ["fp", "09"]`

| Forecast Type | Init Cycles | FP Schedules | VPU Schedules | Total |
|---|---|---|---|---|
| short_range | 24 (00-23) | 24 | 24 | **48** |
| medium_range | 4 (00, 06, 12, 18) | 4 | 4 | **8** |
| analysis_assim_extend | 1 (16) | 1 | 1 | **2** |
| **TOTAL** | | **29** | **29** | **58** |

### Config B: Full Production -- `vpus = ["fp", + 21 VPUs]`

| Forecast Type | Init Cycles | FP Schedules | VPU Schedules | Total |
|---|---|---|---|---|
| short_range | 24 (00-23) | 24 | 504 (24 x 21) | **528** |
| medium_range | 4 (00, 06, 12, 18) | 4 | 84 (4 x 21) | **88** |
| analysis_assim_extend | 1 (16) | 1 | 21 | **22** |
| **TOTAL** | | **29** | **609** | **638** |

> FP count is always **29** regardless of how many VPUs are in the list. Only the `--forcing_split_vpu` parameter changes.

---

## 2. FP Schedule Details (29 Schedules)

### Short Range FP (24 schedules)

**Cron Formula**: `cron(0 ${init % 24} * * ? *)`

| Schedule Name | Init | Cron |
|---|---|---|
| `short_range_fcst00_vpufp_schedule_cfe_nom_${env}` | 00 | `cron(0 0 * * ? *)` |
| `short_range_fcst01_vpufp_schedule_cfe_nom_${env}` | 01 | `cron(0 1 * * ? *)` |
| `short_range_fcst02_vpufp_schedule_cfe_nom_${env}` | 02 | `cron(0 2 * * ? *)` |
| `short_range_fcst03_vpufp_schedule_cfe_nom_${env}` | 03 | `cron(0 3 * * ? *)` |
| `short_range_fcst04_vpufp_schedule_cfe_nom_${env}` | 04 | `cron(0 4 * * ? *)` |
| `short_range_fcst05_vpufp_schedule_cfe_nom_${env}` | 05 | `cron(0 5 * * ? *)` |
| `short_range_fcst06_vpufp_schedule_cfe_nom_${env}` | 06 | `cron(0 6 * * ? *)` |
| `short_range_fcst07_vpufp_schedule_cfe_nom_${env}` | 07 | `cron(0 7 * * ? *)` |
| `short_range_fcst08_vpufp_schedule_cfe_nom_${env}` | 08 | `cron(0 8 * * ? *)` |
| `short_range_fcst09_vpufp_schedule_cfe_nom_${env}` | 09 | `cron(0 9 * * ? *)` |
| `short_range_fcst10_vpufp_schedule_cfe_nom_${env}` | 10 | `cron(0 10 * * ? *)` |
| `short_range_fcst11_vpufp_schedule_cfe_nom_${env}` | 11 | `cron(0 11 * * ? *)` |
| `short_range_fcst12_vpufp_schedule_cfe_nom_${env}` | 12 | `cron(0 12 * * ? *)` |
| `short_range_fcst13_vpufp_schedule_cfe_nom_${env}` | 13 | `cron(0 13 * * ? *)` |
| `short_range_fcst14_vpufp_schedule_cfe_nom_${env}` | 14 | `cron(0 14 * * ? *)` |
| `short_range_fcst15_vpufp_schedule_cfe_nom_${env}` | 15 | `cron(0 15 * * ? *)` |
| `short_range_fcst16_vpufp_schedule_cfe_nom_${env}` | 16 | `cron(0 16 * * ? *)` |
| `short_range_fcst17_vpufp_schedule_cfe_nom_${env}` | 17 | `cron(0 17 * * ? *)` |
| `short_range_fcst18_vpufp_schedule_cfe_nom_${env}` | 18 | `cron(0 18 * * ? *)` |
| `short_range_fcst19_vpufp_schedule_cfe_nom_${env}` | 19 | `cron(0 19 * * ? *)` |
| `short_range_fcst20_vpufp_schedule_cfe_nom_${env}` | 20 | `cron(0 20 * * ? *)` |
| `short_range_fcst21_vpufp_schedule_cfe_nom_${env}` | 21 | `cron(0 21 * * ? *)` |
| `short_range_fcst22_vpufp_schedule_cfe_nom_${env}` | 22 | `cron(0 22 * * ? *)` |
| `short_range_fcst23_vpufp_schedule_cfe_nom_${env}` | 23 | `cron(0 23 * * ? *)` |

### Medium Range FP (4 schedules)

**Cron Formula**: `cron(0 ${(init + 2) % 24} * * ? *)`

| Schedule Name | Init | Cron |
|---|---|---|
| `medium_range_fcst00_mem1_vpufp_schedule_cfe_nom_${env}` | 00 | `cron(0 2 * * ? *)` |
| `medium_range_fcst06_mem1_vpufp_schedule_cfe_nom_${env}` | 06 | `cron(0 8 * * ? *)` |
| `medium_range_fcst12_mem1_vpufp_schedule_cfe_nom_${env}` | 12 | `cron(0 14 * * ? *)` |
| `medium_range_fcst18_mem1_vpufp_schedule_cfe_nom_${env}` | 18 | `cron(0 20 * * ? *)` |

### Analysis/Assim Extend FP (1 schedule)

**Cron**: Hardcoded hour 15

| Schedule Name | Init | Cron |
|---|---|---|
| `analysis_assim_extend_fcst16_vpufp_schedule_cfe_nom_${env}` | 16 | `cron(0 15 * * ? *)` |

---

## 3. Timing -- FP vs VPU

All times in `America/New_York`.

| Forecast Type | FP Formula | VPU Formula | FP-to-VPU Gap |
|---|---|---|---|
| short_range | `init + 0h` | `init + 1h` | 1 hour |
| medium_range | `init + 2h` | `init + 3h` | 1 hour |
| analysis_assim_extend | hour 15 | hour 16 | 1 hour |

FP always runs **1 hour before** VPUs to prepare forcing data.

---

## 4. Instance Types

| Forecast Type | FP | VPU Range |
|---|---|---|
| short_range | m8g.2xlarge | m8g.xlarge -- m8g.2xlarge |
| medium_range | m8g.4xlarge | m8g.2xlarge -- m8g.4xlarge |
| analysis_assim_extend | m8g.2xlarge | m8g.xlarge -- m8g.2xlarge |

### Short Range / Analysis Assim Instance Types by VPU

| Instance Type | VPUs |
|---|---|
| m8g.xlarge | 01, 02, 03N, 03S, 03W, 04, 06, 08, 09, 12, 13, 14, 15, 16, 18 |
| m8g.2xlarge | fp, 05, 07, 10L, 10U, 11, 17 |

### Medium Range Instance Types by VPU

| Instance Type | VPUs |
|---|---|
| m8g.2xlarge | 01, 02, 03W, 03N, 03S, 04, 05, 06, 07, 08, 09, 11, 12, 13, 14, 15, 16, 17, 18 |
| m8g.4xlarge | fp, 10L, 10U |

---

## 5. Key FP Parameters

| Parameter | short_range | medium_range | analysis_assim_extend |
|---|---|---|---|
| **member_suffix** | `""` | `"_0"` | `""` |
| **timeout_s** | 3600 (1hr) | 7200 (2hr) | 3600 (1hr) |
| **ami_id** | ami-062245e1c9604128d | ami-062245e1c9604128d | ami-062245e1c9604128d |
| **volume_size** | 64 GB | 64 GB | 64 GB |

### vpu_list content

| Config | vpu_list value |
|---|---|
| `["fp", "09"]` | `09` |
| Full (22 entries) | `01,02,03N,03S,03W,04,05,06,07,08,09,10L,10U,11,12,13,14,15,16,17,18` |

---

## 6. Template Routing

```
vpu == "fp"  -->  fp_template.json.tpl     (docker-based forcing processor)
vpu != "fp"  -->  VPU_template.json.tpl    (datastreamcli model run)
```

| Parameter | FP Template | VPU Template |
|---|---|---|
| `init` | Yes | Yes |
| `run_type_l / run_type_h` | Yes | Yes |
| `member_suffix` | Yes | Yes |
| `ami_id` | fp_ami_id | cfe_nom_ami_id |
| `instance_type` | Yes | Yes |
| `instance_profile` | fp_instance_profile | cfe_nom_instance_profile |
| `volume_size` | Yes | Yes |
| `environment_suffix` | Yes | Yes |
| `s3_bucket` | Yes | Yes |
| `timeout_s` | Yes (variable) | No (hardcoded 3600) |
| `vpu_list` | Yes | -- |
| `vpu` | -- | Yes |
| `fcst` | -- | Yes |
| `member` | -- | Yes |
| `member_path` | -- | Yes |
| `nprocs` | -- | Yes |
