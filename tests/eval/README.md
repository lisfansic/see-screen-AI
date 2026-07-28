# see-screen-AI 性能评估框架

## 概述

`tests/eval/` 是一个四层性能评估框架，用于全面评价 see-screen-AI 各个关键模块的延迟、准确率、并发能力和集成正确性。

**入口**: `bash eval.sh`（项目根目录）。自动在三个 Docker 容器中分发测试、生成 HTML 报告。

### 评估层级

```
Phase 1: Benchmarks  ─ 函数级延迟基准确认（pytest-benchmark）
Phase 2: Accuracy   ─ 准确率/召回率/分类F1 + LLM-as-Judge 质量评分
Phase 3: Stress     ─ SQLite 并发读写压力测试
Phase 4: Integration ─ 端到端数据流正确性（事件→活动→状态机）
```

每轮评估自动生成一份 HTML 报告（带基线对比），写入 `tests/eval/reports/` 和 `docs/`。

---

## 快速开始

```bash
# 先启动服务
make up

# 一键评估（全部 Phase）
bash eval.sh

# 指定 Phase
bash eval.sh --phases benchmarks accuracy
bash eval.sh --phases stress integration
```

---

## 目录结构

```
tests/eval/
├── report.py               # HTML 报告生成器（被 eval.sh 调用生成简易报告）
├── judge.py                # LLM-as-Judge 客户端（Pydantic 评分 Schema + Judge 类）
│
├── data/                   # 自动生成的标注数据集
│   ├── classify_queries.json   # 100 条中文查询 + 5 类意图标签
│   └── search_cases.json       # 30 条查询→期望活动类型对
│
├── benchmarks/             # Phase 1: 基准测试（pytest-benchmark）
│   ├── test_dedup.py          # 三级去重各阶段延迟
│   ├── test_embedding.py      # BGE 编码/批量/序列化
│   └── test_semantic_search.py# Faiss 搜索 1k/10k + 添加
│
├── accuracy/               # Phase 2: 准确率测试
│   ├── test_intent_classify.py   # 5 类意图精确率/召回率/F1（需要 LLM API）
│   └── test_semantic_search.py   # Recall@K 语义搜索质量
│
├── stress/                 # Phase 3: 压力测试
│   └── test_db_concurrency.py    # SQLite WAL 多连接并发
│
├── integration/            # Phase 4: 集成测试
│   └── test_e2e_pipeline.py     # 事件→活动→状态机端到端
│
├── judge.py                # LLM-as-Judge 客户端（Pydantic 评分 Schema + Judge 类）
│
└── reports/                # 输出目录
    ├── baseline.json           # 最新基线（供下轮对比）
    ├── benchmark-*.json        # pytest-benchmark 原始输出
    └── eval-YYYY-MM-DD.html   # 每轮评估报告
```

---

## 各阶段详解

### Phase 1 — Benchmarks

使用 pytest-benchmark 收集每个关键函数的延迟统计（Mean/Median/P95/StdDev/OPS）。

| 测试组 | 测试数 | 覆盖范围 |
|---|---|---|
| `test_dedup.py` | 5 | pHash、汉明距离、直方图、余弦相似度、三级级联去重 |
| `test_embedding.py` | 5 | BGE 模型加载、短文本编码、中等文本编码、批量 10 条编码、序列化往返 |
| `test_semantic_search.py` | 4 | Faiss IndexFlatIP 搜索 1k、搜索 10k、单条添加、批量添加 100 条 |

**注意**：BGE 测试需要 ONNX 模型文件（约 46MB）。本地运行请设置 `BGE_MODEL_DIR=data/models/bge-small-zh-v1.5`。Docker 内运行时确保卷已挂载。

### Phase 2 — Accuracy

使用标注数据集评估模型输出质量。

| 测试 | 数据量 | 指标 |
|---|---|---|
| `test_intent_classify.py` | 100 条 | 每个意图的 Precision/Recall/F1 + Overall Accuracy |
| `test_semantic_search.py` | 30 对 | Recall@3 |
| `test_summary_quality.py` | 2 份模拟总结 | LLM-as-Judge：忠实度/相关性/深度（1-5 分制） |

**注意**：意图分类测试会调用实际的 LLM 分类器（`shared/memory/manager.py:_classify`），需要 API 访问和有效的 `CLASSIFY_MODEL` 配置。Judge 测试需要配置 `OPENAI_API_KEY`（默认用 `gpt-4o` 评估）。无网络时自动跳过。

### Phase 3 — Stress

| 测试 | 场景 | 期望值 |
|---|---|---|
| `test_writer_1000_rows` | 单线程批量写入 1000 条事件 | < 2s |
| `test_concurrent_3_readers` | 3 线程并发 COUNT 查询 | < 3s |
| `test_concurrent_1w1r` | 1 写 1 读同时执行 | < 5s |

### Phase 4 — Integration

| 测试 | 验证点 |
|---|---|
| `test_full_flow_3_events_one_activity` | 3 个 5 分钟内同类事件 → 1 条活动活动 |
| `test_activity_boundary_5min` | 超过 300s 不合并 |
| `test_activity_different_types` | 不同类型不合并 |
| `test_event_status_transitions` | pending→processing→analyzed→done 合法转换 |
| `test_event_status_illegal` | 非法转换抛出 IllegalTransitionError |

---

## LLM-as-Judge

使用强模型（默认 `gpt-4o`，可通过 `EVAL_JUDGE_MODEL` 环境变量覆盖）对系统输出做结构化评分。评分通过 Pydantic Schema 约束，保证输出格式一致性。

### 支持的评分

| 方法 | Schema | 维度 (1-5) | 场景 |
|---|---|---|---|
| `score_summary()` | SummaryScore | faithfulness / relevance / insight_depth | 每日/周总结质量 |
| `score_chat()` | ChatScore | relevance / accuracy / helpfulness | 对话回复质量 |
| `compare_summaries()` | 自由文本 | A/B 比较 + 文字说明 | 模型/版本对比 |

### 示例

```python
from tests.eval.judge import Judge

judge = Judge(model="gpt-4o")
scores = judge.score_summary(
    summary="今天编写了5小时代码...",
    date_str="2026-07-16",
    events_count=18,
    activities_text="coding: 5h30m ...",
)
print(scores.overall_faithfulness)  # 4 (1-5)
print(scores.reasoning)            # "总结准确覆盖了主要活动..."
```

### 评估测试

`tests/eval/accuracy/test_summary_quality.py` 包含两份模拟总结评估：
- **好总结**：内容丰富，期望 faithfulness ≥ 2、relevance ≥ 2
- **差总结**：仅"今天写了一些代码"，Judge 应给低分

无 API key 时自动跳过（检测 `OPENAI_API_KEY` 是否配置）。

---

## 报告与基线

每轮运行生成一份报告，同时保留基线用于对比：

```
reports/eval-2026-07-16.html        # 本轮回合
reports/baseline.json               # 基线（覆盖）
```

报告内容：
- Benchmark 延迟表格（Mean/Median/StdDev/OPS）及 Δ 基线变化
- 准确率汇总（各类别 F1 + 整体 Accuracy）
- 压力测试日志
- 集成测试通过数

---

## 扩展指南

### 添加新的 Benchmark 测试

```python
# tests/eval/benchmarks/test_my_module.py
class TestMyModule:
    def test_something(self, benchmark):
        result = benchmark(my_function, arg)
        assert result is not None
```

### 添加新的准确率测试

```python
# tests/eval/accuracy/test_my_accuracy.py
class TestMyAccuracy:
    def test_accuracy(self):
        from shared.my_module import predict
        accuracy = predict(my_data)
        print(f"[accuracy] my_accuracy={accuracy:.3f}")
        assert accuracy > 0.8
```

输出行包含 `[accuracy]` 标签会被 `run_all.py` 自动捕获并显示在报告中。

### 添加数据集

标注数据放在 `data/` 目录，使用 JSON 格式。

---

## 依赖

| 包 | 用途 | 安装 |
|---|---|---|
| pytest-benchmark | 性能基准 | `pip install pytest-benchmark` |
| PyYAML | 配置解析 | `pip install PyYAML` |
| faiss-cpu | Faiss 搜索基准 | （已在 memory/requirements.txt） |
| onnxruntime | BGE 模型 | （已在 memory/requirements.txt） |
| tokenizers | BGE 分词 | （已在 memory/requirements.txt） |
| _（Harness）_ | Judge LLM 调用 | （已在 web/requirements.txt） |

**Judge 额外环境变量**：

| 变量 | 默认值 | 说明 |
|---|---|---|
| `EVAL_JUDGE_MODEL` | `gpt-4o` | Judge 使用的评估模型 |
| `OPENAI_API_KEY` | — | Judge 需要 API key |
