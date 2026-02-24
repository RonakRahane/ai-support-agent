# AI Support Agent - Monorepo

A production-grade AI customer support agent built with TurboRepo, FastAPI, and Next.js.

## 🏗️ Architecture

```
ai-support-agent/
├── apps/
│   ├── api/          # FastAPI backend (Python/uv)
│   ├── web/          # Next.js frontend
│   └── docs/         # Documentation site
└── packages/
    ├── ui/           # Shared React components
    ├── eslint-config/
    └── typescript-config/
```

## ✨ Features

- **Confidence-Aware Answering** - Only answers when confident, otherwise clarifies or escalates
- **Source-Grounded Responses** - Every answer cites its sources
- **Intelligent Triage** - Routes queries to the right handler
- **Human Escalation** - Smooth handoff with rich context
- **Decision Tracing** - Full audit trail for every decision
- **Learning Loop** - Improves from human corrections
- **Memory System** - Remembers context across conversation

## 🚀 Getting Started

### Prerequisites

- Node.js >= 18
- pnpm >= 9.0
- Python >= 3.11
- uv (Python package manager)

### Installation

```bash
# Install Node dependencies
pnpm install

# Install Python dependencies
cd apps/api
uv sync
```

### Development

```bash
# Run all services
pnpm dev

# Or run individually
pnpm dev --filter=web      # Frontend only
pnpm dev --filter=api      # Backend only (via turbo)

# For Python backend directly
cd apps/api
uv run uvicorn main:app --reload --port 8000
```

### Environment Setup

```bash
# Copy environment template
cp apps/api/.env.example apps/api/.env

# Edit with your API keys
```

## 📚 API Documentation

When running in development, API docs are available at:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Key Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/api/v1/chat` | POST | Send a message |
| `/api/v1/admin/analytics` | GET | Get metrics |
| `/api/v1/admin/escalations` | GET | View escalation queue |

## 🧪 Testing

```bash
# Python tests
cd apps/api
uv run pytest

# With coverage
uv run pytest --cov
```

## 🔧 Configuration

See `apps/api/.env.example` for all available configuration options:

- `OPENAI_API_KEY` - OpenAI API key
- `DATABASE_URL` - PostgreSQL connection string
- `REDIS_URL` - Redis connection string
- `CONFIDENCE_HIGH_THRESHOLD` - Threshold for direct answers (default: 0.8)

## 📦 Tech Stack

**Backend:**
- FastAPI - Web framework
- LangGraph - Agent workflow
- LangChain - LLM integration
- PostgreSQL - Database
- Redis - Caching
- SQLAlchemy - ORM

**Frontend:**
- Next.js 16
- React 19
- TypeScript

**Infrastructure:**
- TurboRepo - Monorepo management
- pnpm - Node package manager
- uv - Python package manager
- Docker - Containerization

## 📄 License

MIT
