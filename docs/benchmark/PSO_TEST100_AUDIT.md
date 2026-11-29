# PSO `test100` Plan Cross-Evaluation Audit

- **Plans audited**: 619 across 62 days
- **Operating cost matches GA (`< 0.01 EUR`)**: 619/619 (max diff: `0.000000` EUR)
- **Passes all GA hard limits**: 429/619
- **Breaks GA hard limits**: 190/619 (`usable_volume`: 190)
- **Max vehicle day duration**: 959.94 min (limit: 960.0 min) | **Max stops/trip**: 38 (limit: 50)

## Summary by PSO Method

| PSO Method | Plans | Cost Matches GA | Max Cost Diff (EUR) | Passes GA Hard Limits | Breaks GA Hard Limits | Mean Real Cost (EUR) | Violation Breakdown |
|---|---:|---:|---:|---:|---:|---:|---|
| `T_segment_c2_i0.2_s40` | 309 | 309/309 | 0.000000 | 209/309 | 100/309 | 1435.73 | usable_volume: 100 |
| `T_trips_c2_i0.2_s80` | 310 | 310/310 | 0.000000 | 220/310 | 90/310 | 1419.91 | usable_volume: 90 |

> **Policy note**: PSO treats the 10% volume reserve (`required_free_volume_ratio = 0.1`) as a soft penalty (`100 EUR/m³` above 90% usable volume, hard-infeasible only above 100% physical volume), whereas GA enforces 90% usable volume as a hard limit. Plans breaking only `usable_volume` therefore match GA operating cost while failing GA's strict hard-limit validator.

## Per-Plan Breakdown (First 30 Plans Breaking GA Hard Limits)

| Plan File | Method | Day | Seed | PSO Real Cost (EUR) | GA Real Cost (EUR) | Cost Match | Breaks GA Hard Limits | Violations | Overflow (m³) | Max Day (min) |
|---|---|---|---:|---:|---:|---|---|---|---:|---:|
| `T_segment_c2_i0.2_s40__day_5001__s1.json` | `T_segment_c2_i0.2_s40` | `day_5001` | 1 | 1376.6817 | 1376.6817 | Yes | Yes | `usable_volume` | 0.0416 | 959.05 |
| `T_segment_c2_i0.2_s40__day_5003__s1.json` | `T_segment_c2_i0.2_s40` | `day_5003` | 1 | 1421.2122 | 1421.2122 | Yes | Yes | `usable_volume` | 0.0081 | 919.52 |
| `T_segment_c2_i0.2_s40__day_5004__s1.json` | `T_segment_c2_i0.2_s40` | `day_5004` | 1 | 1490.4034 | 1490.4034 | Yes | Yes | `usable_volume` | 0.0106 | 958.21 |
| `T_segment_c2_i0.2_s40__day_5005__s5.json` | `T_segment_c2_i0.2_s40` | `day_5005` | 5 | 1441.2244 | 1441.2244 | Yes | Yes | `usable_volume` | 0.0103 | 959.89 |
| `T_segment_c2_i0.2_s40__day_5006__s2.json` | `T_segment_c2_i0.2_s40` | `day_5006` | 2 | 1463.9894 | 1463.9894 | Yes | Yes | `usable_volume` | 0.0014 | 938.47 |
| `T_segment_c2_i0.2_s40__day_5007__s1.json` | `T_segment_c2_i0.2_s40` | `day_5007` | 1 | 1426.4967 | 1426.4967 | Yes | Yes | `usable_volume` | 0.0055 | 955.63 |
| `T_segment_c2_i0.2_s40__day_5007__s2.json` | `T_segment_c2_i0.2_s40` | `day_5007` | 2 | 1444.8294 | 1444.8294 | Yes | Yes | `usable_volume` | 0.0046 | 872.20 |
| `T_segment_c2_i0.2_s40__day_5007__s3.json` | `T_segment_c2_i0.2_s40` | `day_5007` | 3 | 1442.8615 | 1442.8615 | Yes | Yes | `usable_volume` | 0.0169 | 947.91 |
| `T_segment_c2_i0.2_s40__day_5007__s4.json` | `T_segment_c2_i0.2_s40` | `day_5007` | 4 | 1432.2135 | 1432.2135 | Yes | Yes | `usable_volume` | 0.0035 | 956.46 |
| `T_segment_c2_i0.2_s40__day_5008__s4.json` | `T_segment_c2_i0.2_s40` | `day_5008` | 4 | 1512.4651 | 1512.4651 | Yes | Yes | `usable_volume` | 0.0174 | 958.52 |
| `T_segment_c2_i0.2_s40__day_5009__s1.json` | `T_segment_c2_i0.2_s40` | `day_5009` | 1 | 1445.4304 | 1445.4304 | Yes | Yes | `usable_volume` | 0.0005 | 942.30 |
| `T_segment_c2_i0.2_s40__day_5009__s5.json` | `T_segment_c2_i0.2_s40` | `day_5009` | 5 | 1446.5656 | 1446.5656 | Yes | Yes | `usable_volume` | 0.0033 | 955.46 |
| `T_segment_c2_i0.2_s40__day_5010__s1.json` | `T_segment_c2_i0.2_s40` | `day_5010` | 1 | 1387.4978 | 1387.4978 | Yes | Yes | `usable_volume` | 0.0045 | 939.63 |
| `T_segment_c2_i0.2_s40__day_5010__s2.json` | `T_segment_c2_i0.2_s40` | `day_5010` | 2 | 1381.4657 | 1381.4657 | Yes | Yes | `usable_volume` | 0.0134 | 949.64 |
| `T_segment_c2_i0.2_s40__day_5010__s4.json` | `T_segment_c2_i0.2_s40` | `day_5010` | 4 | 1377.2502 | 1377.2502 | Yes | Yes | `usable_volume` | 0.0589 | 950.20 |
| `T_segment_c2_i0.2_s40__day_5010__s5.json` | `T_segment_c2_i0.2_s40` | `day_5010` | 5 | 1389.2312 | 1389.2312 | Yes | Yes | `usable_volume` | 0.0276 | 936.74 |
| `T_segment_c2_i0.2_s40__day_5011__s1.json` | `T_segment_c2_i0.2_s40` | `day_5011` | 1 | 1451.8954 | 1451.8954 | Yes | Yes | `usable_volume` | 0.0027 | 949.94 |
| `T_segment_c2_i0.2_s40__day_5011__s2.json` | `T_segment_c2_i0.2_s40` | `day_5011` | 2 | 1400.7571 | 1400.7571 | Yes | Yes | `usable_volume` | 0.0136 | 940.59 |
| `T_segment_c2_i0.2_s40__day_5011__s3.json` | `T_segment_c2_i0.2_s40` | `day_5011` | 3 | 1433.2120 | 1433.2120 | Yes | Yes | `usable_volume` | 0.0541 | 958.69 |
| `T_segment_c2_i0.2_s40__day_5011__s5.json` | `T_segment_c2_i0.2_s40` | `day_5011` | 5 | 1427.8260 | 1427.8260 | Yes | Yes | `usable_volume` | 0.0074 | 938.07 |
| `T_segment_c2_i0.2_s40__day_5012__s2.json` | `T_segment_c2_i0.2_s40` | `day_5012` | 2 | 1469.0930 | 1469.0930 | Yes | Yes | `usable_volume` | 0.0123 | 954.26 |
| `T_segment_c2_i0.2_s40__day_5012__s5.json` | `T_segment_c2_i0.2_s40` | `day_5012` | 5 | 1446.3114 | 1446.3114 | Yes | Yes | `usable_volume` | 0.0011 | 949.55 |
| `T_segment_c2_i0.2_s40__day_5013__s3.json` | `T_segment_c2_i0.2_s40` | `day_5013` | 3 | 1428.3710 | 1428.3710 | Yes | Yes | `usable_volume` | 0.0005 | 955.87 |
| `T_segment_c2_i0.2_s40__day_5013__s5.json` | `T_segment_c2_i0.2_s40` | `day_5013` | 5 | 1466.1594 | 1466.1594 | Yes | Yes | `usable_volume` | 0.0110 | 955.77 |
| `T_segment_c2_i0.2_s40__day_5014__s4.json` | `T_segment_c2_i0.2_s40` | `day_5014` | 4 | 1383.2471 | 1383.2471 | Yes | Yes | `usable_volume` | 0.0021 | 952.00 |
| `T_segment_c2_i0.2_s40__day_5015__s3.json` | `T_segment_c2_i0.2_s40` | `day_5015` | 3 | 1463.2780 | 1463.2780 | Yes | Yes | `usable_volume` | 0.0039 | 954.91 |
| `T_segment_c2_i0.2_s40__day_5015__s4.json` | `T_segment_c2_i0.2_s40` | `day_5015` | 4 | 1502.6845 | 1502.6845 | Yes | Yes | `usable_volume` | 0.0027 | 958.64 |
| `T_segment_c2_i0.2_s40__day_5015__s5.json` | `T_segment_c2_i0.2_s40` | `day_5015` | 5 | 1500.0251 | 1500.0251 | Yes | Yes | `usable_volume` | 0.0032 | 957.59 |
| `T_segment_c2_i0.2_s40__day_5016__s5.json` | `T_segment_c2_i0.2_s40` | `day_5016` | 5 | 1486.4197 | 1486.4197 | Yes | Yes | `usable_volume` | 0.0503 | 957.05 |
| `T_segment_c2_i0.2_s40__day_5017__s1.json` | `T_segment_c2_i0.2_s40` | `day_5017` | 1 | 1440.4170 | 1440.4170 | Yes | Yes | `usable_volume` | 0.0001 | 941.52 |

*Showing 30 of 190 plans breaking GA hard limits. See the full per-plan CSV for all 619 plans.*
