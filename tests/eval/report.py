"""HTML 报告生成器 — 解析各 Phase 测试结果并渲染可视化报告。"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path


def _ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _parse_pytest_benchmark_json(path: Path) -> dict:
    """解析 pytest-benchmark JSON 输出为 {test_name: {p95, mean, ...}}"""
    if not path.exists() or path.stat().st_size == 0:
        return {}
    data = json.loads(path.read_text())
    result = {}
    for bench in data.get("benchmarks", []):
        name = bench["name"]
        stats = bench["stats"]
        dur_us = bench.get("run_duration_us", 0)
        result[name] = {
            "p95_us": round(stats["max"], 1) if "max" in stats else 0,
            "mean_us": round(stats["mean"], 1),
            "median_us": round(stats["median"], 1),
            "stddev_us": round(stats["stddev"], 2),
            "ops": round(stats.get("ops", 0), 1),
            "rounds": stats.get("rounds", 0),
            "iterations": stats.get("iterations", 0),
        }
    return result


def _color(val: float, good: float, warn: float) -> str:
    if val <= good:
        return "text-emerald-600"
    if val <= warn:
        return "text-amber-600"
    return "text-red-600"


def _delta_bar(current: float, baseline: float | None) -> str:
    if baseline is None:
        return ""
    diff = ((current - baseline) / baseline) * 100
    cls = "text-emerald-600" if diff <= 5 else "text-amber-600" if diff <= 20 else "text-red-600"
    arrow = "▲" if diff > 0 else "▼"
    return f'<span class="{cls}">{arrow}{abs(diff):.0f}%</span>'


def generate_report(bench_json_path: Path, accuracy_results: dict, stress_results: dict,
                    integration_results: dict, baseline: dict | None, output_path: Path):
    now = _ts()
    bench = _parse_pytest_benchmark_json(bench_json_path)

    # Benchmark table rows
    bench_rows = ""
    for name, s in sorted(bench.items()):
        prev = (baseline or {}).get(name, {}) if baseline else {}
        prev_mean = prev.get("mean_us") if prev else None
        delta = _delta_bar(s["mean_us"], prev_mean)
        bench_rows += f"""<tr>
            <td class="font-mono text-xs">{name}</td>
            <td class="text-right">{s["mean_us"]:,.1f}</td>
            <td class="text-right">{s["median_us"]:,.1f}</td>
            <td class="text-right">{s["stddev_us"]:,.1f}</td>
            <td class="text-right">{s["ops"]:,.0f}</td>
            <td class="text-right">{delta}</td>
        </tr>"""

    # Accuracy summary
    acc_items = accuracy_results.get("items", {})
    acc_html = ""
    for k, v in acc_items.items():
        cls = "text-emerald-600" if v >= 0.8 else "text-amber-600" if v >= 0.5 else "text-red-600"
        acc_html += f'<li>{k}: <span class="{cls}">{v:.3f}</span></li>'

    # Integration results
    integ_items = integration_results.get("items", {})
    integ_total = integ_items.get("total", 0)
    integ_pass = integ_items.get("passed", 0)

    html = f"""<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8"/>
<title>see-screen-AI Eval Report</title>
<script src="https://cdn.tailwindcss.com"></script>
<style>
body{{font-family:sans-serif;background:#f8fafc;max-width:1100px;margin:0 auto;padding:24px}}
table{{width:100%;border-collapse:collapse;font-size:.8rem}}
th,td{{padding:5px 10px;border:1px solid #e2e8f0;text-align:left}}
th{{background:#f1f5f9;font-weight:600;position:sticky;top:0}}
tr:hover td{{background:#f8fafc}}
.card{{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:20px;margin:20px 0}}
.summary-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}}
.summary-card{{background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:16px;text-align:center}}
.summary-card .val{{font-size:1.8rem;font-weight:700}}
</style>
</head><body>
<h1 class="text-2xl font-bold text-slate-900">see-screen-AI 性能评估报告</h1>
<p class="text-slate-500 text-sm">{now}</p>

<!-- Summary -->
<div class="card">
<h2 class="font-bold text-lg mb-3">概览</h2>
<div class="summary-grid">
<div class="summary-card"><div class="val text-blue-600">{len(bench)}</div><div class="text-xs text-slate-500">Benchmark 测试</div></div>
<div class="summary-card"><div class="val text-emerald-600">{len(acc_items)}</div><div class="text-xs text-slate-500">准确率测试</div></div>
<div class="summary-card"><div class="val text-amber-600">{integ_total}</div><div class="text-xs text-slate-500">集成测试</div></div>
</div>
</div>

<!-- Phase 1: Benchmarks -->
<div class="card">
<h2 class="font-bold text-lg mb-3">Phase 1: 函数级基准 (μs)</h2>
<table><thead><tr>
<th>测试</th><th class="text-right">Mean</th><th class="text-right">Median</th><th class="text-right">StdDev</th><th class="text-right">OPS</th><th class="text-right">Δ基线</th>
</tr></thead><tbody>
{bench_rows or "<tr><td colspan=6 class='text-slate-400 text-center'>无数据</td></tr>"}
</tbody></table>
</div>

<!-- Phase 2: Accuracy -->
<div class="card">
<h2 class="font-bold text-lg mb-3">Phase 2: 准确率</h2>
<ul class="space-y-1 text-sm">
{acc_html or "<li class='text-slate-400'>暂无数据</li>"}
</ul>
</div>

<!-- Phase 3: Stress -->
<div class="card">
<h2 class="font-bold text-lg mb-3">Phase 3: 压力测试</h2>
<pre class="bg-slate-900 text-green-300 text-xs p-4 rounded-lg overflow-x-auto">{
stress_results.get("log", "无数据")}</pre>
</div>

<!-- Phase 4: Integration -->
<div class="card">
<h2 class="font-bold text-lg mb-3">Phase 4: 集成测试</h2>
<p>通过 <span class="font-bold text-emerald-600">{integ_pass}/{integ_total}</span></p>
</div>

<!-- Baseline info -->
<p class="text-xs text-slate-400 mt-6">
基线对比: {"有 ✅" if baseline else "无（首次运行）"} &middot;
更多详情: docker compose exec memory python -m tests.eval.run_all
</p>
</body></html>"""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html)
    print(f"[report] written: {output_path}")
