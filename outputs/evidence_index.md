# 报告证据索引

此文件由实际实验结果生成，提供数字与文件位置，供本人写报告时核对。

- 输入 SHA-256：`bc567f35110285fdf332d9de2d6fddf33876afef6d7829142ce27c1498f68b4f`。
- 样本数：800；所有时间均为数据集时间单位。
- 指标：周转 = 完成 − 到达；等待 = 周转 − 运行；响应 = 首次开始 − 到达。
- P95 使用 `(n−1)×0.95` 位置的线性插值；空分组的指标留空。
- 验证：[测试日志](logs/test_results.txt)、[完整性检查](validation.json)。

## 主结果及原始行位置

| 配置 | 平均等待 | 平均周转 | 平均响应 | P95 周转 | comparison.csv 行 |
|---|---:|---:|---:|---:|---:|
| FCFS | 2581.30500 | 2638.88750 | 2581.30500 | 5160.90000 | 2 |
| RR q=1 | 1170.15875 | 1227.74125 | 42.52500 | 5396.25000 | 3 |
| RR q=2 | 1169.22000 | 1226.80250 | 82.38250 | 5396.55000 | 4 |
| RR q=5 | 1161.39000 | 1218.97250 | 184.86625 | 5396.15000 | 5 |
| RR q=10 | 1145.22500 | 1202.80750 | 312.06500 | 5396.30000 | 6 |
| RR q=20 | 1227.50625 | 1285.08875 | 483.30625 | 5388.15000 | 7 |
| RR q=50 | 1337.86125 | 1395.44375 | 807.43625 | 5404.80000 | 8 |
| RR q=100 | 1619.38625 | 1676.96875 | 1142.49875 | 5353.20000 | 9 |
| RR q=200 | 2084.77750 | 2142.36000 | 1742.86500 | 5193.70000 | 10 |
| RR q=500 | 2581.30500 | 2638.88750 | 2581.30500 | 5160.90000 | 11 |

来源：[comparison.csv](tables/comparison.csv)。终端文本：[comparison.txt](logs/comparison.txt)。

RR q=10 相对 FCFS 的平均等待时间降低 55.634%。
此百分比仅用于本数据上的整体比较。

## 扫描最优候选

扫描范围：整数 q=1…500。主分析 q=10 预先固定，扫描最优另行标注。

- `avg_waiting_time`：1145.22500；q=[10]；在 quantum_scan.csv 中，q 的数据位于第 q+1 行。
- `avg_turnaround_time`：1202.80750；q=[10]；在 quantum_scan.csv 中，q 的数据位于第 q+1 行。
- `avg_response_time`：42.52500；q=[1]；在 quantum_scan.csv 中，q 的数据位于第 q+1 行。

来源：[quantum_scan.csv](tables/quantum_scan.csv)。并列候选按绝对误差 1e-9 判断。
这些候选只适用于本数据和已扫描的整数范围。

## 按运行时长分组

分组：short ≤10；medium 10<运行时间≤50；long >50。分组在所有配置中一致。

| 配置 | 分组 | 数量 | 平均周转 | 平均响应 | metrics_by_size.csv 行 |
|---|---|---:|---:|---:|---:|
| FCFS | short | 480 | 2527.43542 | 2521.70625 | 2 |
| FCFS | medium | 200 | 2693.67000 | 2663.23000 | 3 |
| FCFS | long | 120 | 2993.39167 | 2683.15833 | 4 |
| RR q=10 | short | 480 | 309.79167 | 304.06250 | 8 |
| RR q=10 | medium | 200 | 1249.39000 | 316.22500 | 9 |
| RR q=10 | long | 120 | 4697.23333 | 337.14167 | 10 |

来源：[metrics_by_size.csv](tables/metrics_by_size.csv)。

## 图表与原始证据

运行 `python make_figures.py --input outputs --output outputs/figures` 生成以下图表；有图不代表已取得真实程序运行截图。

| 图表 | 数据来源 | 用途 |
|---|---|---|
| [负载分布](figures/workload_distribution.png) | details/jobs_fcfs.csv | 描述任务时长与分组占比 |
| [时间片敏感性](figures/quantum_sensitivity.png) | tables/quantum_scan.csv、comparison.csv | 分析等待与响应对 q 的变化 |
| [分组周转](figures/turnaround_by_size.png) | tables/metrics_by_size.csv | 比较不同长度任务的得失 |
| [周转 ECDF](figures/turnaround_ecdf.png) | details/jobs_fcfs.csv、jobs_rr_q010.csv | 观察分布与尾部 |
| [边界甘特图](figures/boundary_gantt.png) | demos/boundary_trace.csv | 解释恰好在片尾到达者先于当前任务回队 |

- 逐任务明细：[FCFS](details/jobs_fcfs.csv)、[RR q=1](details/jobs_rr_q001.csv)、[RR q=10](details/jobs_rr_q010.csv)、[RR q=50](details/jobs_rr_q050.csv)、[RR q=500](details/jobs_rr_q500.csv)。
- 全量轨迹：[FCFS](details/timeline_fcfs.csv)、[RR q=10](details/timeline_rr_q010.csv)。
- 数据概况：[workload_summary.csv](tables/workload_summary.csv)。
- 复现参数与本次文件哈希：[manifest.json](manifest.json)。

写作时需要本人解释：总体改善是否掩盖长任务变慢、不同指标是否偏好同一个时间片，以及零切换成本假设如何限制结论。
