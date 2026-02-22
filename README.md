# ExecAI — Multi-Agent Executive Personal Assistant

A production-ready, Multi-Agent AI system that autonomously handles inbound meeting requests end-to-end — from voice/web intake, through RAG-powered research, scheduling negotiation, and Human-in-the-Loop (HITL) owner approval.

---

## 🚀 Quick Start (Local)

### Prerequisites

| Tool | Version | Install |
|------|---------|---------|
| Python | 3.11+ | python.org |
| Docker | 24+ | docker.com |
| Docker Compose | v2 | included with Docker |

### 1. Run Everything

```bash
# Clone / unzip the project, then:
cd executive_ai

# Start infrastructure + API (single command)
chmod +x scripts/*.sh
./scripts/run_local.sh
```

This will:
- Copy `.env.example` → `.env`
- Create a Python virtualenv and install dependencies
- Start Redis, Postgres, n8n, Prometheus, Grafana via Docker
- Start the FastAPI server on `http://localhost:8000`

### 2. Start the Agent Worker (separate terminal)

```bash
./scripts/run_worker.sh
```

### 3. Test with a Demo Request

```bash
./scripts/demo_request.sh
```

### 4. Stop Everything

```bash
./scripts/stop_local.sh
```

---

## 🏗️ Architecture

```
Voice (Vapi/Retell) ──┐
Web Form ─────────────┼──► FastAPI ──► Redis Queue ──► Agent Worker
                      │                                      │
                      └──────────────────────────────────────┘
                                                             │
                                                    LangGraph Engine
                                                    ┌────────┴────────┐
                                                    │  Supervisor     │
                                                    │  Research (RAG) │
                                                    │  Compliance     │
                                                    │  Scheduling     │
                                                    │  Negotiation    │
                                                    │  HITL Interrupt │
                                                    └────────┬────────┘
                                                             │
                                              Owner Dashboard / Approval API
```

---

## 📡 API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/webhook/web` | Web inbound meeting request |
| POST | `/webhook/voice/vapi` | Vapi voice webhook |
| POST | `/webhook/voice/retell` | Retell voice webhook |
| POST | `/conversations/{id}/approve` | HITL approve/reject |
| GET | `/conversations/{id}/summary` | Get HITL summary |
| GET | `/conversations/{id}/status` | Get conversation status |
| GET | `/health/live` | Liveness probe |
| GET | `/health/ready` | Readiness probe |
| GET | `/metrics` | Prometheus metrics |
| GET | `/docs` | Swagger UI |

### Authentication

In development mode, auth is bypassed automatically. For production:

| Header | Value | Role |
|--------|-------|------|
| `X-API-Key` | `dev-owner-key-12345` | owner (full access) |
| `X-API-Key` | `dev-service-key-67890` | service |
| `X-API-Key` | `dev-viewer-key-11111` | viewer (read-only) |

---

## 🔄 State Machine

```
INIT → RESEARCHING_GUEST → EVALUATING_PRIORITY → CHECKING_AVAILABILITY
     → NEGOTIATING_TIME → WAITING_FOR_OWNER_APPROVAL → CONFIRMED
                                                      → REJECTED → REGRET_SENT
                          → REGRET_SENT (no slots)
                          → FAILED (max retries)
                          → TIMEOUT (HITL expired)
```

---

## 🌐 Service URLs (Local)

| Service | URL | Credentials |
|---------|-----|-------------|
| **API** | http://localhost:8000 | — |
| **API Docs** | http://localhost:8000/docs | — |
| **n8n** | http://localhost:5678 | admin / changeme123 |
| **Grafana** | http://localhost:3001 | admin / admin |
| **Prometheus** | http://localhost:9090 | — |
| **Redis** | localhost:6379 | — |
| **Postgres** | localhost:5432 | execai / execai_password |

---

## ⚙️ Configuration

Edit `.env` to configure API keys:

```env
# Required for LLM-powered agents
OPENAI_API_KEY=sk-your-key-here

# Required for calendar integration
CAL_CLIENT_ID=your-cal-client-id
CAL_CLIENT_SECRET=your-cal-client-secret

# Optional: for RAG memory (system works without it)
PINECONE_API_KEY=your-pinecone-key

# Optional: for voice webhooks
VAPI_WEBHOOK_SECRET=your-secret
RETELL_WEBHOOK_SECRET=your-secret
```

> **Note:** The system works in degraded mode without OpenAI/Pinecone keys — agents will use fallback responses and mock data.

---

## 🧪 Running Tests

```bash
# Activate venv first
source .venv/bin/activate

# Run tests (requires Redis running)
pytest tests/ -v

# With coverage
pytest tests/ --cov=app --cov-report=html
```

---

## 📁 Project Structure

```
executive_ai/
├── app/
│   ├── main.py              # FastAPI app
│   ├── config.py            # Settings
│   ├── dependencies.py      # DI
│   ├── api/                 # Route handlers
│   ├── agents/              # AI agents
│   ├── graph/               # LangGraph state machine
│   ├── services/            # Redis, RAG, Cal.com
│   ├── models/              # Pydantic schemas + enums
│   ├── workers/             # Queue consumer
│   ├── db/                  # SQLAlchemy models
│   └── utils/               # Logging, metrics, security
├── tests/                   # pytest test suite
├── docker/                  # Dockerfile + docker-compose
├── nginx/                   # NGINX config
├── monitoring/              # Prometheus config
├── scripts/                 # Local dev scripts
└── .github/workflows/       # CI/CD
```

---

## 🔒 Security Notes

- Webhook signatures are validated via HMAC-SHA256 (bypassed if secret = "placeholder" in dev)
- JWT auth is used for dashboard; API keys for services
- All sensitive values are loaded from `.env` — never commit this file
- GDPR deletion script available at `scripts/gdpr_delete.py` (implement as needed)

---

## 🗺️ Roadmap

- [ ] Next.js owner dashboard (HITL approval UI)
- [ ] Outbound voice follow-up via Vapi
- [ ] CRM integration (HubSpot / Salesforce)
- [ ] Multi-executive / multi-tenant support
- [ ] Fine-tuned priority scoring model
- [ ] Mobile push notifications for HITL
