# AI3163：FCFS 与 Round-Robin 调度实验


## 1. 从哪里开始

- 看结果和写报告：[报告证据索引](outputs/evidence_index.md)。
- 看主对比：[comparison.csv](outputs/tables/comparison.csv)、[终端文本](outputs/logs/comparison.txt)。
- 看源代码：[调度算法](scheduler/algorithms.py)、[数据加载](scheduler/loader.py)、[指标与校验](scheduler/metrics.py)。
- 准备报告：[写作提纲](report/outline.md)、[AI 使用记录](report/ai_use_log.md)。
- 保存真实运行截图：[截图步骤](report/screenshots/README.md)。
- 看详细方案：[实现计划及完成状态](IMPLEMENTATION_PLAN.md)。

最终报告 PDF 和真实截图需要本人完成。仓库中的提纲和证据用于帮助理解与核验，尚未构成可直接提交的报告。

## 2. 运行环境与命令

支持 Python 3.10+。本机已用 Python 3.13.9、Matplotlib 3.10.6 运行全部实验。可用解释器为：

```powershell
# 本机 PowerShell：显式选择解释器，避免 Windows 应用商店的 python 别名
$Python = 'D:\Program Files\Anaconda\python.exe'
& $Python main.py --input jobs.csv --algorithm fcfs
& $Python main.py --input jobs.csv --algorithm rr --quantum 10
& $Python main.py --input examples/boundary_jobs.csv --algorithm rr --quantum 2 --trace

# 正确性测试
& $Python -m unittest discover -s tests -v

# 重建实验表格、明细和日志；脚本会先运行测试
& $Python run_experiments.py --input jobs.csv --output outputs

# 从实验输出绘图，不重新执行调度
& $Python make_figures.py --input outputs --output outputs/figures
```

在其他已配置 Python 的环境中，把 `& $Python` 换成 `python`。如缺少绘图库：

```powershell
python -m pip install -r requirements.txt
```

`main.py` 支持 `--output <目录>`，保存该配置的 `jobs.csv` 和 `timeline.csv`。RR 必须提供正整数 `--quantum`；FCFS 不接受时间片参数。默认不打印长轨迹，演示小案例时再用 `--trace`。

`run_experiments.py` 默认扫描整数 q=1…500，可用 `--scan-max` 改变上限。主对比点仍为 1、2、5、10、20、50、100、200、500；固定分析配置仍为 q=10。比较不同数据或扫描范围时建议使用新的输出目录。以该目录的 `manifest.json` 所列文件为本次实验依据。

## 3. 核心结果

以下为给定 800 个任务上的结果；时间沿用数据集单位。

| 配置 | 平均等待 | 平均周转 | 平均响应 | P95 周转 |
|---|---:|---:|---:|---:|
| FCFS | 2581.30500 | 2638.88750 | 2581.30500 | 5160.90000 |
| RR q=1 | 1170.15875 | 1227.74125 | 42.52500 | 5396.25000 |
| RR q=10 | 1145.22500 | 1202.80750 | 312.06500 | 5396.30000 |
| RR q=50 | 1337.86125 | 1395.44375 | 807.43625 | 5404.80000 |
| RR q=500 | 2581.30500 | 2638.88750 | 2581.30500 | 5160.90000 |

完整整数扫描中，平均等待和平均周转时间的唯一最小点为 q=10；平均响应时间的唯一最小点为 q=1。这些结论限定于这份数据及 q=1…500 的整数候选。

报告值得重点解释的事实：

- 60% 任务运行时间不超过 10，25% 在 11–50，15% 在 101–498。
- RR q=10 的短任务平均周转约 309.792，FCFS 约 2527.435；长任务却从约 2993.392 增至 4697.233。
- RR q=10 的总体平均周转更低，P95 周转却略高；整体均值不能替代分组与尾部分析。
- 在零上下文切换成本、无 I/O 的模型中，各配置最终完成时刻相同为 47443；总忙碌时间 46066，观测窗口内空闲时间 1377。
- 最大运行时长为 498，所以 q≥498 时 RR 与 FCFS 的逐任务结果相同。

## 4. 文件职责与输出索引

```text
project/
├── Course Project.pdf                     [已有] 作业要求
├── jobs.csv                               [已有] 原始正式数据
├── IMPLEMENTATION_PLAN.md                  本计划
├── README.md                              安装、运行、复现和结果索引
├── requirements.txt                       绘图依赖及已验证版本
├── .gitignore                             缓存、虚拟环境等忽略规则
├── main.py                                单次调度与终端输出入口
├── run_experiments.py                      批量实验、指标导出与证据索引入口
├── make_figures.py                         从已导出的 CSV 生成图表
├── scheduler/
│   ├── __init__.py                         包声明
│   ├── models.py                           输入、逐任务结果和执行片段的数据结构
│   ├── loader.py                           CSV 校验、原始序号与稳定排序
│   ├── algorithms.py                       FCFS、RR 的模拟实现
│   ├── metrics.py                          指标、分组和统计汇总
│   └── export.py                           CSV、JSON、文本输出
├── tests/
│   ├── test_loader.py                      数据解析和稳定排序测试
│   ├── test_algorithms.py                  手算案例与调度边界测试
│   └── test_metrics.py                     指标公式、守恒关系与极限行为测试
├── examples/
│   ├── boundary_jobs.csv                   时间片边界到达案例
│   └── idle_jobs.csv                       CPU 空闲跳跃案例
└── outputs/                               自动生成
    ├── manifest.json                       输入哈希、参数、版本与运行信息
    ├── evidence_index.md                   报告证据索引、参数及关键数字位置
    ├── tables/
    │   ├── workload_summary.csv            数据集概况
    │   ├── comparison.csv                  FCFS 与选定 RR 时间片的总表
    │   ├── quantum_scan.csv                整数时间片 1–500 的汇总结果
    │   └── metrics_by_size.csv             按任务运行时长分组的结果
    ├── details/
    │   ├── jobs_fcfs.csv                    FCFS 逐任务结果
    │   ├── jobs_rr_q001.csv                 RR q=1 逐任务结果
    │   ├── jobs_rr_q010.csv                 RR q=10 逐任务结果
    │   ├── jobs_rr_q050.csv                 RR q=50 逐任务结果
    │   ├── jobs_rr_q500.csv                 RR q=500 逐任务结果
    │   ├── timeline_fcfs.csv                FCFS 全量执行片段，含空闲段
    │   └── timeline_rr_q010.csv             RR q=10 全量执行片段，含空闲段
    ├── demos/
    │   ├── boundary_trace.csv               边界案例的执行轨迹
    │   └── idle_trace.csv                   空闲案例的执行轨迹
    ├── figures/                            每张图同时生成 PNG 和 PDF
    │   ├── workload_distribution.{png,pdf}
    │   ├── quantum_sensitivity.{png,pdf}
    │   ├── turnaround_by_size.{png,pdf}
    │   ├── turnaround_ecdf.{png,pdf}
    │   └── boundary_gantt.{png,pdf}
    └── logs/
        ├── comparison.txt                  终端对比输出的文本副本
        └── test_results.txt                测试命令与真实执行结果

```

| 产物 | 内容 |
|---|---|
| [数据概况](outputs/tables/workload_summary.csv) | 任务数量、到达、运行时长统计及分组占比 |
| [主对比](outputs/tables/comparison.csv) | FCFS 和 9 个 RR 时间片的指标 |
| [时间片扫描](outputs/tables/quantum_scan.csv) | q=1…500 的汇总统计 |
| [分组比较](outputs/tables/metrics_by_size.csv) | FCFS 与 RR q=1/10/50/500 的短中长任务指标 |
| `outputs/details/jobs_*.csv` | 每个任务的输入、首次运行、完成、等待、周转、响应 |
| `outputs/details/timeline_*.csv` | FCFS、RR q=10 的完整执行片段与空闲段 |
| `outputs/demos/*_trace.csv` | 两个小案例的轨迹 |
| [测试日志](outputs/logs/test_results.txt) | 本次真正执行的测试命令及结果 |
| [校验结果](outputs/validation.json) | 500 个 RR 配置的检查记录和大 q 等价性 |
| [实验 manifest](outputs/manifest.json) | 输入、源码和输出哈希，参数、版本和最优候选 |
| [图表 manifest](outputs/figures/manifest.json) | 作图输入及生成图表的哈希 |

### 报告图表

| 图 | PNG 预览 | PDF 矢量版 |
|---|---|---|
| 负载分布 | [PNG](outputs/figures/workload_distribution.png) | [PDF](outputs/figures/workload_distribution.pdf) |
| 时间片敏感性 | [PNG](outputs/figures/quantum_sensitivity.png) | [PDF](outputs/figures/quantum_sensitivity.pdf) |
| 分组周转时间 | [PNG](outputs/figures/turnaround_by_size.png) | [PDF](outputs/figures/turnaround_by_size.pdf) |
| 周转时间 ECDF | [PNG](outputs/figures/turnaround_ecdf.png) | [PDF](outputs/figures/turnaround_ecdf.pdf) |
| RR 边界甘特图 | [PNG](outputs/figures/boundary_gantt.png) | [PDF](outputs/figures/boundary_gantt.pdf) |

## 5. 算法与指标约定

输入以 `(arrive_time, original_index)` 排序；`original_index` 是 CSV 中从 0 开始的数据记录序号。输入对象不可变，RR 剩余时间为每次模拟的局部状态。

FCFS 一旦运行即执行到完成。RR 用 `deque` 存放排序后的任务索引，每次执行 `min(q, remaining)`。时间片完成时，把所有 `arrive_time <= clock` 的未入队任务依次加入队尾，随后才让未完成的当前任务回队。新到达者不会越过原来已在队列中的任务。

```text
turnaround_time = completion_time - arrive_time
waiting_time    = turnaround_time - true_runtime
response_time   = first_start_time - arrive_time
```

P95：将 n 个数升序排列，以 `h=(n−1)×0.95` 为位置，在相邻两个数之间做线性插值。它可能不是一个实际观测值。ECDF 上的 P95 标记用于指示这一插值结果，并非声称该点一定是阶梯曲线的观测点。

分组固定为 short：运行时间≤10；medium：10<运行时间≤50；long：运行时间>50。空分组的统计值留空，不填成 0；只在作图时省略空组。

观测窗口从最早到达时刻开始，到最后一个任务完成时结束，不统计最早到达之前的空闲。`makespan=end_time-start_time`。

`dispatch_count` 为实际 CPU 执行片段数，`unfinished_slice_count` 为片尾仍未完成的次数；空闲段不计数。同一任务连续获得 CPU 的多个片段仍分别记录。这些次数不等于实际任务切换次数，不在本模型中产生时间成本。

CSV 使用 UTF-8，保留完整数值精度。终端表格把十进制表示按 ROUND_HALF_UP 舍入到 3 位小数；报告证据索引保留 5 位，避免终端显示的舍入影响核对。

FCFS 时间复杂度为排序 O(n log n) 加模拟 O(n)；RR 为排序 O(n log n) 加 O(n+Σceil(runtime/q))。记录轨迹时，空间随执行片段数量增长；整数扫描仅为 q=10 保存全量轨迹，其余配置只保留统计或选定逐任务明细。

## 6. 如何验证

当前测试包含 24 个测试方法，其中一个测试以固定种子生成 30 份小负载，每份比较 6 个时间片，共 180 组结果，与独立逐时钟参考实现核对。

关键手算案例：A 到达 0、运行 4；B 到达 2、运行 1；q=2。轨迹必须为 `A 0–2 → B 2–3 → A 3–5`；A 的等待为 1、响应为 0；B 的等待与响应均为 0。

每个正式配置还核对任务身份、总 CPU 需求、非负指标、忙闲守恒、调度次数、均值恒等式和分组加权均值。保存轨迹的配置逐片核对开始/结束、执行量、剩余时间和空闲合法性。q≥最大运行时间时，额外比较 RR 与 FCFS 的逐任务结果。

测试通过只能证明已覆盖的行为；报告应说明验证方法，而不是声称程序已经被形式化证明。

## 7. 截图与现场演示

直接在本机终端运行第 2 节命令即可截取真实输出。也提供一个无需新增依赖的本地查看器：

```powershell
& $Python tools/evidence_viewer.py --port 8765
```

用本机浏览器打开：

- `http://127.0.0.1:8765/?view=comparison`：实际运行 FCFS 与 RR q=10。
- `http://127.0.0.1:8765/?view=quantum`：实际运行 RR q=1 与 q=500。
- `http://127.0.0.1:8765/?view=boundary`：实际运行边界案例并显示轨迹。

每次打开页面均重新执行固定的 `main.py` 命令并展示其原始 stdout/stderr，同时把进程参数、退出码和输出写入 `outputs/logs/screenshot_*.json`。它只监听 127.0.0.1，不提供远程部署或任意命令执行。终端按 Ctrl+C 停止服务。

截图须来自实际运行界面，文件名及操作详见 [screenshots/README.md](report/screenshots/README.md)。本次自动化会话未连接可用浏览器，因此没有生成真实截图 PNG。

推荐演示顺序：FCFS 与 RR q=10 → q=1 的首次响应 → q=500 与 FCFS 等价 → 边界案例 → 分组图与 ECDF。

