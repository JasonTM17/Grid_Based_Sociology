# Tổng hợp Thí nghiệm Bổ sung Chuẩn mực Học thuật (M1 — Exp A–E)

Mọi số liệu dưới đây được tính tự động và tái lập hoàn toàn từ `scripts/analysis/academic_rigor_experiments.py`.

## Exp A — Nested Temporal Cross-Validation (Outer 2018–2022 & 2019–2022)

| task           | window_label   | model              |   nested_score |   non_nested_same_outer |   selection_optimism |   ref_2017_2022_non_nested |
|:---------------|:---------------|:-------------------|---------------:|------------------------:|---------------------:|---------------------------:|
| regression     | 2018-2022      | Ridge              |         0.2786 |                  0.2789 |               0.0003 |                     0.2652 |
| regression     | 2019-2022      | Ridge              |         0.305  |                  0.3108 |               0.0058 |                     0.2652 |
| regression     | 2018-2022      | ElasticNet         |         0.2854 |                  0.3007 |               0.0153 |                     0.2689 |
| regression     | 2019-2022      | ElasticNet         |         0.3159 |                  0.3314 |               0.0155 |                     0.2689 |
| regression     | 2018-2022      | RF                 |         0.1741 |                  0.1834 |               0.0093 |                     0.1966 |
| regression     | 2019-2022      | RF                 |         0.2337 |                  0.24   |               0.0062 |                     0.1966 |
| regression     | 2018-2022      | Delta6.1 Ridge     |         0.2883 |                  0.2883 |               0      |                     0.2732 |
| regression     | 2019-2022      | Delta6.1 Ridge     |         0.3047 |                  0.3059 |               0.0012 |                     0.2732 |
| regression     | 2018-2022      | AR(1) Ridge        |         0.3066 |                  0.3068 |               0.0002 |                     0.2678 |
| regression     | 2019-2022      | AR(1) Ridge        |         0.3058 |                  0.3097 |               0.0039 |                     0.2678 |
| regression     | 2018-2022      | Carry-Forward      |         0.1785 |                  0.1785 |               0      |                     0.1453 |
| regression     | 2019-2022      | Carry-Forward      |         0.1561 |                  0.1561 |               0      |                     0.1453 |
| classification | 2018-2022      | RF balanced        |         0.4795 |                  0.5306 |               0.0511 |                     0.5238 |
| classification | 2019-2022      | RF balanced        |         0.4997 |                  0.5585 |               0.0589 |                     0.5238 |
| classification | 2018-2022      | LR balanced        |         0.4651 |                  0.4699 |               0.0048 |                     0.4861 |
| classification | 2019-2022      | LR balanced        |         0.4854 |                  0.4915 |               0.006  |                     0.4861 |
| classification | 2018-2022      | GaussianNB         |         0.5559 |                  0.5559 |               0      |                     0.5144 |
| classification | 2019-2022      | GaussianNB         |         0.5661 |                  0.5661 |               0      |                     0.5144 |
| classification | 2018-2022      | GaussianNB_fixed   |         0.5559 |                  0.5559 |               0      |                     0.5144 |
| classification | 2019-2022      | GaussianNB_fixed   |         0.5661 |                  0.5661 |               0      |                     0.5144 |
| classification | 2018-2022      | Always-1           |         0.4085 |                  0.4085 |               0      |                     0.4001 |
| classification | 2019-2022      | Always-1           |         0.434  |                  0.434  |               0      |                     0.4001 |
| classification | 2018-2022      | Expanding Majority |         0.2125 |                  0.2125 |               0      |                     0.2282 |
| classification | 2019-2022      | Expanding Majority |         0.1761 |                  0.1761 |               0      |                     0.2282 |

### Độ ổn định chọn cấu hình STING nội bộ (`predict_sweep < outer_year`)

|   outer_year | window_label              | model                    | chosen_params                              |   winner_score |   frozen_score |   ari_vs_frozen_2d |
|-------------:|:--------------------------|:-------------------------|:-------------------------------------------|---------------:|---------------:|-------------------:|
|         2018 | train<=2015,val=2016-2017 | sd_4_4+sd_6_3 (3/3/4/2)  | n_pass=7/224; frz_pass=False; frz_rank=173 |         0.6217 |        -0.1103 |            -0.0022 |
|         2019 | train<=2016,val=2017-2018 | sd_4_3+sd_6_3 (3/3/4/2)  | n_pass=5/224; frz_pass=False; frz_rank=169 |         0.582  |        -0.0331 |             0.0617 |
|         2020 | train<=2017,val=2018-2019 | sd_4_1+sd_4_3 (3/3/12/2) | n_pass=1/224; frz_pass=False; frz_rank=160 |         0.5077 |         0.1059 |             0.1378 |
|         2021 | train<=2018,val=2019-2020 | sd_6_1+sd_6_3 (3/3/5/2)  | n_pass=1/224; frz_pass=False; frz_rank=175 |         0.6445 |         0.132  |             0.2716 |
|         2022 | train<=2019,val=2020-2021 | sd_4_1+sd_4_2 (3/4/5/2)  | n_pass=3/224; frz_pass=False; frz_rank=155 |         0.5705 |         0.3631 |             0.1959 |
|         2023 | train<=2020,val=2021-2022 | sd_4_2+sd_6_1 (3/4/5/2)  | n_pass=4/224; frz_pass=True; frz_rank=1    |         0.6213 |         0.6213 |             1      |

## Exp B — Hiệu chỉnh Xác suất, Chỉ số Không Ngưỡng & Đối soát RF (50 vs 300)

| regime        | model               | calibration   | threshold_mode   |   threshold |   roc_auc |   pr_auc_pos1 |   pr_auc_pos0 |   brier |    ece |   macro_f1 |   balanced_acc |
|:--------------|:--------------------|:--------------|:-----------------|------------:|----------:|--------------:|--------------:|--------:|-------:|-----------:|---------------:|
| oof_2017_2022 | Prevalence_Constant | uncalibrated  | fixed_0.50       |      0.5    |    0.6772 |        0.784  |        0.4432 |  0.3945 | 0.4375 |     0.2417 |         0.5    |
| holdout_2024  | Prevalence_Constant | uncalibrated  | fixed_0.50       |      0.5    |    0.5    |        0.8136 |        0.1864 |  0.3229 | 0.4138 |     0.1571 |         0.5    |
| oof_2017_2022 | RF_bal              | uncalibrated  | fixed_0.50       |      0.5    |    0.6128 |        0.7623 |        0.3875 |  0.2331 | 0.144  |     0.5514 |         0.5545 |
| oof_2017_2022 | RF_bal              | uncalibrated  | causal_tau_f1    |      0.3533 |    0.6128 |        0.7623 |        0.3875 |  0.2331 | 0.144  |     0.4589 |         0.5123 |
| oof_2017_2022 | RF_bal              | uncalibrated  | causal_tau_bal   |      0.3283 |    0.6128 |        0.7623 |        0.3875 |  0.2331 | 0.144  |     0.4604 |         0.5143 |
| holdout_2024  | RF_bal              | uncalibrated  | fixed_0.50       |      0.5    |    0.6307 |        0.8403 |        0.4071 |  0.188  | 0.2234 |     0.5686 |         0.5777 |
| holdout_2024  | RF_bal              | uncalibrated  | causal_tau_f1    |      0.55   |    0.6307 |        0.8403 |        0.4071 |  0.188  | 0.2234 |     0.5786 |         0.6023 |
| holdout_2024  | RF_bal              | uncalibrated  | causal_tau_bal   |      0.6    |    0.6307 |        0.8403 |        0.4071 |  0.188  | 0.2234 |     0.5712 |         0.6165 |
| oof_2017_2022 | RF_bal              | platt         | fixed_0.50       |      0.5    |    0.6821 |        0.7999 |        0.4686 |  0.2802 | 0.2768 |     0.4045 |         0.5428 |
| oof_2017_2022 | RF_bal              | platt         | causal_tau_f1    |      0.36   |    0.6821 |        0.7999 |        0.4686 |  0.2802 | 0.2768 |     0.5409 |         0.5478 |
| oof_2017_2022 | RF_bal              | platt         | causal_tau_bal   |      0.3617 |    0.6821 |        0.7999 |        0.4686 |  0.2802 | 0.2768 |     0.5409 |         0.5478 |
| holdout_2024  | RF_bal              | platt         | fixed_0.50       |      0.5    |    0.7045 |        0.9024 |        0.4651 |  0.2094 | 0.2468 |     0.4486 |         0.5    |
| holdout_2024  | RF_bal              | platt         | causal_tau_f1    |      0.37   |    0.7045 |        0.9024 |        0.4651 |  0.2094 | 0.2468 |     0.4486 |         0.5    |
| holdout_2024  | RF_bal              | platt         | causal_tau_bal   |      0.39   |    0.7045 |        0.9024 |        0.4651 |  0.2094 | 0.2468 |     0.4486 |         0.5    |
| oof_2017_2022 | RF_bal              | isotonic      | fixed_0.50       |      0.5    |    0.6476 |        0.7879 |        0.4289 |  0.2811 | 0.2721 |     0.4232 |         0.5571 |
| oof_2017_2022 | RF_bal              | isotonic      | causal_tau_f1    |      0.3617 |    0.6476 |        0.7879 |        0.4289 |  0.2811 | 0.2721 |     0.5493 |         0.5512 |
| oof_2017_2022 | RF_bal              | isotonic      | causal_tau_bal   |      0.3183 |    0.6476 |        0.7879 |        0.4289 |  0.2811 | 0.2721 |     0.5391 |         0.5426 |
| holdout_2024  | RF_bal              | isotonic      | fixed_0.50       |      0.5    |    0.6894 |        0.8926 |        0.3319 |  0.2087 | 0.2547 |     0.5655 |         0.5634 |
| holdout_2024  | RF_bal              | isotonic      | causal_tau_f1    |      0.35   |    0.6894 |        0.8926 |        0.3319 |  0.2087 | 0.2547 |     0.4486 |         0.5    |
| holdout_2024  | RF_bal              | isotonic      | causal_tau_bal   |      0.38   |    0.6894 |        0.8926 |        0.3319 |  0.2087 | 0.2547 |     0.4486 |         0.5    |
| oof_2017_2022 | RF_unw              | uncalibrated  | fixed_0.50       |      0.5    |    0.6433 |        0.7747 |        0.4239 |  0.315  | 0.3237 |     0.4787 |         0.5799 |
| oof_2017_2022 | RF_unw              | uncalibrated  | causal_tau_f1    |      0.1367 |    0.6433 |        0.7747 |        0.4239 |  0.315  | 0.3237 |     0.4157 |         0.4945 |
| oof_2017_2022 | RF_unw              | uncalibrated  | causal_tau_bal   |      0.135  |    0.6433 |        0.7747 |        0.4239 |  0.315  | 0.3237 |     0.4157 |         0.4945 |
| holdout_2024  | RF_unw              | uncalibrated  | fixed_0.50       |      0.5    |    0.715  |        0.8859 |        0.4425 |  0.2054 | 0.2697 |     0.6004 |         0.6619 |
| holdout_2024  | RF_unw              | uncalibrated  | causal_tau_f1    |      0.38   |    0.715  |        0.8859 |        0.4425 |  0.2054 | 0.2697 |     0.699  |         0.6856 |
| holdout_2024  | RF_unw              | uncalibrated  | causal_tau_bal   |      0.38   |    0.715  |        0.8859 |        0.4425 |  0.2054 | 0.2697 |     0.699  |         0.6856 |
| oof_2017_2022 | RF_unw              | platt         | fixed_0.50       |      0.5    |    0.6739 |        0.7895 |        0.4629 |  0.269  | 0.2586 |     0.4664 |         0.5742 |
| oof_2017_2022 | RF_unw              | platt         | causal_tau_f1    |      0.3667 |    0.6739 |        0.7895 |        0.4629 |  0.269  | 0.2586 |     0.5409 |         0.5478 |
| oof_2017_2022 | RF_unw              | platt         | causal_tau_bal   |      0.3767 |    0.6739 |        0.7895 |        0.4629 |  0.269  | 0.2586 |     0.5409 |         0.5478 |
| holdout_2024  | RF_unw              | platt         | fixed_0.50       |      0.5    |    0.4394 |        0.7828 |        0.2554 |  0.2053 | 0.2295 |     0.4486 |         0.5    |
| holdout_2024  | RF_unw              | platt         | causal_tau_f1    |      0.42   |    0.4394 |        0.7828 |        0.2554 |  0.2053 | 0.2295 |     0.4486 |         0.5    |
| holdout_2024  | RF_unw              | platt         | causal_tau_bal   |      0.42   |    0.4394 |        0.7828 |        0.2554 |  0.2053 | 0.2295 |     0.4486 |         0.5    |
| oof_2017_2022 | RF_unw              | isotonic      | fixed_0.50       |      0.5    |    0.5904 |        0.7299 |        0.4197 |  0.2674 | 0.2314 |     0.5175 |         0.5428 |
| oof_2017_2022 | RF_unw              | isotonic      | causal_tau_f1    |      0.4333 |    0.5904 |        0.7299 |        0.4197 |  0.2674 | 0.2314 |     0.6018 |         0.6128 |
| oof_2017_2022 | RF_unw              | isotonic      | causal_tau_bal   |      0.3617 |    0.5904 |        0.7299 |        0.4197 |  0.2674 | 0.2314 |     0.6157 |         0.613  |
| holdout_2024  | RF_unw              | isotonic      | fixed_0.50       |      0.5    |    0.4271 |        0.7766 |        0.2039 |  0.2172 | 0.2364 |     0.5295 |         0.5284 |
| holdout_2024  | RF_unw              | isotonic      | causal_tau_f1    |      0.4    |    0.4271 |        0.7766 |        0.2039 |  0.2172 | 0.2364 |     0.4486 |         0.5    |
| holdout_2024  | RF_unw              | isotonic      | causal_tau_bal   |      0.42   |    0.4271 |        0.7766 |        0.2039 |  0.2172 | 0.2364 |     0.4434 |         0.4896 |
| oof_2017_2022 | LR_bal              | uncalibrated  | fixed_0.50       |      0.5    |    0.5248 |        0.6902 |        0.3412 |  0.2331 | 0.1043 |     0.4884 |         0.5108 |
| oof_2017_2022 | LR_bal              | uncalibrated  | causal_tau_f1    |      0.5983 |    0.5248 |        0.6902 |        0.3412 |  0.2331 | 0.1043 |     0.4796 |         0.4804 |
| oof_2017_2022 | LR_bal              | uncalibrated  | causal_tau_bal   |      0.5517 |    0.5248 |        0.6902 |        0.3412 |  0.2331 | 0.1043 |     0.4656 |         0.4721 |
| holdout_2024  | LR_bal              | uncalibrated  | fixed_0.50       |      0.5    |    0.4602 |        0.753  |        0.272  |  0.2083 | 0.2372 |     0.595  |         0.5985 |
| holdout_2024  | LR_bal              | uncalibrated  | causal_tau_f1    |      0.59   |    0.4602 |        0.753  |        0.272  |  0.2083 | 0.2372 |     0.553  |         0.5814 |
| holdout_2024  | LR_bal              | uncalibrated  | causal_tau_bal   |      0.59   |    0.4602 |        0.753  |        0.272  |  0.2083 | 0.2372 |     0.553  |         0.5814 |
| oof_2017_2022 | LR_bal              | platt         | fixed_0.50       |      0.5    |    0.655  |        0.7873 |        0.4192 |  0.2712 | 0.2556 |     0.4757 |         0.5779 |
| oof_2017_2022 | LR_bal              | platt         | causal_tau_f1    |      0.385  |    0.655  |        0.7873 |        0.4192 |  0.2712 | 0.2556 |     0.5602 |         0.5601 |
| oof_2017_2022 | LR_bal              | platt         | causal_tau_bal   |      0.3667 |    0.655  |        0.7873 |        0.4192 |  0.2712 | 0.2556 |     0.5311 |         0.5346 |
| holdout_2024  | LR_bal              | platt         | fixed_0.50       |      0.5    |    0.6269 |        0.8732 |        0.3618 |  0.2018 | 0.2267 |     0.4486 |         0.5    |
| holdout_2024  | LR_bal              | platt         | causal_tau_f1    |      0.41   |    0.6269 |        0.8732 |        0.3618 |  0.2018 | 0.2267 |     0.4486 |         0.5    |
| holdout_2024  | LR_bal              | platt         | causal_tau_bal   |      0.42   |    0.6269 |        0.8732 |        0.3618 |  0.2018 | 0.2267 |     0.4486 |         0.5    |
| oof_2017_2022 | LR_bal              | isotonic      | fixed_0.50       |      0.5    |    0.6217 |        0.7578 |        0.3971 |  0.2604 | 0.2137 |     0.5376 |         0.6016 |
| oof_2017_2022 | LR_bal              | isotonic      | causal_tau_f1    |      0.41   |    0.6217 |        0.7578 |        0.3971 |  0.2604 | 0.2137 |     0.5421 |         0.5435 |
| oof_2017_2022 | LR_bal              | isotonic      | causal_tau_bal   |      0.4683 |    0.6217 |        0.7578 |        0.3971 |  0.2604 | 0.2137 |     0.5    |         0.519  |
| holdout_2024  | LR_bal              | isotonic      | fixed_0.50       |      0.5    |    0.4195 |        0.7569 |        0.2188 |  0.2056 | 0.2398 |     0.5036 |         0.5142 |
| holdout_2024  | LR_bal              | isotonic      | causal_tau_f1    |      0.48   |    0.4195 |        0.7569 |        0.2188 |  0.2056 | 0.2398 |     0.4381 |         0.4792 |
| holdout_2024  | LR_bal              | isotonic      | causal_tau_bal   |      0.48   |    0.4195 |        0.7569 |        0.2188 |  0.2056 | 0.2398 |     0.4381 |         0.4792 |
| oof_2017_2022 | LR_unw              | uncalibrated  | fixed_0.50       |      0.5    |    0.6052 |        0.7562 |        0.4158 |  0.3014 | 0.2822 |     0.5027 |         0.5731 |
| oof_2017_2022 | LR_unw              | uncalibrated  | causal_tau_f1    |      0.1467 |    0.6052 |        0.7562 |        0.4158 |  0.3014 | 0.2822 |     0.4407 |         0.5074 |
| oof_2017_2022 | LR_unw              | uncalibrated  | causal_tau_bal   |      0.1667 |    0.6052 |        0.7562 |        0.4158 |  0.3014 | 0.2822 |     0.5385 |         0.5441 |
| holdout_2024  | LR_unw              | uncalibrated  | fixed_0.50       |      0.5    |    0.464  |        0.7557 |        0.2726 |  0.2508 | 0.3344 |     0.5406 |         0.571  |
| holdout_2024  | LR_unw              | uncalibrated  | causal_tau_f1    |      0.28   |    0.464  |        0.7557 |        0.2726 |  0.2508 | 0.3344 |     0.5137 |         0.5246 |
| holdout_2024  | LR_unw              | uncalibrated  | causal_tau_bal   |      0.4    |    0.464  |        0.7557 |        0.2726 |  0.2508 | 0.3344 |     0.595  |         0.5985 |
| oof_2017_2022 | LR_unw              | platt         | fixed_0.50       |      0.5    |    0.6473 |        0.7814 |        0.4074 |  0.2669 | 0.2459 |     0.505  |         0.5958 |
| oof_2017_2022 | LR_unw              | platt         | causal_tau_f1    |      0.39   |    0.6473 |        0.7814 |        0.4074 |  0.2669 | 0.2459 |     0.5409 |         0.5478 |
| oof_2017_2022 | LR_unw              | platt         | causal_tau_bal   |      0.3217 |    0.6473 |        0.7814 |        0.4074 |  0.2669 | 0.2459 |     0.5502 |         0.553  |
| holdout_2024  | LR_unw              | platt         | fixed_0.50       |      0.5    |    0.5379 |        0.8305 |        0.2891 |  0.2011 | 0.2229 |     0.4486 |         0.5    |
| holdout_2024  | LR_unw              | platt         | causal_tau_f1    |      0.42   |    0.5379 |        0.8305 |        0.2891 |  0.2011 | 0.2229 |     0.4486 |         0.5    |
| holdout_2024  | LR_unw              | platt         | causal_tau_bal   |      0.43   |    0.5379 |        0.8305 |        0.2891 |  0.2011 | 0.2229 |     0.4486 |         0.5    |
| oof_2017_2022 | LR_unw              | isotonic      | fixed_0.50       |      0.5    |    0.5993 |        0.7485 |        0.3923 |  0.2612 | 0.216  |     0.5323 |         0.5976 |
| oof_2017_2022 | LR_unw              | isotonic      | causal_tau_f1    |      0.3583 |    0.5993 |        0.7485 |        0.3923 |  0.2612 | 0.216  |     0.5345 |         0.54   |
| oof_2017_2022 | LR_unw              | isotonic      | causal_tau_bal   |      0.32   |    0.5993 |        0.7485 |        0.3923 |  0.2612 | 0.216  |     0.539  |         0.5458 |
| holdout_2024  | LR_unw              | isotonic      | fixed_0.50       |      0.5    |    0.4318 |        0.7494 |        0.2152 |  0.2025 | 0.2362 |     0.4381 |         0.4792 |
| holdout_2024  | LR_unw              | isotonic      | causal_tau_f1    |      0.44   |    0.4318 |        0.7494 |        0.2152 |  0.2025 | 0.2362 |     0.4486 |         0.5    |
| holdout_2024  | LR_unw              | isotonic      | causal_tau_bal   |      0.5    |    0.4318 |        0.7494 |        0.2152 |  0.2025 | 0.2362 |     0.4381 |         0.4792 |
| oof_2017_2022 | GNB                 | uncalibrated  | fixed_0.50       |      0.5    |    0.6779 |        0.8129 |        0.4441 |  0.2488 | 0.1808 |     0.6283 |         0.6576 |
| oof_2017_2022 | GNB                 | uncalibrated  | causal_tau_f1    |      0.2067 |    0.6779 |        0.8129 |        0.4441 |  0.2488 | 0.1808 |     0.5277 |         0.5355 |
| oof_2017_2022 | GNB                 | uncalibrated  | causal_tau_bal   |      0.25   |    0.6779 |        0.8129 |        0.4441 |  0.2488 | 0.1808 |     0.52   |         0.5274 |
| holdout_2024  | GNB                 | uncalibrated  | fixed_0.50       |      0.5    |    0.5152 |        0.7999 |        0.2513 |  0.2077 | 0.2352 |     0.5655 |         0.5634 |
| holdout_2024  | GNB                 | uncalibrated  | causal_tau_f1    |      0.52   |    0.5152 |        0.7999 |        0.2513 |  0.2077 | 0.2352 |     0.6089 |         0.6089 |
| holdout_2024  | GNB                 | uncalibrated  | causal_tau_bal   |      0.57   |    0.5152 |        0.7999 |        0.2513 |  0.2077 | 0.2352 |     0.649  |         0.6544 |
| oof_2017_2022 | GNB                 | platt         | fixed_0.50       |      0.5    |    0.6688 |        0.7983 |        0.4543 |  0.2697 | 0.2565 |     0.4368 |         0.5629 |
| oof_2017_2022 | GNB                 | platt         | causal_tau_f1    |      0.3783 |    0.6688 |        0.7983 |        0.4543 |  0.2697 | 0.2565 |     0.539  |         0.5458 |
| oof_2017_2022 | GNB                 | platt         | causal_tau_bal   |      0.37   |    0.6688 |        0.7983 |        0.4543 |  0.2697 | 0.2565 |     0.5409 |         0.5478 |
| holdout_2024  | GNB                 | platt         | fixed_0.50       |      0.5    |    0.6458 |        0.8437 |        0.3865 |  0.2089 | 0.2617 |     0.5362 |         0.5455 |
| holdout_2024  | GNB                 | platt         | causal_tau_f1    |      0.41   |    0.6458 |        0.8437 |        0.3865 |  0.2089 | 0.2617 |     0.4486 |         0.5    |
| holdout_2024  | GNB                 | platt         | causal_tau_bal   |      0.41   |    0.6458 |        0.8437 |        0.3865 |  0.2089 | 0.2617 |     0.4486 |         0.5    |
| oof_2017_2022 | GNB                 | isotonic      | fixed_0.50       |      0.5    |    0.6384 |        0.786  |        0.4132 |  0.267  | 0.2454 |     0.4562 |         0.5727 |
| oof_2017_2022 | GNB                 | isotonic      | causal_tau_f1    |      0.4067 |    0.6384 |        0.786  |        0.4132 |  0.267  | 0.2454 |     0.5532 |         0.5538 |
| oof_2017_2022 | GNB                 | isotonic      | causal_tau_bal   |      0.34   |    0.6384 |        0.786  |        0.4132 |  0.267  | 0.2454 |     0.5024 |         0.5031 |
| holdout_2024  | GNB                 | isotonic      | fixed_0.50       |      0.5    |    0.5852 |        0.8292 |        0.3059 |  0.2083 | 0.263  |     0.5137 |         0.5246 |
| holdout_2024  | GNB                 | isotonic      | causal_tau_f1    |      0.41   |    0.5852 |        0.8292 |        0.3059 |  0.2083 | 0.263  |     0.4434 |         0.4896 |
| holdout_2024  | GNB                 | isotonic      | causal_tau_bal   |      0.45   |    0.5852 |        0.8292 |        0.3059 |  0.2083 | 0.263  |     0.4434 |         0.4896 |
| oof_2017_2022 | SVC_bal             | uncalibrated  | fixed_0.50       |      0.5    |    0.648  |        0.7779 |        0.4425 |  0.3333 | 0.351  |     0.4296 |         0.5612 |
| oof_2017_2022 | SVC_bal             | uncalibrated  | causal_tau_f1    |      0.1283 |    0.648  |        0.7779 |        0.4425 |  0.3333 | 0.351  |     0.4102 |         0.4962 |
| oof_2017_2022 | SVC_bal             | uncalibrated  | causal_tau_bal   |      0.1133 |    0.648  |        0.7779 |        0.4425 |  0.3333 | 0.351  |     0.4043 |         0.498  |
| holdout_2024  | SVC_bal             | uncalibrated  | fixed_0.50       |      0.5    |    0.6326 |        0.876  |        0.3025 |  0.2128 | 0.2481 |     0.553  |         0.5814 |
| holdout_2024  | SVC_bal             | uncalibrated  | causal_tau_f1    |      0.25   |    0.6326 |        0.876  |        0.3025 |  0.2128 | 0.2481 |     0.5036 |         0.5142 |
| holdout_2024  | SVC_bal             | uncalibrated  | causal_tau_bal   |      0.34   |    0.6326 |        0.876  |        0.3025 |  0.2128 | 0.2481 |     0.5662 |         0.5597 |
| oof_2017_2022 | SVC_bal             | platt         | fixed_0.50       |      0.5    |    0.6256 |        0.7787 |        0.4001 |  0.2749 | 0.2552 |     0.4327 |         0.552  |
| oof_2017_2022 | SVC_bal             | platt         | causal_tau_f1    |      0.3933 |    0.6256 |        0.7787 |        0.4001 |  0.2749 | 0.2552 |     0.5339 |         0.5339 |
| oof_2017_2022 | SVC_bal             | platt         | causal_tau_bal   |      0.4083 |    0.6256 |        0.7787 |        0.4001 |  0.2749 | 0.2552 |     0.5235 |         0.5238 |
| holdout_2024  | SVC_bal             | platt         | fixed_0.50       |      0.5    |    0.6913 |        0.9105 |        0.3237 |  0.2024 | 0.2332 |     0.4486 |         0.5    |
| holdout_2024  | SVC_bal             | platt         | causal_tau_f1    |      0.42   |    0.6913 |        0.9105 |        0.3237 |  0.2024 | 0.2332 |     0.4486 |         0.5    |
| holdout_2024  | SVC_bal             | platt         | causal_tau_bal   |      0.43   |    0.6913 |        0.9105 |        0.3237 |  0.2024 | 0.2332 |     0.4486 |         0.5    |
| oof_2017_2022 | SVC_bal             | isotonic      | fixed_0.50       |      0.5    |    0.5614 |        0.7559 |        0.3426 |  0.2848 | 0.2553 |     0.4389 |         0.556  |
| oof_2017_2022 | SVC_bal             | isotonic      | causal_tau_f1    |      0.39   |    0.5614 |        0.7559 |        0.3426 |  0.2848 | 0.2553 |     0.4942 |         0.4942 |
| oof_2017_2022 | SVC_bal             | isotonic      | causal_tau_bal   |      0.36   |    0.5614 |        0.7559 |        0.3426 |  0.2848 | 0.2553 |     0.453  |         0.4524 |
| holdout_2024  | SVC_bal             | isotonic      | fixed_0.50       |      0.5    |    0.6657 |        0.8948 |        0.296  |  0.2013 | 0.2329 |     0.4327 |         0.4688 |
| holdout_2024  | SVC_bal             | isotonic      | causal_tau_f1    |      0.41   |    0.6657 |        0.8948 |        0.296  |  0.2013 | 0.2329 |     0.4486 |         0.5    |
| holdout_2024  | SVC_bal             | isotonic      | causal_tau_bal   |      0.44   |    0.6657 |        0.8948 |        0.296  |  0.2013 | 0.2329 |     0.4486 |         0.5    |
| oof_2017_2022 | SVC_unw             | uncalibrated  | fixed_0.50       |      0.5    |    0.6783 |        0.8043 |        0.449  |  0.3739 | 0.4143 |     0.3072 |         0.517  |
| oof_2017_2022 | SVC_unw             | uncalibrated  | causal_tau_f1    |      0.1433 |    0.6783 |        0.8043 |        0.449  |  0.3739 | 0.4143 |     0.4102 |         0.4962 |
| oof_2017_2022 | SVC_unw             | uncalibrated  | causal_tau_bal   |      0.1433 |    0.6783 |        0.8043 |        0.449  |  0.3739 | 0.4143 |     0.4102 |         0.4962 |
| holdout_2024  | SVC_unw             | uncalibrated  | fixed_0.50       |      0.5    |    0.7045 |        0.9095 |        0.3457 |  0.2712 | 0.3583 |     0.5289 |         0.6591 |
| holdout_2024  | SVC_unw             | uncalibrated  | causal_tau_f1    |      0.21   |    0.7045 |        0.9095 |        0.3457 |  0.2712 | 0.3583 |     0.4381 |         0.4792 |
| holdout_2024  | SVC_unw             | uncalibrated  | causal_tau_bal   |      0.21   |    0.7045 |        0.9095 |        0.3457 |  0.2712 | 0.3583 |     0.4381 |         0.4792 |
| oof_2017_2022 | SVC_unw             | platt         | fixed_0.50       |      0.5    |    0.6809 |        0.7996 |        0.4556 |  0.2714 | 0.2602 |     0.4305 |         0.5589 |
| oof_2017_2022 | SVC_unw             | platt         | causal_tau_f1    |      0.3867 |    0.6809 |        0.7996 |        0.4556 |  0.2714 | 0.2602 |     0.539  |         0.5458 |
| oof_2017_2022 | SVC_unw             | platt         | causal_tau_bal   |      0.3883 |    0.6809 |        0.7996 |        0.4556 |  0.2714 | 0.2602 |     0.5824 |         0.5799 |
| holdout_2024  | SVC_unw             | platt         | fixed_0.50       |      0.5    |    0.7708 |        0.937  |        0.466  |  0.2016 | 0.2339 |     0.4486 |         0.5    |
| holdout_2024  | SVC_unw             | platt         | causal_tau_f1    |      0.39   |    0.7708 |        0.937  |        0.466  |  0.2016 | 0.2339 |     0.4486 |         0.5    |
| holdout_2024  | SVC_unw             | platt         | causal_tau_bal   |      0.41   |    0.7708 |        0.937  |        0.466  |  0.2016 | 0.2339 |     0.4486 |         0.5    |
| oof_2017_2022 | SVC_unw             | isotonic      | fixed_0.50       |      0.5    |    0.6589 |        0.786  |        0.4417 |  0.2767 | 0.2688 |     0.4463 |         0.569  |
| oof_2017_2022 | SVC_unw             | isotonic      | causal_tau_f1    |      0.3717 |    0.6589 |        0.786  |        0.4417 |  0.2767 | 0.2688 |     0.5498 |         0.5501 |
| oof_2017_2022 | SVC_unw             | isotonic      | causal_tau_bal   |      0.4033 |    0.6589 |        0.786  |        0.4417 |  0.2767 | 0.2688 |     0.5468 |         0.5536 |
| holdout_2024  | SVC_unw             | isotonic      | fixed_0.50       |      0.5    |    0.7386 |        0.9298 |        0.4026 |  0.2013 | 0.2601 |     0.5533 |         0.5492 |
| holdout_2024  | SVC_unw             | isotonic      | causal_tau_f1    |      0.38   |    0.7386 |        0.9298 |        0.4026 |  0.2013 | 0.2601 |     0.5362 |         0.5455 |
| holdout_2024  | SVC_unw             | isotonic      | causal_tau_bal   |      0.41   |    0.7386 |        0.9298 |        0.4026 |  0.2013 | 0.2601 |     0.5362 |         0.5455 |

### Đối soát RandomForest `n_estimators` (50 vs 100 vs 300 vs 500)

| model              | best_params                        |   cv_macro_f1 |   oof_roc_auc |   ho_acc |   ho_macro_f1 |   ho_roc_auc |   ho_brier |
|:-------------------|:-----------------------------------|--------------:|--------------:|---------:|--------------:|-------------:|-----------:|
| RF_n50_unweighted  | max_depth=None; min_samples_leaf=2 |        0.3937 |        0.6614 |   0.6271 |        0.5603 |       0.6705 |     0.2206 |
| RF_n50_balanced    | max_depth=6; min_samples_leaf=2    |        0.539  |        0.6638 |   0.7797 |        0.649  |       0.6288 |     0.1834 |
| RF_n100_unweighted | max_depth=None; min_samples_leaf=2 |        0.409  |        0.6682 |   0.6102 |        0.5472 |       0.6686 |     0.218  |
| RF_n100_balanced   | max_depth=6; min_samples_leaf=1    |        0.518  |        0.6655 |   0.7627 |        0.6089 |       0.6231 |     0.189  |
| RF_n300_unweighted | max_depth=None; min_samples_leaf=1 |        0.3972 |        0.6423 |   0.678  |        0.6004 |       0.715  |     0.2054 |
| RF_n300_balanced   | max_depth=6; min_samples_leaf=2    |        0.5238 |        0.6629 |   0.7119 |        0.5686 |       0.6307 |     0.188  |
| RF_n500_unweighted | max_depth=None; min_samples_leaf=1 |        0.4012 |        0.6472 |   0.678  |        0.6004 |       0.7121 |     0.2054 |
| RF_n500_balanced   | max_depth=6; min_samples_leaf=2    |        0.5173 |        0.6643 |   0.7119 |        0.5686 |       0.6402 |     0.1871 |

## Exp C — Suy luận OOF Gộp 63 Tỉnh (n=366), Chẩn đoán Phần dư & Conformal Thích nghi

| comparison                      | metric_or_test   |   estimate |   se_iid |   se_cr1 |   se_inflation |   p_iid |   p_cr1 |   p_wcr |   boot_ci95_lo |   boot_ci95_hi |   p_boot | fold_wins   |
|:--------------------------------|:-----------------|-----------:|---------:|---------:|---------------:|--------:|--------:|--------:|---------------:|---------------:|---------:|:------------|
| Ridge (8F) vs Carry-Forward     | delta_mae        |   -0.00476 |  0.00172 |  0.00147 |        0.85237 | 0.006   | 0.00191 |  0.004  |       -0.00749 |       -0.00196 |  0.002   | 4/6         |
| Ridge (8F) vs Carry-Forward     | delta_mse        |   -0.00111 |  0.00034 |  0.00033 |        0.96313 | 0.00107 | 0.0011  |  0.002  |       -0.00178 |       -0.00048 |  0.003   | 4/6         |
| Panel FE vs Ridge (8F)          | delta_mae        |    0.00035 |  0.00067 |  0.00073 |        1.08638 | 0.60224 | 0.63281 |  0.649  |       -0.0011  |        0.00178 |  0.6087  | 3/6         |
| Panel FE vs Ridge (8F)          | delta_mse        |   -5e-05   |  0.00012 |  0.00012 |        1.07492 | 0.64803 | 0.67228 |  0.702  |       -0.00032 |        0.00018 |  0.70865 | 4/6         |
| Delta6.1 Ridge vs Ridge (8F)    | delta_mae        |   -0.00036 |  0.00028 |  0.00027 |        0.94803 | 0.2005  | 0.18105 |  0.1875 |       -0.00088 |        0.00016 |  0.16292 | 2/6         |
| Delta6.1 Ridge vs Ridge (8F)    | delta_mse        |   -7e-05   |  5e-05   |  5e-05   |        1.07745 | 0.17321 | 0.21006 |  0.22   |       -0.00017 |        4e-05   |  0.22089 | 3/6         |
| Delta6.1 Ridge vs Carry-Forward | delta_mae        |   -0.00513 |  0.00153 |  0.00129 |        0.84419 | 0.00088 | 0.00019 |  0.001  |       -0.00755 |       -0.00264 |  0.001   | 5/6         |
| Delta6.1 Ridge vs Carry-Forward | delta_mse        |   -0.00118 |  0.0003  |  0.00028 |        0.93445 | 0.0001  | 9e-05   |  0.0005 |       -0.00176 |       -0.00064 |  0.001   | 5/6         |
| ElasticNet (8F) vs Ridge (8F)   | delta_mae        |   -1e-05   |  0.00022 |  0.00023 |        1.02025 | 0.97848 | 0.97898 |  0.984  |       -0.00043 |        0.00044 |  0.97951 | 3/6         |
| ElasticNet (8F) vs Ridge (8F)   | delta_mse        |   -4e-05   |  4e-05   |  4e-05   |        1.07155 | 0.31807 | 0.35442 |  0.3415 |       -0.00011 |        4e-05   |  0.34883 | 4/6         |

### Chẩn đoán Phần dư (BP Koenker, Shapiro–Wilk, Jarque–Bera, Lag-1 Autocorrelation)

| comparison     | metric_or_test           | regime        |   n | note                                                                                                                                 |
|:---------------|:-------------------------|:--------------|----:|:-------------------------------------------------------------------------------------------------------------------------------------|
| Ridge (8F)     | bp_8f_and_normality      | oof_2017_2022 | 366 | BP_8F LM=12.715 (p=0.1220); BP_log_pop LM=1.210 (p=0.2713); SW W=0.9967 (p=0.6675); JB=0.654 (p=0.7209); skew=-0.061, ex_kurt=0.167  |
| Ridge (8F)     | panel_lag1_autocorr      | oof_2017_2022 | 301 | n_pairs=301, r1=-0.1533, rho_hat=-0.1551, SE_CR1=0.0590, p_CR1=0.0108, DW_panel=2.1591                                               |
| Ridge (8F)     | bp_8f_and_normality      | holdout_2024  |  59 | BP_8F LM=15.409 (p=0.0517); BP_log_pop LM=2.406 (p=0.1209); SW W=0.9804 (p=0.4566); JB=0.678 (p=0.7124); skew=-0.066, ex_kurt=-0.508 |
| Ridge (8F)     | holdout_lag1_vs_2022_oof | holdout_2024  |  57 | n_matched=57, r1=-0.2460, slope=-0.2082 (p_ols=0.0651), spearman_r=-0.2611 (p=0.0497)                                                |
| Panel FE       | bp_8f_and_normality      | oof_2017_2022 | 366 | BP_8F LM=12.487 (p=0.1308); BP_log_pop LM=0.558 (p=0.4551); SW W=0.9967 (p=0.6488); JB=0.086 (p=0.9581); skew=-0.008, ex_kurt=0.073  |
| Panel FE       | panel_lag1_autocorr      | oof_2017_2022 | 301 | n_pairs=301, r1=-0.1431, rho_hat=-0.1436, SE_CR1=0.0583, p_CR1=0.0166, DW_panel=2.0657                                               |
| Panel FE       | bp_8f_and_normality      | holdout_2024  |  59 | BP_8F LM=14.422 (p=0.0714); BP_log_pop LM=2.390 (p=0.1221); SW W=0.9898 (p=0.9014); JB=0.135 (p=0.9346); skew=-0.000, ex_kurt=-0.235 |
| Panel FE       | holdout_lag1_vs_2022_oof | holdout_2024  |  57 | n_matched=57, r1=-0.2754, slope=-0.2368 (p_ols=0.0381), spearman_r=-0.2990 (p=0.0239)                                                |
| Delta6.1 Ridge | bp_8f_and_normality      | oof_2017_2022 | 366 | BP_8F LM=12.770 (p=0.1200); BP_log_pop LM=1.191 (p=0.2752); SW W=0.9962 (p=0.5288); JB=0.783 (p=0.6759); skew=-0.058, ex_kurt=0.195  |
| Delta6.1 Ridge | panel_lag1_autocorr      | oof_2017_2022 | 301 | n_pairs=301, r1=-0.1927, rho_hat=-0.1942, SE_CR1=0.0554, p_CR1=0.0009, DW_panel=2.1902                                               |
| Delta6.1 Ridge | bp_8f_and_normality      | holdout_2024  |  59 | BP_8F LM=15.844 (p=0.0447); BP_log_pop LM=2.719 (p=0.0992); SW W=0.9809 (p=0.4805); JB=0.565 (p=0.7539); skew=-0.062, ex_kurt=-0.463 |
| Delta6.1 Ridge | holdout_lag1_vs_2022_oof | holdout_2024  |  57 | n_matched=57, r1=-0.2804, slope=-0.2401 (p_ols=0.0347), spearman_r=-0.3037 (p=0.0217)                                                |

### Conformal Thích nghi (Trung bình 5 mốc out-of-time 2019→2023 / target 2020→2024)

| metric_or_test   | comparison         |   mean_cov |   mean_width |   mean_winkler |   alert_precision |   alert_recall |
|:-----------------|:-------------------|-----------:|-------------:|---------------:|------------------:|---------------:|
| conformal_90%    | Pooled_Split       |     0.9101 |       0.282  |         0.3487 |            0.2048 |         0.8095 |
| conformal_90%    | Rolling_W2         |     0.9167 |       0.2822 |         0.3521 |            0.2048 |         0.8095 |
| conformal_90%    | Rolling_W3         |     0.9101 |       0.284  |         0.3498 |            0.2024 |         0.8095 |
| conformal_90%    | ExpWeighted_rho0.5 |     0.9167 |       0.2877 |         0.3577 |            0.2073 |         0.8095 |
| conformal_90%    | ExpWeighted_rho0.7 |     0.9201 |       0.2836 |         0.3526 |            0.2048 |         0.8095 |
| conformal_90%    | Normalized_Split   |     0.9205 |       0.3334 |         0.3976 |            0.1382 |         0.8095 |
| conformal_90%    | OOF_CQR            |     0.9168 |       0.3122 |         0.3702 |            0.1957 |         0.8571 |
| conformal_80%    | Pooled_Split       |     0.8242 |       0.218  |         0.2912 |            0.2745 |         0.6667 |
| conformal_80%    | Rolling_W2         |     0.7869 |       0.2154 |         0.2951 |            0.2857 |         0.6667 |
| conformal_80%    | Rolling_W3         |     0.8072 |       0.2168 |         0.2913 |            0.28   |         0.6667 |
| conformal_80%    | ExpWeighted_rho0.5 |     0.8072 |       0.219  |         0.2946 |            0.25   |         0.619  |
| conformal_80%    | ExpWeighted_rho0.7 |     0.8072 |       0.2173 |         0.2927 |            0.2549 |         0.619  |
| conformal_80%    | Normalized_Split   |     0.871  |       0.2562 |         0.3155 |            0.2048 |         0.8095 |
| conformal_80%    | OOF_CQR            |     0.8341 |       0.2473 |         0.3102 |            0.2143 |         0.7143 |

## Exp D — Baseline Không Giám sát, Mẫu Chung (631/680) & 200 Bootstrap Tỉnh

### Silhouette trên mẫu chung (`n=631` & `n=680`)

| dataset           | method                          |   n_common |   k |   noise_ratio |   silhouette_own |   silhouette_common |   ari_full_vs_sting |
|:------------------|:--------------------------------|-----------:|----:|--------------:|-----------------:|--------------------:|--------------------:|
| 2011-2023 (n=808) | STING (3/4/5/2)                 |        631 |   3 |        0.1955 |           0.3611 |              0.3658 |              1      |
| 2011-2023 (n=808) | KMeans (k=2)                    |        631 |   2 |        0      |           0.4447 |              0.4565 |              0.1657 |
| 2011-2023 (n=808) | KMeans (k=3)                    |        631 |   3 |        0      |           0.3355 |              0.3485 |              0.1387 |
| 2011-2023 (n=808) | KMeans (k=4)                    |        631 |   4 |        0      |           0.3637 |              0.3772 |              0.0824 |
| 2011-2023 (n=808) | KMeans (k=5)                    |        631 |   5 |        0      |           0.3338 |              0.3473 |              0.0703 |
| 2011-2023 (n=808) | DBSCAN (eps=0.2, min_samples=5) |        631 |   5 |        0.1423 |           0.2182 |              0.2575 |              0.6473 |
| 2011-2023 (n=808) | Agglomerative Ward (k=3)        |        631 |   3 |        0      |           0.339  |              0.3716 |              0.2088 |
| 2011-2023 (n=808) | GMM full (k=3)                  |        631 |   3 |        0      |           0.3399 |              0.3403 |              0.1966 |
| 2011-2024 (n=869) | STING (3/4/5/2)                 |        680 |   3 |        0.1968 |           0.3759 |              0.3802 |              1      |
| 2011-2024 (n=869) | KMeans (k=2)                    |        680 |   2 |        0      |           0.4472 |              0.4605 |              0.1507 |
| 2011-2024 (n=869) | KMeans (k=3)                    |        680 |   3 |        0      |           0.3354 |              0.3499 |              0.1295 |
| 2011-2024 (n=869) | KMeans (k=4)                    |        680 |   4 |        0      |           0.3649 |              0.3818 |              0.0818 |
| 2011-2024 (n=869) | KMeans (k=5)                    |        680 |   5 |        0      |           0.3311 |              0.348  |              0.0645 |
| 2011-2024 (n=869) | DBSCAN (eps=0.2, min_samples=5) |        680 |   6 |        0.1381 |           0.1682 |              0.274  |              0.666  |
| 2011-2024 (n=869) | Agglomerative Ward (k=3)        |        680 |   3 |        0      |           0.3393 |              0.3158 |              0.2431 |
| 2011-2024 (n=869) | GMM full (k=3)                  |        680 |   3 |        0      |           0.33   |              0.3487 |              0.158  |

### Ổn định Bootstrap Cụm 63 Tỉnh (B=200)

| dataset                  | method                          |   k |   noise_ratio |   retention_mean |   retention_ci95_lo |   retention_ci95_hi |   ari_vs_orig |   sil_boot_mean |
|:-------------------------|:--------------------------------|----:|--------------:|-----------------:|--------------------:|--------------------:|--------------:|----------------:|
| 2011-2023 (n=808, B=200) | STING (3/4/5/2)                 |   5 |        0.1955 |           0.8742 |              0.8138 |              0.9407 |        0.6371 |          0.1675 |
| 2011-2023 (n=808, B=200) | KMeans (k=2)                    |   2 |        0      |           0.9767 |              0.9255 |              1      |        0.9105 |          0.4434 |
| 2011-2023 (n=808, B=200) | KMeans (k=3)                    |   3 |        0      |           0.8721 |              0.6856 |              0.9888 |        0.6931 |          0.3589 |
| 2011-2023 (n=808, B=200) | Agglomerative Ward (k=3)        |   3 |        0      |           0.7071 |              0.5185 |              0.9269 |        0.4746 |          0.3356 |
| 2011-2023 (n=808, B=200) | DBSCAN (eps=0.2, min_samples=5) |  12 |        0.1423 |           0.8656 |              0.8029 |              0.9215 |        0.6724 |         -0.08   |

## Exp E — Cửa sổ Trượt vs Mở rộng, `significance_z` & `query_top_down`

| window_or_param   | method           |   n_train |    mae |   rmse |     r2 |    bias | note                               |
|:------------------|:-----------------|----------:|-------:|-------:|-------:|--------:|:-----------------------------------|
| expanding         | Carry-Forward    |       589 | 0.0706 | 0.0884 | 0.1816 | -0.0053 | 2024_bias=+0.0333; 2024_MAE=0.0683 |
| expanding         | Ridge_fixed_a0.1 |       589 | 0.0669 | 0.0822 | 0.2958 |  0      | 2024_bias=+0.0304; 2024_MAE=0.0640 |
| expanding         | Ridge_tuned      |       589 | 0.0669 | 0.0822 | 0.2957 |  0.0001 | 2024_bias=+0.0304; 2024_MAE=0.0640 |
| expanding         | ElasticNet_fixed |       589 | 0.0668 | 0.0817 | 0.3033 |  0.0008 | 2024_bias=+0.0297; 2024_MAE=0.0637 |
| expanding         | ElasticNet_tuned |       589 | 0.0666 | 0.0813 | 0.3108 | -0.0001 | 2024_bias=+0.0269; 2024_MAE=0.0625 |
| rolling_W3        | Carry-Forward    |       184 | 0.0706 | 0.0884 | 0.1816 | -0.0053 | 2024_bias=+0.0333; 2024_MAE=0.0683 |
| rolling_W3        | Ridge_fixed_a0.1 |       184 | 0.0662 | 0.0829 | 0.2821 | -0.0075 | 2024_bias=+0.0514; 2024_MAE=0.0762 |
| rolling_W3        | Ridge_tuned      |       184 | 0.0663 | 0.0828 | 0.285  | -0.0083 | 2024_bias=+0.0492; 2024_MAE=0.0749 |
| rolling_W3        | ElasticNet_fixed |       184 | 0.0663 | 0.0826 | 0.2873 | -0.0082 | 2024_bias=+0.0497; 2024_MAE=0.0749 |
| rolling_W3        | ElasticNet_tuned |       184 | 0.0675 | 0.0834 | 0.2743 | -0.0087 | 2024_bias=+0.0461; 2024_MAE=0.0722 |
| rolling_W5        | Carry-Forward    |       309 | 0.0706 | 0.0884 | 0.1816 | -0.0053 | 2024_bias=+0.0333; 2024_MAE=0.0683 |
| rolling_W5        | Ridge_fixed_a0.1 |       309 | 0.0679 | 0.0842 | 0.2615 | -0.0072 | 2024_bias=+0.0386; 2024_MAE=0.0686 |
| rolling_W5        | Ridge_tuned      |       309 | 0.0681 | 0.0843 | 0.2596 | -0.0072 | 2024_bias=+0.0366; 2024_MAE=0.0675 |
| rolling_W5        | ElasticNet_fixed |       309 | 0.068  | 0.0842 | 0.2611 | -0.0081 | 2024_bias=+0.0360; 2024_MAE=0.0671 |
| rolling_W5        | ElasticNet_tuned |       309 | 0.069  | 0.0858 | 0.2352 | -0.0093 | 2024_bias=+0.0360; 2024_MAE=0.0671 |
| rolling_W7        | Carry-Forward    |       433 | 0.0706 | 0.0884 | 0.1816 | -0.0053 | 2024_bias=+0.0333; 2024_MAE=0.0683 |
| rolling_W7        | Ridge_fixed_a0.1 |       433 | 0.0667 | 0.0828 | 0.2854 | -0.0059 | 2024_bias=+0.0234; 2024_MAE=0.0607 |
| rolling_W7        | Ridge_tuned      |       433 | 0.0667 | 0.0827 | 0.2879 | -0.0058 | 2024_bias=+0.0221; 2024_MAE=0.0601 |
| rolling_W7        | ElasticNet_fixed |       433 | 0.0668 | 0.0827 | 0.2878 | -0.0062 | 2024_bias=+0.0209; 2024_MAE=0.0596 |
| rolling_W7        | ElasticNet_tuned |       433 | 0.0672 | 0.0836 | 0.2719 | -0.0085 | 2024_bias=+0.0184; 2024_MAE=0.0589 |

### Quét `STING.significance_z` & Benchmark `query_top_down`

| significance_z   |   k |   dense_cells |   noise_ratio |   silhouette |   holdout_2024_cov |   pci_dm_kw_p |   pci_cr1_p |
|:-----------------|----:|--------------:|--------------:|-------------:|-------------------:|--------------:|------------:|
| None             |   3 |            56 |        0.1955 |       0.3611 |             0.7869 |        0.9507 |      0.6509 |
| 1.0              |   3 |            53 |        0.224  |       0.3784 |             0.7377 |        0.9448 |      0.6452 |
| 1.5              |   2 |            50 |        0.2537 |       0.4787 |             0.7213 |        0.8939 |      0.7589 |
| 2.0              |   3 |            47 |        0.3181 |       0.4085 |             0.6557 |        0.0936 |      0.8842 |
| 2.5              |   6 |            39 |        0.4035 |      -0.0701 |             0.5246 |        0.0597 |      0.71   |
| 3.0              |   4 |            32 |        0.4889 |       0.1271 |             0.4918 |        0.0252 |      0.9796 |

| section              | regime_or_box   | conf      |   count |   visited_cells |   pruning_rate |   time_td_ms |   time_rect_ms |   speedup |   exact_match |
|:---------------------|:----------------|:----------|--------:|----------------:|---------------:|-------------:|---------------:|----------:|--------------:|
| query_top_down_papi  | tight_core      | conf=0.90 |      79 |              31 |         0.7961 |       0.8536 |         1.2993 |    1.5222 |             1 |
| query_top_down_papi  | tight_core      | conf=0.95 |      79 |              31 |         0.7961 |       0.7901 |         1.2094 |    1.5306 |             1 |
| query_top_down_papi  | tight_core      | conf=0.99 |      79 |              31 |         0.7961 |       0.8978 |         1.3477 |    1.5011 |             1 |
| query_top_down_papi  | upper_quadrant  | conf=0.90 |     277 |              68 |         0.5526 |       2.7459 |         1.4847 |    0.5407 |             1 |
| query_top_down_papi  | upper_quadrant  | conf=0.95 |     277 |              68 |         0.5526 |       3.2319 |         1.7251 |    0.5338 |             1 |
| query_top_down_papi  | upper_quadrant  | conf=0.99 |     277 |              68 |         0.5526 |       2.7978 |         1.8499 |    0.6612 |             1 |
| query_top_down_papi  | half_space      | conf=0.90 |     439 |             124 |         0.1842 |       4.4879 |         1.6147 |    0.3598 |             1 |
| query_top_down_papi  | half_space      | conf=0.95 |     439 |             124 |         0.1842 |       3.9376 |         1.7976 |    0.4565 |             1 |
| query_top_down_papi  | half_space      | conf=0.99 |     439 |             124 |         0.1842 |       4.0031 |         1.8624 |    0.4652 |             1 |
| query_top_down_papi  | full_box        | conf=0.90 |     808 |             152 |         0      |       8.9473 |         3.9806 |    0.4449 |             1 |
| query_top_down_papi  | full_box        | conf=0.95 |     808 |             152 |         0      |       9.1957 |         4.5705 |    0.497  |             1 |
| query_top_down_papi  | full_box        | conf=0.99 |     808 |             152 |         0      |       9.0736 |         4.1818 |    0.4609 |             1 |
| query_top_down_64x64 | tight_core      | conf=0.90 |     647 |             273 |         0.8275 |       8.3215 |        12.5378 |    1.5067 |             1 |
| query_top_down_64x64 | tight_core      | conf=0.95 |     647 |             273 |         0.8275 |       7.727  |        14.5094 |    1.8778 |             1 |
| query_top_down_64x64 | tight_core      | conf=0.99 |     647 |             273 |         0.8275 |       7.5259 |        14.4188 |    1.9159 |             1 |
| query_top_down_64x64 | upper_quadrant  | conf=0.90 |    1095 |             504 |         0.6816 |      21.6127 |        16.0452 |    0.7424 |             1 |
| query_top_down_64x64 | upper_quadrant  | conf=0.95 |    1095 |             504 |         0.6816 |      22.4982 |        15.8344 |    0.7038 |             1 |
| query_top_down_64x64 | upper_quadrant  | conf=0.99 |    1095 |             504 |         0.6816 |      29.2068 |        18.4098 |    0.6303 |             1 |
| query_top_down_64x64 | half_space      | conf=0.90 |    2767 |             718 |         0.5464 |      26.1667 |        22.9334 |    0.8764 |             1 |
| query_top_down_64x64 | half_space      | conf=0.95 |    2767 |             718 |         0.5464 |      20.8419 |        16.9443 |    0.813  |             1 |
| query_top_down_64x64 | half_space      | conf=0.99 |    2767 |             718 |         0.5464 |      23.6292 |        17.6482 |    0.7469 |             1 |
| query_top_down_64x64 | full_box        | conf=0.90 |    5000 |            1583 |         0      |      64.6574 |        26.4627 |    0.4093 |             1 |
| query_top_down_64x64 | full_box        | conf=0.95 |    5000 |            1583 |         0      |      67.8292 |        30.2759 |    0.4464 |             1 |
| query_top_down_64x64 | full_box        | conf=0.99 |    5000 |            1583 |         0      |      64.0493 |        29.1481 |    0.4551 |             1 |
