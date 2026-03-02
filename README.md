# 🗓️ Voice Scheduling Agent

> **Agentic AI voice scheduling assistant** with ReAct reasoning, scalable FastAPI architecture, LLM evaluations, real-time WebSocket communication, MCP server, and a modern dark-themed frontend.

![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-green?logo=fastapi)
![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o-orange?logo=openai)
![License](https://img.shields.io/badge/License-MIT-yellow)

---

## ✨ Features

### 🤖 Agentic AI Core
- **ReAct Reasoning Loop** — Observe → Think → Plan → Act → Reflect → Respond
- **8 Built-in Tools** — Calendar CRUD, conflict detection, slot finding, smart suggestions
- **Hybrid Memory System** — Short-term, long-term, and working memory with persistence
- **Task Planner** — Intent detection, multi-step task decomposition

### 🎙️ Voice Interface
- **Real-time voice recording** with waveform visualization
- **Speech-to-Text** via Faster-Whisper (local, private)
- **Text-to-Speech** via Piper TTS (local, private)
- **WebSocket streaming** for instant transcription and response

### 📅 Calendar Integration
- **Google Calendar API** support (OAuth2 + Service Account)
- **Built-in mock calendar** for demo/development mode
- **Mini calendar** with event indicators
- **Event list** with real-time updates

### 🖥️ Modern Frontend
- **Three-panel layout** — Voice controls, chat, calendar + reasoning
- **Dark glassmorphism theme** with animations
- **Streaming responses** with typing indicators
- **Responsive design** — Desktop, tablet, mobile
- **Agent reasoning visualization** — See the AI think step-by-step

### 🔌 MCP Server
- **Model Context Protocol** JSON-RPC 2.0 server
- **stdio transport** for tool integration
- **Resources** — Calendar events, memory, preferences

### 📐 Scalable Architecture
- **Application Factory** pattern (`create_app()`) — gunicorn/multi-worker ready
- **Layered API** — Routers, schemas, dependencies, middleware, WebSocket handler
- **Dependency Injection** via FastAPI `Depends()` — singleton agent, settings, services
- **Middleware Stack** — Error handling, request logging, token-bucket rate limiting
- **Pydantic v2 Schemas** — Validated request/response models for every endpoint

### 📊 LLM Evaluation Framework
- **6 Eval Metrics** — Intent accuracy, tool call F1, response quality, date parsing, hallucination detection, keyword containment
- **LLM-as-Judge** — GPT-4o-mini rates responses on helpfulness, accuracy, conciseness, and safety
- **20 Test Cases** — Covering scheduling, reminders, conflicts, edge cases, and multi-step tasks
- **CLI Runner** — `python -m evals.run_evals` with offline/online modes
- **Results Persistence** — JSON reports saved to `evals/results/`

---

## 🏗️ Architecture

```
Voice-Scheduling-Agent/
├── app.py                          # Thin entry point — application factory
├── api/                            # ⭐ Scalable API layer
│   ├── dependencies.py             # FastAPI DI (agent, settings singletons)
│   ├── routers/                    # Endpoint routers
│   │   ├── chat.py                 # POST /api/chat
│   │   ├── voice.py                # POST /api/voice, GET /api/audio
│   │   ├── calendar.py             # CRUD /api/events
│   │   └── agent.py                # GET /api/health, /agent/status, /agent/memory
│   ├── schemas/                    # Pydantic request/response models
│   │   ├── chat.py
│   │   ├── voice.py
│   │   ├── calendar.py
│   │   └── agent.py
│   ├── middleware/                  # Cross-cutting concerns
│   │   ├── error_handler.py        # Global JSON error responses
│   │   ├── logging_middleware.py   # Request timing & access logs
│   │   └── rate_limiter.py         # Token-bucket per-IP rate limiting
│   └── websocket/                  # Real-time communication
│       ├── manager.py              # Connection lifecycle & broadcast
│       └── handler.py              # Message routing & voice/text pipeline
├── evals/                          # ⭐ LLM Evaluation Framework
│   ├── run_evals.py                # CLI entry point
│   ├── runner.py                   # Eval orchestrator
│   ├── metrics/                    # Scoring functions
│   │   ├── tool_accuracy.py        # Tool call precision/recall/F1
│   │   ├── response_quality.py     # LLM-as-judge (GEval rubric)
│   │   ├── intent_accuracy.py      # Intent classification accuracy
│   │   ├── date_parsing.py         # ISO datetime comparison
│   │   └── hallucination.py        # Faithfulness detection
│   ├── datasets/                   # Test case datasets
│   │   ├── scheduling_eval.json    # 20 scheduling test cases
│   │   └── date_parsing_eval.json  # 8 date parsing test cases
│   └── results/                    # Auto-generated eval reports
├── static/                         # Frontend SPA
│   ├── index.html
│   ├── css/main.css
│   └── js/
│       ├── app.js
│       ├── ws-manager.js
│       ├── voice-capture.js
│       ├── chat-ui.js
│       ├── calendar-ui.js
│       └── agent-status.js
├── agents/                         # Agentic AI framework
│   ├── base_agent.py               # Base agent with ReAct loop
│   ├── scheduling_agent.py         # Main scheduling agent
│   ├── memory.py                   # Hybrid memory system
│   └── planner.py                  # Task decomposition
├── tools/                          # Tool registry & implementations
│   ├── base_tool.py
│   ├── tool_registry.py
│   ├── calendar_tools.py
│   └── scheduling_tools.py
├── mcp_server/
│   └── server.py                   # MCP JSON-RPC server
├── services/
│   ├── stt_service.py
│   ├── tts_service.py
│   ├── llm_service_openai.py
│   ├── llm_service.py
│   └── calendar_service.py
├── config/
│   └── settings.py                 # Centralized configuration
├── utils/
│   ├── date_parser.py
│   └── audio_utils.py
├── run_mcp.py
├── requirements.txt
└── .env.example
```

---

## 🚀 Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/YOUR_USERNAME/Voice-Scheduling-Agent.git
cd Voice-Scheduling-Agent
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env and set your OPENAI_API_KEY
```

**Required:**
- `OPENAI_API_KEY` — Your OpenAI API key (GPT-4o recommended)

**Optional:**
- `GOOGLE_CREDENTIALS_PATH` — Path to Google Calendar credentials JSON
- STT/TTS models are downloaded automatically on first use

### 3. Run

```bash
python app.py
```

Open **http://localhost:8000** in your browser.

---

## 🔧 API Endpoints

### REST API

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Health check + status |
| `POST` | `/api/chat` | Text chat with agent |
| `POST` | `/api/voice` | Upload audio for voice processing |
| `GET` | `/api/events` | List calendar events |
| `POST` | `/api/events` | Create calendar event |
| `DELETE` | `/api/events/{id}` | Delete calendar event |
| `GET` | `/api/agent/status` | Agent state, tools, memory |
| `GET` | `/api/agent/memory` | Agent memory details |

### WebSocket Protocol

Connect to `ws://localhost:8000/ws` for real-time communication.

**Client → Server:**
```json
{ "type": "text_message", "content": "Schedule a meeting tomorrow at 2pm" }
{ "type": "voice_start", "sampleRate": 16000 }
{ "type": "voice_chunk", "data": "<base64 audio>" }
{ "type": "voice_end" }
```

**Server → Client:**
```json
{ "type": "agent_thinking", "step": "Checking calendar...", "progress": 1, "total": 3 }
{ "type": "agent_response", "text": "I've scheduled...", "done": true }
{ "type": "transcript_final", "text": "Schedule a meeting..." }
{ "type": "tts_audio", "data": "<base64 wav>", "format": "wav" }
{ "type": "calendar_update", "events": [...] }
```

### Interactive API Docs

Visit **http://localhost:8000/docs** for the auto-generated Swagger UI.

---

## 🛠️ Tools

| Tool | Description |
|------|-------------|
| `schedule_meeting` | Create calendar events with title, time, attendees |
| `set_reminder` | Set time-based reminders |
| `list_events` | Query upcoming events by date range |
| `cancel_event` | Cancel events by ID or title |
| `check_conflicts` | Detect scheduling conflicts |
| `find_available_slots` | Find free time slots |
| `smart_schedule_suggestion` | AI-powered scheduling recommendations |
| `get_current_time` | Get current date/time info |

---

## 🔌 MCP Server

Run the standalone MCP server for integration with other tools:

```bash
python run_mcp.py
```

Supports JSON-RPC 2.0 over stdio with `tools/list`, `tools/call`, `resources/list`, `resources/read`, and `prompts/get`.

---

## 📝 Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | — | OpenAI API key (required) |
| `GOOGLE_CREDENTIALS_PATH` | — | Google Calendar OAuth credentials |
| `LLM_MODEL` | `gpt-4o` | LLM model to use |
| `STT_MODEL_SIZE` | `base` | Whisper model size (tiny/base/small/medium/large) |
| `LOG_LEVEL` | `INFO` | Logging level |

---

## � Scalable Architecture

The backend uses a **layered factory-based architecture** designed for horizontal scaling:

```
                 ┌─────────────────────┐
                 │      app.py         │  ← Thin assembler
                 │   create_app()      │
                 └────────┬────────────┘
                          │
          ┌───────────────┼───────────────┐
          │               │               │
    ┌─────▼─────┐  ┌─────▼─────┐  ┌──────▼──────┐
    │  Routers  │  │ Middleware │  │  WebSocket  │
    │ chat.py   │  │ error.py  │  │ handler.py  │
    │ voice.py  │  │ logging.py│  │ manager.py  │
    │ calendar  │  │ ratelimit │  └─────────────┘
    │ agent.py  │  └───────────┘
    └─────┬─────┘
          │  Depends()
    ┌─────▼──────────┐
    │ dependencies.py │  ← DI singletons
    │  get_agent()    │
    │  get_settings() │
    └─────┬──────────┘
          │
    ┌─────▼─────┐
    │   Agent   │
    │  Services │
    │   Tools   │
    └───────────┘
```

**Scaling options:**
- **Multiple workers**: `gunicorn app:app -w 4 -k uvicorn.workers.UvicornWorker`
- **WebSocket scaling**: Swap `ConnectionManager` for Redis PubSub adapter
- **Rate limiting**: Replace in-memory token bucket with Redis-based limiter
- **Container-ready**: Add a `Dockerfile` and deploy to Kubernetes / Cloud Run

---

## 📊 LLM Evaluations

The `evals/` directory contains a complete evaluation framework to measure agent quality.

### Run Evaluations

```bash
# Dry-run (tests framework, no LLM calls):
python -m evals.run_evals --mode offline

# Live evaluation against the agent:
python -m evals.run_evals --mode online

# With LLM-as-judge for response quality scoring:
python -m evals.run_evals --mode online --judge

# Filter to specific categories:
python -m evals.run_evals --mode online --category schedule_meeting set_reminder

# Limit number of cases:
python -m evals.run_evals --mode online --max-cases 5
```

### Eval Metrics

| Metric | Description | Method |
|--------|-------------|--------|
| **Intent Accuracy** | Correct intent classification from tool calls | Exact match |
| **Tool Call F1** | Precision/recall of tool selection | Set comparison |
| **Tool Argument Accuracy** | Correct tool parameters | Deep compare |
| **Response Quality** | Helpfulness, accuracy, conciseness, safety (1-5) | LLM-as-judge |
| **Date Parsing** | ISO datetime accuracy with tolerance | Numeric diff |
| **Hallucination Rate** | Claims not grounded in tool results | LLM-as-judge |
| **Keyword Containment** | Response includes expected keywords | String match |

### Sample Output

```
============================================================
  📊 EVAL RESULTS — scheduling_eval
  Mode: online | Cases: 20
  Time: 45.2s
============================================================
  🎯 Intent Accuracy:     85.0%
  🔧 Tool Call F1 (avg):  78.5%
  🔧 Tool Exact Match:    70.0%
  ⭐ Response Quality:     4.2/5.0
  📝 Contains Keywords:   90.0%
  🚨 Hallucination Rate:  5.0%
  ⏱️  Avg Latency:         2.26s
============================================================
```

---

## �📄 License

MIT License — see [LICENSE](LICENSE) for details.

