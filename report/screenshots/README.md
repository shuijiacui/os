# 真实程序输出截图

当前目录尚未包含截图 PNG：本次自动化会话没有连接可用浏览器。以下两种方式均显示实际 Python 程序输出，供本人在本机保存截图。

## 方式一：直接运行终端

在项目目录打开 PowerShell：

```powershell
$Python = 'D:\Program Files\Anaconda\python.exe'
& $Python main.py --input jobs.csv --algorithm fcfs
& $Python main.py --input jobs.csv --algorithm rr --quantum 10
```

将两个结果同时显示在窗口内，调整窗口宽度使表格不换行，再保存为 `01_comparison.png`。请保留命令、算法、Quantum、Avg waiting、Avg turnaround 和检查结果。

继续运行：

```powershell
& $Python main.py --input jobs.csv --algorithm rr --quantum 1
& $Python main.py --input jobs.csv --algorithm rr --quantum 500
```

保存为 `02_quantum_change.png`。需要时再用 `--input examples/boundary_jobs.csv --algorithm rr --quantum 2 --trace` 截取边界案例。

## 方式二：本地程序输出查看器

```powershell
& $Python tools/evidence_viewer.py --port 8765
```

浏览器打开 `http://127.0.0.1:8765/?view=comparison`，保存截图为 `01_comparison.png`；打开 `http://127.0.0.1:8765/?view=quantum`，保存为 `02_quantum_change.png`。

页面每次加载都会实际执行固定的 `main.py` 命令；展示原始 stdout/stderr，保存真实退出码及进程输出到 `outputs/logs/screenshot_*.json`。这是本地浏览器中的程序输出视图，图注应如实写明展示方式。

建议窗口宽度至少 1280 像素，检查横向滚动区域没有隐藏表格右侧。完成后在运行服务的终端按 Ctrl+C 停止。

## 截图与报告核对

- 截图来自本次最终版本程序的实际运行。
- q=10 对应平均等待 1145.225、平均周转 1202.808；FCFS 对应 2581.305、2638.888（终端保留三位小数）。
- q=1 的平均响应为 42.525，q=500 的指标与 FCFS 相同。
- 必做截图能清楚辨认算法、时间片及两个平均指标。
- 文字日志、实验表格和 Matplotlib 图不替代真实程序运行截图。
