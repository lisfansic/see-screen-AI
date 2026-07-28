# see-screen-AI 性能评估方案

## 设计原则

- **容器感知**：评估脚本可运行在 Docker 内部（直接 import 模块）和外部（通过 API 调用）
- **分层评估**：从单模块基准 → 集成性能 → 准确率 → 压力测试 → LLM 评分，逐层递进
- **可复现**：固定随机种子、预定义的标注数据集、每次生成一份 HTML 报告
- **回归检测**：报告自动对比上一轮基线，标注退化

## 评估架构

```
tests/eval/
├── __init__.py              # 包标记
├── config.yaml              # 评估配置（阈值、数据集路径、模型）
├── run_all.py               # 执行器——顺序运行所有评估，生成报告
├── report.py                # HTML 报告生成器（带基线对比）
├── judge.py                 # LLM-as-Judge 客户端
│
├── data/                    # 标注数据集（git 管理，只存小文件）
│   ├── classify_queries.json
│   ├── vlm_samples.txt
│   └── search_cases.json
│
├── benchmarks/              # Phase 1：函数级基准（pytest-benchmark）
│   ├── test_dedup.py
│   ├── test_embedding.py
│   ├── test_semantic_search.py
│   └── test_harness.py
│
├── accuracy/                # Phase 2：准确率评估（精确率/召回率/F1）
│   ├── test_intent_classify.py
│   ├── test_semantic_search.py
│   ├── test_vlm.py
│   └── test_summary.py
│
├── stress/                  # Phase 3：压力/并发测试
│   ├── test_db_concurrency.py
│   └── test_worker_pool.py
│
└── integration/             # Phase 4：端到端集成
    └── test_e2e_pipeline.py
```

## 模块级指标

### Benchmark（延迟）

| 模块 | 指标 | 期望值 | 方法 |
|---|---|---|---|
| 三级去重 | pHash → hist → embed 各阶段延迟 | < 50ms total | pytest-benchmark, 1000 次 |
| BGE encode | text → 512-dim | < 50ms | 单次推断计时 |
| Faiss search | IndexFlatIP, N=10k, K=5 | < 5ms | 索引预填充后随机搜索 |
| MobileCLIP | image → 256-dim | < 30ms | ONNX session 计时 |
| VLM analyze | screenshot → activity + desc | 根据模型 | harness 调用计时 |

### 准确率

| 模块 | 指标 | 期望值 | 方法 |
|---|---|---|---|
| 意图分类 | 5-class accuracy | > 90% | 标注 100 条中文查询 |
| 语义搜索 | Recall@3 | > 0.85 | query → expected activity |
| VLM 分类 | activity type | > 85% | 标注 20+ 截图 |
| 每日总结 | 忠实度 (LLM-as-Judge) | > 0.7 / 1.0 | G-Eval |
| 活动聚合 | merge 边界正确率 | 100% | 40 个边界 case |

### 压力测试

| 场景 | 指标 | 期望值 | 方法 |
|---|---|---|---|
| SQLite 3 连接并发 | 读/写延迟 | < 100ms | multiprocessing |
| worker 线程池 | 2 线程 50 事件 | 不丢事件 | 事件计数 |

## 容器适配

`run_all.py` 自动检测运行环境：

```python
_IN_DOCKER = os.path.exists("/.dockerenv")

def import_module(name):
    if _IN_DOCKER:
        return __import__(name, fromlist=[""])
    else:
        # Outside: use HTTP API or docker exec
        raise NotImplementedError("Run eval inside docker container")
```

**推荐运行方式**：

```bash
# 直接进入容器运行
docker compose exec memory python -m tests.eval.run_all

# 或复制到容器内运行（适合需要系统依赖的模块）
docker compose cp tests/eval memory:/app/tests/
docker compose exec memory python -m tests.eval.run_all
```

## 输出物

每次运行生成一份 HTML 报告：

```
tests/eval/reports/eval-2026-07-15.html
```

同目录保留最新基线 `baseline.json`。下轮运行自动对比并标注 +/-。
