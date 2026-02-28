# 🗓️ Voice Scheduling Agent

> **Agentic AI voice scheduling assistant** with ReAct reasoning, real-time WebSocket communication, MCP server, and a modern dark-themed frontend.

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

---

## 🏗️ Architecture

```
Voice-Scheduling-Agent/
├── app.py                      # FastAPI backend (REST + WebSocket)
├── static/                     # Frontend SPA
│   ├── index.html              # Single-page application
│   ├── css/main.css            # Dark theme styles
│   └── js/
│       ├── app.js              # Main orchestrator
│       ├── ws-manager.js       # WebSocket connection manager
│       ├── voice-capture.js    # Mic recording & waveform
│       ├── chat-ui.js          # Chat interface & streaming
│       ├── calendar-ui.js      # Calendar grid & events
│       └── agent-status.js     # Reasoning display & tools
├── agents/                     # Agentic AI framework
│   ├── base_agent.py           # Base agent with ReAct loop
│   ├── scheduling_agent.py     # Main scheduling agent
│   ├── memory.py               # Hybrid memory system
│   └── planner.py              # Task decomposition
├── tools/                      # Tool registry & implementations
│   ├── base_tool.py            # Abstract base tool
│   ├── tool_registry.py        # Central registry
│   ├── calendar_tools.py       # Schedule, list, cancel, remind
│   └── scheduling_tools.py     # Conflicts, slots, suggestions
├── mcp_server/                 # MCP JSON-RPC server
│   └── server.py
├── services/                   # Backend services
│   ├── stt_service.py          # Faster-Whisper STT
│   ├── tts_service.py          # Piper TTS
│   ├── llm_service_openai.py   # OpenAI LLM service
│   ├── llm_service.py          # Anthropic LLM service
│   └── calendar_service.py     # Google Calendar API
├── config/
│   └── settings.py             # Centralized configuration
├── utils/
│   ├── date_parser.py          # Natural language date parsing
│   └── audio_utils.py          # Audio processing utilities
├── run_mcp.py                  # Standalone MCP server entry point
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

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

