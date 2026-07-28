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

see-screen-AI continuously captures your desktop screen, analyzes activity with a Vision Language Model (VLM), and produces a rich timeline, daily summaries with focus scores, inferred TODO items, and an LLM-powered chat interface — all running locally on your machine.

### Features

- **Continuous Screen Capture** — grabs screenshots every N seconds with a configurable interval
- **3-Stage Dedup Pipeline** — pHash → histogram similarity → CLIP embedding; cheap checks before expensive ML inference
- **VLM Activity Analysis** — classifies screen content into activity types (coding, browsing, reading, meeting, idle, other) with descriptions and content summaries
- **Activity Aggregation** — same-activity events within 5 minutes merge into one session
- **Daily/Weekly/Monthly Summaries** — AI-generated summaries with focus scores and inferred TODO items
- **Semantic Search** — natural language search over your activity history via BGE embeddings + Faiss index
- **LLM Chat Interface** — ReAct agent with 6 tools for Q&A about your desktop activity, with streaming responses
- **Semantic Cache** — VLM responses cached by embedding similarity, saving API costs
- **Privacy-First** — screenshots, embeddings, and activity logs never leave your machine (unless you configure a remote API)
- **Web UI** — Svelte 5 dashboard with timeline charts, focus trends, activity distribution, chat panel
- **CLI** — Click + Rich command-line interface for quick queries
- **Evaluation Framework** — 4-phase benchmark/accuracy/stress/integration testing with HTML reports

### Architecture

Three containers communicate via a shared SQLite database:

```
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│   CAPTURE    │    │    MEMORY    │    │     WEB      │
│  (screen)    │    │  (analysis)  │    │  (frontend)  │
│              │    │              │    │              │
│ ScreenGrab   │    │ VLM analyze  │    │ FastAPI      │
│ DedupPipe    │───▶│ ActivityAgg  │───▶│ Svelte 5 UI  │
│ (pHash→hist→ │    │ Summarizer   │    │ ReAct Agent  │
│  CLIP)       │    │ BGE Embed    │    │ Click CLI    │
│ MobileCLIP   │    │ Faiss Index  │    │ LangChain    │
│   ↓          │    │   ↓          │    │   ↓          │
│  SQLite ◀────│────│◀ SQLite      │────│▶ SQLite      │
└──────────────┘    └──────────────┘    └──────────────┘
```

#### Services

| Service | Role | Key Tech |
|---------|------|----------|
| **Capture** | Screen grab + dedup | python-mss, PIL, ONNX (MobileCLIP-S0) |
| **Memory** | VLM analysis + aggregation + summaries | OpenAI/Ollama, BGE, Faiss |
| **Web** | API + UI + CLI + Chat | FastAPI, Svelte 5, LangChain |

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
├── memory/                 # Analysis service
│   ├── src/
│   │   ├── main.py         # Poll loop + worker threads
│   │   ├── vlm.py          # VLM screenshot analysis
│   │   ├── activity.py     # Activity aggregation
│   │   ├── summarizer.py   # Daily summary generation
│   │   └── event_status.py # Event state machine
│   ├── Dockerfile
│   └── requirements.txt
├── web/                    # Web service
│   ├── src/
│   │   ├── main.py         # FastAPI app
│   │   ├── routers/        # API routes
│   │   ├── agent/          # ReAct agent (LangChain)
│   │   └── config.py       # Settings
│   ├── cli/main.py         # Click + Rich CLI
│   ├── ui/                 # Svelte 5 frontend
│   ├── Dockerfile
│   └── requirements.txt
├── shared/                 # Shared libraries
│   ├── db/schema.py        # SQLite schema + migrations
│   ├── harness/            # LLM harness (cache, retry, rate-limit, cost tracking)
│   └── memory/             # BGE embedding, Faiss index, retrieval, time parser
├── tests/
│   └── eval/               # 4-phase evaluation framework
├── scripts/                # ML model download script
├── docker-compose.yml
├── Makefile
└── .env.example
```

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

### CLI

```bash
# View recent activity timeline
docker compose exec web python -m web.cli.main timeline

# Activity stats for a specific date
docker compose exec web python -m web.cli.main stats --date 2026-07-13

# Daily summary report
docker compose exec web python -m web.cli.main report --date 2026-07-13

# Ask a question about your activity
docker compose exec web python -m web.cli.main ask "How much time did I spend coding today?"
```

### Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | (required) | LLM provider API key |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | API base URL |
| `DISPLAY` | `:0` | X11 display to capture |
| `CAPTURE_INTERVAL` | `5` | Seconds between screenshots |
| `PHASH_THRESHOLD` | `8` | pHash Hamming distance threshold |
| `HIST_THRESHOLD` | `0.95` | Histogram cosine similarity threshold |
| `SEMANTIC_THRESHOLD` | `0.92` | CLIP embedding similarity threshold |
| `VLM_BACKEND` | `openai` | VLM backend: `openai` or `local` |
| `WEB_PORT` | `8000` | Web UI port |
| `LOG_LEVEL` | `INFO` | Logging level |
| `HARNESS_RATE_LIMIT_RPM` | `10` | API rate limit (requests per minute) |
| `CLASSIFY_MODEL` | (optional) | Custom model for intent classification |
| `SUMMARY_HOUR` | `23` | Daily summary generation hour (UTC) |
| `SUMMARY_MINUTE` | `30` | Daily summary generation minute (UTC) |

See [`.env.example`](.env.example) for all options.

### Key Design

- **Heuristic dedup before ML** — cheap perceptual hash and histogram checks first, expensive CLIP embedding only when needed
- **Semantic cache** — VLM responses cached by embedding cosine similarity; similar screenshots reuse prior analysis
- **Activity aggregation** — same-activity events within 5 minutes merge into a single session
- **LLM harness** — unified interface with caching, retry with exponential backoff, circuit breaker, token bucket rate limiting, and cost tracking

### Tech Stack

| Layer | Technology |
|-------|-----------|
| Screen Capture | python-mss, Pillow, ONNX Runtime (MobileCLIP-S0) |
| LLM | OpenAI-compatible API / Ollama |
| Text Embedding | BGE-small-zh-v1.5 (ONNX) |
| Vector Search | Faiss (IndexFlatIP) |
| Backend | Python 3.12, FastAPI, SQLite (WAL mode) |
| Frontend | Svelte 5, Vite |
| CLI | Click + Rich |
| Agent | LangChain ReAct |

### License

Apache 2.0. See [LICENSE](LICENSE).

</details>

---

<details>
<summary><b>中文</b></summary>

**see-screen-AI** 持续捕获您的桌面屏幕，使用视觉语言模型（VLM）分析活动，生成丰富的时间线、带有专注度评分的每日摘要、推断的待办事项，以及由 LLM 驱动的聊天界面——全部在您的本地机器上运行。

### 特性

- **持续屏幕捕获** — 可配置间隔，每秒捕获屏幕截图
- **三级去重管道** — pHash → 直方图相似度 → CLIP 嵌入，优先执行低成本检查，仅在需要时进行昂贵的 ML 推理
- **VLM 活动分析** — 将屏幕内容分类为活动类型（编码、浏览、阅读、会议、空闲、其他），附带描述和内容摘要
- **活动聚合** — 5 分钟内的同类活动事件合并为一个会话
- **日/周/月摘要** — AI 生成的摘要，附带专注度评分和推断的待办事项
- **语义搜索** — 通过 BGE 嵌入 + Faiss 索引，对活动历史进行自然语言搜索
- **LLM 聊天界面** — ReAct 代理，配备 6 个工具，支持流式响应
- **语义缓存** — 通过嵌入相似度缓存 VLM 响应，节省 API 开销
- **隐私优先** — 屏幕截图、嵌入和活动日志默认不会离开您的机器
- **Web 界面** — Svelte 5 仪表盘，包含时间线图表、专注度趋势、聊天面板
- **命令行工具** — Click + Rich 驱动的命令行界面
- **评估框架** — 4 阶段基准测试/准确率/压力/集成测试，生成 HTML 报告

### 架构

三个容器通过共享的 SQLite 数据库通信：

```
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│    CAPTURE   │    │    MEMORY    │    │     WEB      │
│   (屏幕捕获)  │    │  (VLM分析)   │    │   (前端界面)  │
│              │    │              │    │              │
│ ScreenGrab   │    │ VLM analyze  │    │ FastAPI      │
│ DedupPipe    │───▶│ ActivityAgg  │───▶│ Svelte 5 UI  │
│ (pHash→hist→ │    │ Summarizer   │    │ ReAct Agent  │
│  CLIP)       │    │ BGE Embed    │    │ Click CLI    │
│ MobileCLIP   │    │ Faiss Index  │    │ LangChain    │
│   ↓          │    │   ↓          │    │   ↓          │
│  SQLite ◀────│────│◀ SQLite      │────│▶ SQLite      │
└──────────────┘    └──────────────┘    └──────────────┘
```

#### 服务说明

| 服务 | 职责 | 核心技术 |
|------|------|----------|
| **Capture** | 屏幕捕获 + 去重 | python-mss, PIL, ONNX (MobileCLIP-S0) |
| **Memory** | VLM 分析 + 聚合 + 摘要 | OpenAI/Ollama, BGE, Faiss |
| **Web** | API + UI + CLI + 聊天 | FastAPI, Svelte 5, LangChain |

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

### 配置说明

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `OPENAI_API_KEY` | (必需) | LLM 提供商 API 密钥 |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | API 基础地址 |
| `DISPLAY` | `:0` | 要捕获的 X11 显示器 |
| `CAPTURE_INTERVAL` | `5` | 截图间隔（秒） |
| `PHASH_THRESHOLD` | `8` | pHash 汉明距离阈值 |
| `HIST_THRESHOLD` | `0.95` | 直方图余弦相似度阈值 |
| `SEMANTIC_THRESHOLD` | `0.92` | CLIP 嵌入相似度阈值 |
| `VLM_BACKEND` | `openai` | VLM 后端：`openai` 或 `local` |
| `WEB_PORT` | `8000` | Web 界面端口 |
| `LOG_LEVEL` | `INFO` | 日志级别 |
| `HARNESS_RATE_LIMIT_RPM` | `10` | API 速率限制（每分钟请求数） |
| `CLASSIFY_MODEL` | (可选) | 意图分类的自定义模型 |
| `SUMMARY_HOUR` | `23` | 每日摘要生成小时（UTC） |
| `SUMMARY_MINUTE` | `30` | 每日摘要生成分钟（UTC） |

详见 [`.env.example`](.env.example)。

### 关键设计

- **启发式先去重，后 ML** — 先进行低成本的感知哈希和直方图检查，仅在需要时运行昂贵的 CLIP 嵌入
- **语义缓存** — 通过嵌入余弦相似度缓存 VLM 响应，节省 API 开销
- **活动聚合** — 5 分钟内的同类活动合并为一个会话
- **LLM 工程层** — 统一的接口，包含缓存、指数退避重试、熔断器、令牌桶速率限制和成本追踪

### 技术栈

| 层次 | 技术 |
|------|------|
| 屏幕捕获 | python-mss, Pillow, ONNX Runtime (MobileCLIP-S0) |
| LLM | OpenAI 兼容 API / Ollama |
| 文本嵌入 | BGE-small-zh-v1.5 (ONNX) |
| 向量搜索 | Faiss (IndexFlatIP) |
| 后端 | Python 3.12, FastAPI, SQLite (WAL 模式) |
| 前端 | Svelte 5, Vite |
| CLI | Click + Rich |
| Agent | LangChain ReAct |

### 许可证

Apache 2.0。详见 [LICENSE](LICENSE)。

</details>

---

<p align="center">
  <a href="https://github.com/lisfansic/see-screen-AI">GitHub</a>
</p>
