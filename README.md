<div align="center">
  <h1>see-screen-AI</h1>
  <p><em>Privacy-first, local desktop screen perception agent powered by Vision Language Models</em></p>
  <p>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache%202.0-blue.svg" alt="License"></a>
    <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.12-blue" alt="Python 3.12"></a>
  </p>
</div>

---

<details open>
<summary><b>English</b></summary>

see-screen-AI continuously captures your desktop screen, analyzes activity with a Vision Language Model (VLM), and produces a rich timeline of what you worked on, daily/weekly/monthly summaries with focus scores, inferred TODO items, and an LLM-powered chat interface for querying your activity history — all running locally on your machine.

---

### Design Philosophy / 设计理念

see-screen-AI is built on four design principles:

- **Privacy-first**: All screen captures, embeddings, and logs stay on your machine. Remote APIs are optional and used only for VLM analysis.
- **Cost-aware pipeline**: Cheap heuristic checks run before expensive ML inference. Semantic caching avoids redundant LLM calls. Task-to-model routing maps simple tasks to cheaper models.
- **Progressive data compression**: Raw screenshots → structured events → aggregated activities → daily summaries → periodic summaries. Each layer reduces data while preserving signal.
- **Crash resilience**: Atomic state transitions, boot-time recovery of in-flight events, and circuit breakers ensure the system survives restarts and API failures.

---

### Architecture

see-screen-AI is a three-container system that communicates via a shared SQLite database.

```
┌───────────────────┐     ┌───────────────────┐     ┌───────────────────┐
│     CAPTURE       │     │      MEMORY       │     │       WEB         │
│   (screen grab)   │     │   (perception)    │     │   (interface)     │
│                   │     │                   │     │                   │
│  ScreenGrabber ───┤────▶│  VLM Analyzer     │     │  FastAPI REST API │
│  DedupPipeline    │     │  ActivityAgg      │────▶│  Svelte 5 UI      │
│  (pHash → hist →  │     │  DailySummarizer  │     │  ReAct Agent      │
│   MobileCLIP)     │     │  PeriodicSummary  │     │  Click + Rich CLI │
│                   │     │  BGE Embedding    │     │  LangChain Tools  │
│                   │     │  Faiss Index      │     │                   │
│         ↓         │     │         ↓         │     │         ↓         │
│    events table   │     │  activities table │     │  summaries table  │
│                   │     │  summaries table  │     │  chat_messages    │
│    SQLite ◀───────│─────│▶ SQLite           │─────│▶ SQLite           │
└───────────────────┘     └───────────────────┘     └───────────────────┘
        │                         │                          │
        └─────────────────────────┴──────────────────────────┘
                         Shared Docker Volume
                  (SQLite DB + screenshot PNG files)
```

#### Service Roles

| Service | Responsibility | Key Technologies |
|---------|---------------|------------------|
| **Capture** | Continuous screen capture + 3-stage dedup + event persistence | python-mss, Pillow, ONNX Runtime (MobileCLIP-S0) |
| **Memory** | VLM screenshot analysis + activity aggregation + summary generation + semantic embedding | OpenAI/Ollama, BGE-small-zh-v1.5, Faiss |
| **Web** | REST API + web dashboard + CLI tool + LLM chat agent | FastAPI, Svelte 5, LangChain ReAct |

---

### UI Preview

<img src="docs/images/ui.png" alt="see-screen-AI Web Dashboard" width="800">

---

### Memory System: Three-Tier Architecture

see-screen-AI implements a progressive memory system that compresses raw screen data through three tiers:

```
Hot Tier (seconds)      Warm Tier (minutes/hours)    Cold Tier (days/weeks)
──────────────────      ──────────────────────       ─────────────────────
Continuous screen       Aggregated activity          Structured summaries
capture (every 5s)      sessions (merged within      with focus scores and
                        5-min windows)               inferred priorities
      │                         │                            │
      │  VLM analysis           │  Daily summary             │  Periodic
      │  (GPT-4o/Qwen-VL)       │  (23:30 UTC)               │  aggregation
      ▼                         ▼                            ▼
┌──────────────┐      ┌──────────────────┐         ┌──────────────────┐
│  events      │      │  activities      │         │  summaries       │
│  (raw,       │ ────▶│  (merged         │ ───────▶│  + periodic_     │
│   pending)   │      │   sessions)      │         │   summaries      │
│              │      │  + BGE embeddings│         │  + Faiss index   │
│  status FSM: │      │  + Faiss index   │         │  + chat messages │
│  pending →   │      │                  │         │                  │
│  processing→ │      │  Semantic search │         │  ReAct agent     │
│  analyzed→   │      │  (cosine sim)    │         │  (6 tools)       │
│  done        │      │                  │         │                  │
└──────────────┘      └──────────────────┘         └──────────────────┘
```

#### Event State Machine

Each screenshot event passes through a formal state machine with optimistic locking:

```
PENDING ──→ PROCESSING ──→ ANALYZED ──→ DONE
                │
                └──→ FAILED
```

- `PENDING`: Newly captured screenshot, ready for analysis
- `PROCESSING`: Currently being analyzed by a VLM worker thread
- `ANALYZED`: VLM analysis complete, waiting to be merged into an activity session
- `DONE`: Merged into an activity, final state
- `FAILED`: VLM analysis failed, will be retried after boot (reset to PENDING)

On startup, any events stuck in `PROCESSING` or `ANALYZED` (from a crash) are automatically reset to `PENDING`.

#### Data Flow

```
1. CAPTURE: Screen grab → 3-stage dedup → INSERT events(status=PENDING)
2. MEMORY:  Poll events(status=PENDING) → VLM analyze → UPDATE activity fields
3. MEMORY:  Merge into activity session (5-min window, same activity type)
4. MEMORY:  Generate BGE embedding → Add to Faiss index
5. MEMORY:  Generate daily summary (23:30 UTC) → summaries table
6. MEMORY:  Generate weekly (Mon) / monthly (1st) summaries
7. WEB:     Serve via REST API / Svelte UI / CLI / Chat agent
```

---

### Dedup Pipeline: Three Stages

The capture service uses a cascading dedup pipeline that stops at the first check that determines the frame is a duplicate:

```
Screen capture
      │
      ▼
┌──────────────────┐
│  Stage 1: pHash  │  Perceptual hash (64-bit DCT)
│  (cheapest)      │  Hamming distance ≤ 8 → duplicate, skip
└────────┬─────────┘
         │ (not dup)
         ▼
┌──────────────────┐
│  Stage 2: Hist   │  RGB histogram cosine similarity
│  (cheap)         │  Similarity ≥ 0.95 → duplicate, skip
└────────┬─────────┘
         │ (not dup)
         ▼
┌──────────────────┐
│  Stage 3: CLIP   │  MobileCLIP-S0 embedding cosine similarity
│  (expensive)     │  Similarity ≥ 0.92 → duplicate, skip
└────────┬─────────┘
         │ (new frame)
         ▼
    Save to SQLite + disk
```

This heuristic-before-ML approach means 90%+ of duplicate frames are caught by the cheap pHash stage, and the expensive ONNX model runs only for near-duplicate boundary cases.

---

### LLM Harness: Unified Resilience Layer

All LLM calls go through a shared harness that provides:

- **Task-to-model routing**: VLM analysis → gpt-4o, summarization → gpt-4o-mini, classification → gpt-4o-mini, chat → gpt-4o-mini (all with local Qwen-VL fallback)
- **Semantic cache**: VLM responses cached by embedding cosine similarity (threshold: 0.98), saving API costs on near-identical screenshots
- **Rate limiting**: Per-model token bucket (default 10 RPM)
- **Retry with exponential backoff**: Up to 1 retry with increasing delays
- **Circuit breaker**: After 5 consecutive failures, stops calling for a recovery period
- **Cost tracking**: Logs prompt/completion tokens and estimated USD cost per call
- **Structured output**: Pydantic schema validation + LLM repair on parse failure

---

### Quick Start

```bash
# Prerequisites: Docker & Docker Compose, Linux with X11, API key

git clone https://github.com/lisfansic/see-screen-AI.git
cd see-screen-AI

cp .env.example .env
# Edit .env: set OPENAI_API_KEY

make up
# Visit http://localhost:8000
```

### Stop & Reset

```bash
make down                   # Stop all containers
make clean-db               # Purge all screenshots, database, and restart
```

### CLI

```bash
# Recent activity timeline
docker compose exec web python -m web.cli.main timeline

# Activity stats for a specific date
docker compose exec web python -m web.cli.main stats --date 2026-07-13

# Daily summary report
docker compose exec web python -m web.cli.main report --date 2026-07-13

# Ask a question about your activity
docker compose exec web python -m web.cli.main ask "How much time did I spend coding today?"
```

---

### Project Structure

```
see-screen-AI/
├── capture/                # Screen capture service
│   ├── src/
│   │   ├── main.py         # Capture loop
│   │   ├── screen.py       # X11 screen grabber (mss)
│   │   ├── dedup.py        # 3-stage dedup pipeline
│   │   └── embedding.py    # MobileCLIP embedder (ONNX)
│   ├── Dockerfile
│   └── requirements.txt
├── memory/                 # Memory & analysis service
│   ├── src/
│   │   ├── main.py         # Poll loop + worker threads
│   │   ├── vlm.py          # VLM screenshot analysis
│   │   ├── activity.py     # Activity aggregation (5-min window)
│   │   ├── summarizer.py   # Daily summary generation
│   │   ├── periodic_summarizer.py  # Weekly/monthly summaries
│   │   └── event_status.py # Event state machine
│   ├── Dockerfile
│   └── requirements.txt
├── web/                    # Web service
│   ├── src/
│   │   ├── main.py         # FastAPI app
│   │   ├── routers/        # events, activities, summaries, chat, settings
│   │   ├── agent/          # LangChain ReAct agent (6 tools)
│   │   ├── chat_memory.py  # Chat message persistence
│   │   └── llm.py          # Chat harness wrapper
│   ├── cli/main.py         # Click + Rich CLI
│   ├── ui/                 # Svelte 5 frontend
│   ├── Dockerfile
│   └── requirements.txt
├── shared/                 # Shared libraries
│   ├── db/schema.py        # SQLite schema + migrations (10 tables)
│   ├── harness/            # LLM harness: caching, retry, rate-limit, circuit-breaker, cost
│   │   ├── backends/       # OpenAI + Ollama backends
│   │   ├── harness.py      # Unified analyze() entry point
│   │   ├── cache.py        # Semantic cache (cosine similarity)
│   │   ├── retry.py        # Exponential backoff + circuit breaker
│   │   ├── rate_limit.py   # Token bucket rate limiter
│   │   └── cost.py         # Per-call cost tracking
│   └── memory/             # Memory layer
│       ├── embedding.py    # BGE-small-zh ONNX embedding (512d)
│       ├── vector_index.py # Faiss IndexFlatIP
│       ├── retrieval.py    # fetch_today_activities, semantic_search
│       ├── format.py       # Duration/presentation formatting
│       ├── time_parser.py  # Chinese time reference parser
│       └── manager.py      # Deprecated legacy RAG
├── tests/
│   └── eval/               # 4-phase evaluation framework
│       ├── benchmarks/     # Latency benchmarks (pytest-benchmark)
│       ├── accuracy/       # F1, Recall@K, LLM-as-Judge
│       ├── stress/         # SQLite concurrent read/write
│       ├── e2e/            # End-to-end pipeline tests
│       └── judge.py        # LLM-as-Judge client
├── scripts/
│   └── download_models.sh  # MobileCLIP + BGE model download
├── docker-compose.yml
├── Makefile
└── .env.example
```

---

### Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | (required) | LLM provider API key |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | API base URL (for proxies) |
| `DISPLAY` | `:0` | X11 display to capture |
| `CAPTURE_INTERVAL` | `5` | Seconds between screenshots |
| `PHASH_THRESHOLD` | `8` | pHash Hamming distance threshold |
| `HIST_THRESHOLD` | `0.95` | Histogram cosine similarity threshold |
| `SEMANTIC_THRESHOLD` | `0.92` | CLIP embedding similarity threshold |
| `VLM_BACKEND` | `openai` | VLM backend: `openai` or `local` |
| `LOCAL_VLM_MODEL` | `qwen-vl` | Local model name (Ollama) |
| `WEB_PORT` | `8000` | Web UI port |
| `LOG_LEVEL` | `INFO` | Logging level |
| `HARNESS_RATE_LIMIT_RPM` | `10` | API rate limit (requests/min) |
| `HARNESS_CACHE_TTL` | `300` | Semantic cache TTL (seconds) |
| `SUMMARY_HOUR` | `23` | Daily summary hour (UTC) |
| `SUMMARY_MINUTE` | `30` | Daily summary minute (UTC) |

---

### Tech Stack

| Layer | Technology |
|-------|-----------|
| Screen Capture | python-mss, Pillow, ONNX Runtime (MobileCLIP-S0) |
| LLM | OpenAI-compatible API / Ollama (Qwen-VL) |
| Text Embedding | BGE-small-zh-v1.5 (ONNX, 512d) |
| Vector Search | Faiss (IndexFlatIP, cosine similarity) |
| Storage | SQLite (WAL mode), 10 tables |
| Backend | Python 3.12, FastAPI |
| Frontend | Svelte 5, Vite (zh-CN + en i18n) |
| CLI | Click + Rich |
| Agent | LangChain ReAct (6 tools) |

---

### License

Apache 2.0. See [LICENSE](LICENSE).

</details>

---

<details>
<summary><b>中文</b></summary>

**see-screen-AI** 持续捕获您的桌面屏幕，使用视觉语言模型（VLM）分析活动，生成丰富的时间线、带有专注度评分的每日/周/月摘要、推断的待办事项，以及由 LLM 驱动的聊天界面——全部在您的本地机器上运行。

---

### 设计理念

see-screen-AI 基于四项核心设计原则：

- **隐私优先**：所有屏幕截图、嵌入向量和活动日志默认留在您的机器上。远程 API 为可选项，仅用于 VLM 分析。
- **成本感知管道**：低成本启发式检查优先于昂贵的 ML 推理。语义缓存避免冗余的 LLM 调用。任务到模型的路由将简单任务映射到更便宜的模型。
- **渐进式数据压缩**：原始截图 → 结构化事件 → 聚合活动 → 每日摘要 → 周期摘要。每一层在保留信号的同时减少数据量。
- **崩溃恢复**：原子状态转换、启动时恢复处理中的事件、熔断器确保系统在重启和 API 故障后继续运行。

---

### 架构

三个容器通过共享的 SQLite 数据库通信：

```
┌───────────────────┐     ┌───────────────────┐     ┌───────────────────┐
│     CAPTURE       │     │      MEMORY       │     │       WEB         │
│   (屏幕捕获)       │     │   (感知分析)       │     │   (交互界面)       │
│                   │     │                   │     │                   │
│  ScreenGrabber ───┤────▶│  VLM Analyzer     │     │  FastAPI REST API │
│  DedupPipeline    │     │  ActivityAgg      │────▶│  Svelte 5 UI      │
│  (pHash → hist →  │     │  DailySummarizer  │     │  ReAct Agent      │
│   MobileCLIP)     │     │  PeriodicSummary  │     │  Click + Rich CLI │
│                   │     │  BGE Embedding    │     │  LangChain Tools  │
│                   │     │  Faiss Index      │     │                   │
│         ↓         │     │         ↓         │     │         ↓         │
│    events table   │     │  activities table │     │  summaries table  │
│                   │     │  summaries table  │     │  chat_messages    │
│    SQLite ◀───────│─────│▶ SQLite           │─────│▶ SQLite           │
└───────────────────┘     └───────────────────┘     └───────────────────┘
        │                         │                          │
        └─────────────────────────┴──────────────────────────┘
                         Docker 共享数据卷
                  (SQLite 数据库 + 截图 PNG 文件)
```

#### 服务说明

| 服务 | 职责 | 核心技术 |
|------|------|----------|
| **Capture** | 持续屏幕捕获 + 三级去重 + 事件持久化 | python-mss, Pillow, ONNX Runtime (MobileCLIP-S0) |
| **Memory** | VLM 截图分析 + 活动聚合 + 摘要生成 + 语义嵌入 | OpenAI/Ollama, BGE-small-zh-v1.5, Faiss |
| **Web** | REST API + 网页仪表盘 + 命令行工具 + LLM 聊天 | FastAPI, Svelte 5, LangChain ReAct |

---

### 界面预览

<img src="docs/images/ui.png" alt="see-screen-AI Web 仪表盘" width="800">

---

### 记忆系统：三层架构

see-screen-AI 实现了渐进式记忆系统，将原始屏幕数据通过三个层级压缩：

```
热层 (秒级)              温层 (分钟/小时级)            冷层 (天/周级)
──────────────────      ──────────────────────       ─────────────────────
持续屏幕捕获              聚合的活动会话                  结构化摘要
(每5秒一次)               (5分钟内同类活动合并)           含专注度评分和推断待办
      │                         │                            │
      │  VLM 分析               │  每日摘要                   │  周期聚合
      │  (GPT-4o/Qwen-VL)       │  (UTC 23:30)               │
      ▼                         ▼                            ▼
┌──────────────┐      ┌──────────────────┐         ┌──────────────────┐
│  events      │      │  activities      │         │  summaries       │
│  (原始事件)   │ ────▶│  (合并会话)      │ ───────▶│  + periodic_     │
│              │      │  + BGE 嵌入      │         │   summaries      │
│  状态机:     │      │  + Faiss 索引    │         │  + Faiss 索引    │
│  pending →   │      │                  │         │  + 聊天消息      │
│  processing→ │      │  语义搜索        │         │                  │
│  analyzed→   │      │  (余弦相似度)    │         │  ReAct 代理      │
│  done        │      │                  │         │  (6 个工具)      │
└──────────────┘      └──────────────────┘         └──────────────────┘
```

#### 事件状态机

每个截图事件通过形式化的状态机流转，使用乐观锁进行并发控制：

```
PENDING ──→ PROCESSING ──→ ANALYZED ──→ DONE
                │
                └──→ FAILED
```

- `PENDING`: 新捕获的截图，等待分析
- `PROCESSING`: 正在被 VLM 工作线程分析
- `ANALYZED`: VLM 分析完成，等待合并到活动会话
- `DONE`: 已合并到活动，最终状态
- `FAILED`: VLM 分析失败，启动后自动重置为 PENDING 重试

系统启动时，任何卡在 `PROCESSING` 或 `ANALYZED` 状态的事件（因崩溃导致）会自动重置为 `PENDING`。

#### 数据流

```
1. CAPTURE: 屏幕截图 → 三级去重 → INSERT events(status=PENDING)
2. MEMORY:  轮询 events(status=PENDING) → VLM 分析 → 更新活动字段
3. MEMORY:  合并到活动会话 (5分钟窗口，同类活动)
4. MEMORY:  生成 BGE 嵌入 → 添加到 Faiss 索引
5. MEMORY:  生成每日摘要 (UTC 23:30) → summaries 表
6. MEMORY:  生成周报 (周一) / 月报 (每月1日)
7. WEB:     通过 REST API / Svelte UI / CLI / 聊天代理提供服务
```

---

### 去重管道：三级级联

捕获服务使用级联去重管道，在第一个检测到重复的级别即停止：

```
屏幕截图
      │
      ▼
┌──────────────────┐
│  第一级: pHash   │  感知哈希 (64位 DCT)
│  (最廉价)        │  汉明距离 ≤ 8 → 重复，跳过
└────────┬─────────┘
         │ (非重复)
         ▼
┌──────────────────┐
│  第二级: 直方图   │  RGB 直方图余弦相似度
│  (廉价)          │  相似度 ≥ 0.95 → 重复，跳过
└────────┬─────────┘
         │ (非重复)
         ▼
┌──────────────────┐
│  第三级: CLIP    │  MobileCLIP-S0 嵌入余弦相似度
│  (昂贵)          │  相似度 ≥ 0.92 → 重复，跳过
└────────┬─────────┘
         │ (新画面)
         ▼
    保存到 SQLite + 磁盘
```

这种启发式优先的策略意味着 90%+ 的重复帧在廉价的 pHash 阶段就被捕获，昂贵的 ONNX 模型仅在边界情况运行。

---

### LLM 工程层：统一韧性层

所有 LLM 调用通过共享的工程层，提供以下能力：

- **任务到模型路由**：VLM 分析 → gpt-4o，摘要 → gpt-4o-mini，分类 → gpt-4o-mini，聊天 → gpt-4o-mini（均支持本地 Qwen-VL 回退）
- **语义缓存**：通过嵌入余弦相似度（阈值 0.98）缓存 VLM 响应，节省 API 开销
- **速率限制**：按模型的令牌桶（默认 10 RPM）
- **指数退避重试**：最多 1 次重试，延迟递增
- **熔断器**：连续 5 次失败后暂停调用，等待恢复
- **成本追踪**：记录每次调用的提示/补全令牌数和预估 USD 成本
- **结构化输出**：Pydantic 模型验证 + LLM 修复解析失败

---

### 快速开始

```bash
# 前置条件: Docker & Docker Compose, Linux + X11, API 密钥

git clone https://github.com/lisfansic/see-screen-AI.git
cd see-screen-AI

cp .env.example .env
# 编辑 .env: 填写 OPENAI_API_KEY

make up
# 访问 http://localhost:8000
```

### 停止与重置

```bash
make down                   # 停止所有容器
make clean-db               # 清除所有截图和数据库，然后重启
```

### CLI 使用

```bash
# 查看最近活动时间线
docker compose exec web python -m web.cli.main timeline

# 查询指定日期的活动统计
docker compose exec web python -m web.cli.main stats --date 2026-07-13

# 查看每日摘要报告
docker compose exec web python -m web.cli.main report --date 2026-07-13

# 向 AI 提问关于您的活动
docker compose exec web python -m web.cli.main ask "今天写代码花了多少时间？"
```

---

### 配置说明

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `OPENAI_API_KEY` | (必需) | LLM 提供商 API 密钥 |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | API 基础地址（使用代理时） |
| `DISPLAY` | `:0` | 要捕获的 X11 显示器 |
| `CAPTURE_INTERVAL` | `5` | 截图间隔（秒） |
| `PHASH_THRESHOLD` | `8` | pHash 汉明距离阈值 |
| `HIST_THRESHOLD` | `0.95` | 直方图余弦相似度阈值 |
| `SEMANTIC_THRESHOLD` | `0.92` | CLIP 嵌入相似度阈值 |
| `VLM_BACKEND` | `openai` | VLM 后端：`openai` 或 `local` |
| `LOCAL_VLM_MODEL` | `qwen-vl` | 本地模型名称（Ollama） |
| `WEB_PORT` | `8000` | Web 界面端口 |
| `LOG_LEVEL` | `INFO` | 日志级别 |
| `HARNESS_RATE_LIMIT_RPM` | `10` | API 速率限制（每分钟请求数） |
| `HARNESS_CACHE_TTL` | `300` | 语义缓存 TTL（秒） |
| `SUMMARY_HOUR` | `23` | 每日摘要小时（UTC） |
| `SUMMARY_MINUTE` | `30` | 每日摘要分钟（UTC） |

---

### 技术栈

| 层次 | 技术 |
|------|------|
| 屏幕捕获 | python-mss, Pillow, ONNX Runtime (MobileCLIP-S0) |
| LLM | OpenAI 兼容 API / Ollama (Qwen-VL) |
| 文本嵌入 | BGE-small-zh-v1.5 (ONNX, 512 维) |
| 向量搜索 | Faiss (IndexFlatIP, 余弦相似度) |
| 存储 | SQLite (WAL 模式), 10 张表 |
| 后端 | Python 3.12, FastAPI |
| 前端 | Svelte 5, Vite (中英文国际化) |
| CLI | Click + Rich |
| Agent | LangChain ReAct (6 个工具) |

---

### 许可证

Apache 2.0。详见 [LICENSE](LICENSE)。

</details>

---

<p align="center">
  <a href="https://github.com/lisfansic/see-screen-AI">GitHub</a>
</p>
