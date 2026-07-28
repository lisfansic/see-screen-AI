#!/usr/bin/env bash
# see-screen-AI 一键评估脚本
#
# 用法:
#   bash eval.sh                        # 全部 Phase
#   bash eval.sh --phases accuracy      # 只跑准确率
#   bash eval.sh --phases benchmarks stress integration
#
# 先决条件: 服务已启动 (make up)
# 输出: tests/eval/reports/eval-YYYY-MM-DD.html + docs/eval-YYYY-MM-DD.html

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# ---------- 解析参数 ----------
PHASES="${PHASES:-benchmarks accuracy stress integration e2e}"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --phases) PHASES="$2"; shift 2 ;;
        *) echo "usage: bash eval.sh [--phases <names>]"; exit 2 ;;
    esac
done

# ---------- 检查 Docker ----------
docker compose ps web 2>/dev/null | grep -q Up || { echo "[eval] 请先启动服务: make up"; exit 1; }

if ! docker compose exec -T memory ls /app/tests 2>/dev/null | head -1 > /dev/null; then
    echo "[eval] 容器内缺少 /app/tests，请先启动服务: make up"
    echo "[eval]    （bind mount ./tests:/app/tests:ro 未生效）"
    exit 1
fi

# ---------- 输出目录 ----------
REPORT_DATE=$(date +%Y-%m-%d)
REPORT_DIR="tests/eval/reports"
BENCH_DIR="${REPORT_DIR}/benchmarks"
mkdir -p "$BENCH_DIR"

REPORT_TXT="${REPORT_DIR}/eval-${REPORT_DATE}.txt"
> "$REPORT_TXT"

# ---------- 安装依赖 ----------
echo "[eval] 安装评估依赖..."
for ct in capture memory web; do
    docker compose exec -T "$ct" pip install pytest-benchmark PyYAML Pillow \
        -i https://mirrors.aliyun.com/pypi/simple/ -q 2>/dev/null || true
done

docker compose exec -T memory bash scripts/download_models.sh 2>/dev/null || true

# ---------- 运行辅助函数 ----------
run() {
    local container="$1" label="$2" bench_name="$3"
    shift 3
    echo "--- $label ($container) ---" | tee -a "$REPORT_TXT"
    local extra=""
    if [ -n "$bench_name" ]; then
        local tmp_json="/tmp/bench-${bench_name}.json"
        extra="--benchmark-json=${tmp_json}"
    fi
    if docker compose exec -T "$container" python -m pytest "$@" $extra \
        -q --tb=short -p no:cacheprovider 2>&1 | tee -a "$REPORT_TXT"; then
        echo "  ✅ PASS" >> "$REPORT_TXT"
    else
        echo "  ❌ FAIL" >> "$REPORT_TXT"
    fi
    # Copy benchmark JSON out of container if generated
    if [ -n "$bench_name" ]; then
        local tmp_json="/tmp/bench-${bench_name}.json"
        docker compose cp "${container}:${tmp_json}" "${BENCH_DIR}/${bench_name}.json" 2>/dev/null || true
    fi
}

run_timeout() {
    local timeout_s="$1" container="$2" label="$3"
    shift 3
    echo "--- $label ($container, timeout ${timeout_s}s) ---" | tee -a "$REPORT_TXT"
    if timeout "$timeout_s" docker compose exec -T "$container" python -m pytest "$@" \
        -q --tb=short -p no:cacheprovider 2>&1 | tee -a "$REPORT_TXT"; then
        echo "  ✅ PASS" >> "$REPORT_TXT"
    else
        echo "  ❌ FAIL" >> "$REPORT_TXT"
    fi
}

# ---------- Phase 1: Benchmarks ----------
#   test_dedup.py          → capture (code at /app/src/)
#   test_embedding.py      → memory  (BGE/ONNX)
#   test_semantic_search.py → memory (faiss)
if echo " $PHASES " | grep -q " benchmarks "; then
    run capture "Phase 1 — Dedup" "dedup" \
        tests/eval/benchmarks/test_dedup.py
    run memory  "Phase 1 — BGE Embedding" "bge" \
        tests/eval/benchmarks/test_embedding.py
    run memory  "Phase 1 — Faiss Search" "faiss" \
        tests/eval/benchmarks/test_semantic_search.py
fi

# ---------- Phase 2: Stress ----------
if echo " $PHASES " | grep -q " stress "; then
    run memory "Phase 2 — Stress" "" tests/eval/stress/
fi

# ---------- Phase 3: Integration ----------
if echo " $PHASES " | grep -q " integration "; then
    run memory "Phase 3 — Integration" "" tests/eval/integration/
fi

# ---------- Phase 4: Accuracy (slowest — last) ----------
#   test_intent_classify.py → web  (shared.memory.manager imports web.src.chat_memory)
#   test_semantic_search.py → memory (shared.memory.retrieval, vector index)
#   test_summary_quality.py → web  (harness + judge.py, 2 LLM calls)
if echo " $PHASES " | grep -q " accuracy "; then
    echo "--- Phase 4 — Intent Classification (web, timeout 600s) ---" | tee -a "$REPORT_TXT"
    if timeout 600 docker compose exec -T web python -m pytest \
        tests/eval/accuracy/test_intent_classify.py \
        -s -q --tb=short -p no:cacheprovider 2>&1 | tee -a "$REPORT_TXT"; then
        echo "  ✅ PASS" >> "$REPORT_TXT"
    else
        echo "  ❌ FAIL" >> "$REPORT_TXT"
    fi

    run web "Phase 4 — Semantic Search" "" \
        tests/eval/accuracy/test_semantic_search.py

    echo "--- Phase 4 — Summary Quality (web, timeout 120s) ---" | tee -a "$REPORT_TXT"
    if timeout 120 docker compose exec -T web python -m pytest \
        tests/eval/accuracy/test_summary_quality.py \
        -s -q --tb=short -p no:cacheprovider 2>&1 | tee -a "$REPORT_TXT"; then
        echo "  ✅ PASS" >> "$REPORT_TXT"
    else
        echo "  ❌ FAIL" >> "$REPORT_TXT"
    fi
fi

# ---------- Phase 5: End-to-End Pipeline (全链路) ----------
#   test_e2e_pipeline.py → web (PIL, DB 写入, API 调用)
if echo " $PHASES " | grep -q " e2e "; then
    echo "--- Phase 5 — End-to-End Pipeline (web, timeout 360s) ---" | tee -a "$REPORT_TXT"
    if timeout 360 docker compose exec -T web python -m pytest \
        tests/eval/e2e/test_e2e_pipeline.py \
        -s -q --tb=short -p no:cacheprovider 2>&1 | tee -a "$REPORT_TXT"; then
        echo "  ✅ PASS" >> "$REPORT_TXT"
    else
        echo "  ❌ FAIL" >> "$REPORT_TXT"
    fi
fi

# ---------- 统计 ----------
PASS=$(grep -c "✅ PASS" "$REPORT_TXT" || true)
FAIL=$(grep -c "❌ FAIL" "$REPORT_TXT" || true)
TOTAL=$((PASS + FAIL))

# ---------- 合并 Benchmark JSON ----------
BENCH_MERGED="${REPORT_DIR}/benchmark-${REPORT_DATE}.json"
python3 -c "
import json, glob
combined = {'benchmarks': []}
for f in sorted(glob.glob('${BENCH_DIR}/*.json')):
    try:
        data = json.load(open(f))
        combined['benchmarks'].extend(data.get('benchmarks', []))
    except Exception:
        pass
if combined['benchmarks']:
    json.dump(combined, open('${BENCH_MERGED}', 'w'), ensure_ascii=False, indent=2)
" 2>/dev/null || true

# ---------- 提取准确率数据 ----------
ACCURACY_LINES=$(grep "\[accuracy\]" "$REPORT_TXT" || true)

# ---------- 生成 HTML 报告 ----------
REPORT_HTML="${REPORT_DIR}/eval-${REPORT_DATE}.html"
echo "[eval] 生成报告: ${REPORT_HTML}"

BENCH_ROWS=$(python3 -c "
import json, sys
try:
    data = json.load(open('${BENCH_MERGED}'))
except Exception:
    sys.exit(0)
rows = ''
for b in sorted(data.get('benchmarks', []), key=lambda x: x['name']):
    n = b['name']
    s = b['stats']
    mean = s.get('mean', 0)
    median = s.get('median', 0)
    stddev = s.get('stddev', 0)
    ops = s.get('ops', 0)
    rnd = s.get('rounds', 0)
    rows += '<tr><td class=\"font-mono text-xs\">' + n + '</td>'
    rows += '<td class=\"text-right\">{:,.1f}</td>'.format(mean)
    rows += '<td class=\"text-right\">{:,.1f}</td>'.format(median)
    rows += '<td class=\"text-right\">{:,.1f}</td>'.format(stddev)
    rows += '<td class=\"text-right\">{:,.0f}</td>'.format(ops)
    rows += '<td class=\"text-right\">{}</td></tr>'.format(rnd)
print(rows)
" 2>/dev/null || true)

ACC_HTML=""
while IFS= read -r line; do
    [ -z "$line" ] && continue
    cls="text-slate-700"
    if echo "$line" | grep -qE 'overall_accuracy|recall@3' ; then
        val=$(echo "$line" | grep -oE '=[0-9]+\.[0-9]+' | tr -d '=')
        if [ -n "$val" ]; then
            if awk "BEGIN {exit !($val >= 0.85)}" 2>/dev/null; then
                cls="text-emerald-600"
            elif awk "BEGIN {exit !($val >= 0.5)}" 2>/dev/null; then
                cls="text-amber-600"
            else
                cls="text-red-600"
            fi
        fi
    fi
    escaped=$(echo "$line" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g')
    ACC_HTML="${ACC_HTML}<li class=\"${cls} font-mono text-xs\">${escaped}</li>"
done <<< "$ACCURACY_LINES"

# Unused — kept for reference


cat > "$REPORT_HTML" << HTML
<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"/>
<title>see-screen-AI Eval — ${REPORT_DATE}</title>
<script src="https://cdn.tailwindcss.com"></script>
<style>
body{max-width:1024px;margin:0 auto;padding:24px;font-family:system-ui,sans-serif;background:#f8fafc}
table{width:100%;border-collapse:collapse;font-size:.8rem}
th,td{padding:4px 8px;border:1px solid #e2e8f0;text-align:left}
th{background:#f1f5f9;font-weight:600;position:sticky;top:0}
tr:hover td{background:#f8fafc}
pre{background:#1e293b;color:#e2e8f0;padding:16px;border-radius:8px;font-size:.75rem;overflow-x:auto}
.summary{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:16px 0}
.card{text-align:center;padding:16px;border:1px solid #e2e8f0;border-radius:8px;background:#fff}
.card .num{font-size:1.8rem;font-weight:700}
.section{margin:20px 0;padding:20px;border:1px solid #e2e8f0;border-radius:12px;background:#fff}
h2{margin-top:0}
</style>
</head><body>
<h1 class="text-2xl font-bold text-slate-900">see-screen-AI 评估报告</h1>
<p class="text-slate-500 text-sm">${REPORT_DATE} &middot; bash eval.sh</p>

<div class="summary">
<div class="card"><div class="num text-blue-600">${TOTAL}</div><div class="text-xs text-slate-500">测试模块</div></div>
<div class="card"><div class="num text-emerald-600">${PASS}</div><div class="text-xs text-slate-500">通过</div></div>
<div class="card"><div class="num text-red-600">${FAIL}</div><div class="text-xs text-slate-500">失败</div></div>
<div class="card"><div class="num text-slate-600">$(ls ${BENCH_DIR}/*.json 2>/dev/null | wc -l)</div><div class="text-xs text-slate-500">基准文件</div></div>
</div>

<div class="section">
<h2 class="font-bold text-lg mb-3">Phase 1 — 函数级基准 (μs)</h2>
<table><thead><tr>
<th>测试</th><th class="text-right">Mean</th><th class="text-right">Median</th><th class="text-right">StdDev</th><th class="text-right">OPS</th><th class="text-right">Rounds</th>
</tr></thead><tbody>
${BENCH_ROWS:-"<tr><td colspan=6 class='text-slate-400 text-center'>未运行 benchmarks 或无数据</td></tr>"}
</tbody></table>
</div>

<div class="section">
<h2 class="font-bold text-lg mb-3">Phase 2 — 压力测试</h2>
<pre class="bg-slate-900 text-green-300 text-xs p-3 rounded-lg overflow-x-auto">$(grep -A 20 "Phase 2 — Stress" "$REPORT_TXT" 2>/dev/null | head -30)</pre>
</div>

<div class="section">
<h2 class="font-bold text-lg mb-3">Phase 3 — 集成测试</h2>
<pre class="bg-slate-900 text-green-300 text-xs p-3 rounded-lg overflow-x-auto">$(grep -A 20 "Phase 3 — Integration" "$REPORT_TXT" 2>/dev/null | head -30)</pre>
</div>

<div class="section">
<h2 class="font-bold text-lg mb-3">Phase 4 — 准确率</h2>
<ul class="space-y-1">
${ACC_HTML:-"<li class='text-slate-400'>未运行 accuracy</li>"}
</ul>
</div>

<div class="section">
<h2 class="font-bold text-lg mb-3">Phase 5 — 全链路端到端</h2>
<pre class="bg-slate-900 text-green-300 text-xs p-3 rounded-lg overflow-x-auto">$(grep -A 30 "Phase 5" "$REPORT_TXT" 2>/dev/null | head -40)</pre>
</div>

<div class="section">
<h2 class="font-bold text-lg mb-3">完整日志</h2>
<pre>$(cat "$REPORT_TXT")</pre>
</div>

<p class="text-xs text-slate-400 mt-4">${REPORT_HTML}</p>
</body></html>
HTML

mkdir -p docs
cp "$REPORT_HTML" "docs/eval-${REPORT_DATE}.html"

echo "[eval] ✅ 完成 | 报告: ${PWD}/${REPORT_HTML}"
echo "[eval]    ${TOTAL} 个模块, ${PASS} 通过, ${FAIL} 失败"
echo "[eval]    副本: ${PWD}/docs/eval-${REPORT_DATE}.html"
