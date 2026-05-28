# FinCore AI

A personal finance platform built as a microservices system. Three backend services talk over Kafka, a LangGraph agent pipeline answers questions about your spending using RAG against your own transaction history, and the frontend makes the AI internals visible — execution trace per node, retrieved documents with similarity scores, live budget tracking.

Built to be honest about what it is: a portfolio project that uses production-grade patterns throughout.

---

## What it does

- Connect a bank account via Plaid (sandbox) — transactions flow through Kafka into PostgreSQL
- Transactions are embedded with OpenAI `text-embedding-3-small` and stored in pgvector
- Ask the AI advisor questions in plain English — it retrieves semantically relevant transactions, analyzes patterns with Claude, and returns grounded advice
- Every AI response shows the LangGraph execution trace (per-node wall-clock timing) and the exact documents retrieved
- Set monthly budget limits per spending category — persisted to your user profile, used by the Budget Monitor Agent to flag overruns

---

## Architecture

```
Browser
  └── Nginx (port 80) ── resolver 127.0.0.11, dynamic DNS re-resolution
        ├── /api/*    →  Core API       :8000   FastAPI / Python
        ├── /ai/*     →  AI Service     :8001   FastAPI / Python / LangGraph
        └── /ingest/* →  Ingestion Svc  :8080   Spring Boot / Java

Event backbone
  Plaid Sandbox → Ingestion Service → Kafka (txn.processed) → AI Service consumer
                                                             → OpenAI embed → pgvector

Storage
  PostgreSQL 15 + pgvector   (users, accounts, transactions, transaction_embeddings, budgets)
  Redis 7                    (session cache)
```

The LangGraph query pipeline per request:

```
retrieve_context  →  analyze_spending  →  generate_advice  →  END
   (pgvector or       (Claude: pattern     (Claude: advice
    FTS fallback)      analysis)            generation)

Each node appends timing to execution_trace[] → returned in API response → displayed in UI
```

---

## Services

### Core API — `services/core-api` (Python / FastAPI)

| Endpoint | Description |
|---|---|
| `POST /auth/register` | Register with email + bcrypt password |
| `POST /auth/login` | JWT access + refresh token pair |
| `GET /auth/me` | Current user from Bearer token |
| `GET /auth/google/login` | Google OAuth redirect |
| `GET /accounts` | Linked bank accounts |
| `POST /accounts/plaid/link-token` | Plaid Link flow |
| `GET /transactions` | Paginated, filterable transaction list |
| `GET /transactions/analytics/monthly` | Spending by category with percentages |
| `GET /budgets` | User's monthly limits (defaults on first call) |
| `PUT /budgets` | Upsert category limits to PostgreSQL |
| `POST /demo/seed` | Seed 128 realistic transactions for demo |

### AI Service — `services/ai-service` (Python / FastAPI / LangGraph)

| Endpoint | Description |
|---|---|
| `POST /chat` | Run the 3-node LangGraph advisor graph, returns answer + trace + retrieved docs |
| `POST /insights/budget-report` | Run the Budget Monitor Agent with user-supplied limits |
| `POST /embeddings/backfill` | Embed all un-embedded transactions via OpenAI |
| `GET /embeddings/status` | Embedding coverage stats, current RAG mode |

**RAG retrieval strategy:**
1. Vector search via pgvector (`<=>` cosine distance) when embeddings exist
2. PostgreSQL full-text search (`ts_rank + plainto_tsquery`) as automatic fallback
3. Result metadata (`method: "vector" | "fulltext"`) returned to the frontend and shown under every message

### Ingestion Service — `services/ingestion-service` (Java 17 / Spring Boot 3)

| Endpoint | Description |
|---|---|
| `POST /sync/transactions` | Fetch from Plaid, normalize categories, publish to Kafka `txn.processed` |
| `GET /sync/health` | Health check |

Kafka producer uses transaction ID as the partition key for ordered per-account delivery.

---

## Tech Stack

| Layer | Choice | Why |
|---|---|---|
| API gateway | Nginx with `resolver 127.0.0.11 valid=10s` | Dynamic DNS re-resolution — container restarts don't cause 502s |
| Core API | FastAPI + SQLAlchemy async | Async-native, Pydantic validation, clean DI |
| AI pipeline | LangGraph `StateGraph` | Explicit node graph, per-node state, testable in isolation |
| LLM | Claude claude-sonnet-4-5 | Best instruction-following for financial reasoning |
| Embeddings | OpenAI `text-embedding-3-small` (1536d) | Cost-efficient, high quality for semantic search |
| Vector DB | pgvector on PostgreSQL | No separate vector DB to operate; FTS fallback in same DB |
| Streaming | Apache Kafka | Decouples Plaid ingestion from embedding pipeline |
| Ingestion | Spring Boot 3 + Spring Kafka | Standard Java for enterprise-grade message processing |
| Frontend | Next.js 14 App Router + TypeScript | Server components, type-safe API layer |
| Auth | bcrypt + JWT (access + refresh) + Google OAuth | Standard; Google OAuth users get sentinel hash, password login blocked |
| IaC | Terraform | ECS Fargate, RDS, ElastiCache, MSK, ECR |

---

## Running Locally

### Prerequisites

- Docker Desktop
- Anthropic API key (Claude)
- OpenAI API key (embeddings)
- Plaid developer account (free sandbox at [dashboard.plaid.com](https://dashboard.plaid.com))
- Google OAuth credentials (optional — only needed for Google login)

### Setup

```bash
git clone https://github.com/siddarthareddychinthala/fincore-ai
cd fincore-ai

cp .env.example .env
# Fill in your API keys in .env

docker compose up --build
```

Open http://localhost — register an account, then seed demo data:

```bash
curl -X POST http://localhost/api/demo/seed \
  -H "Authorization: Bearer <your_token>"
```

Or click **Load Demo Data** in the dashboard.

### Activate vector RAG

The demo seeder writes directly to Postgres, bypassing Kafka (so embeddings aren't created automatically). To enable pgvector semantic search, click **Backfill Embeddings** on the Advisor page, or:

```bash
curl -X POST "http://localhost/ai/embeddings/backfill?user_id=<your_user_id>" \
  -H "Authorization: Bearer <your_token>"
```

This calls OpenAI for each transaction and stores 1536-dimension vectors. The AI advisor switches from FTS fallback to vector search automatically.

### Access

| Service | URL |
|---|---|
| Frontend | http://localhost |
| Core API docs | http://localhost/api/docs |
| AI Service docs | http://localhost/ai/docs |
| Kafka UI | http://localhost:8090 |

---

## Test Suite

67 tests across all three services. All pass.

```bash
# Core API — unit + integration (requires Docker stack running)
docker compose exec core-api python -m pytest tests/ -v
# 32 tests: auth, JWT, bcrypt, registration, login, transactions, analytics

# AI Service — unit only (no network)
docker compose exec ai-service python -m pytest tests/ -v
# 16 tests: LangGraph graph structure, node timing, RAG fallback, embeddings

# Ingestion Service
docker run --rm -v $(pwd)/services/ingestion-service:/app -w /app \
  maven:3.9-eclipse-temurin-17 mvn test -q
# 19 tests: @WebMvcTest controller slice, Kafka producer, Plaid category normalization
```

**Notable test decisions:**

- `NullPool` on the test database engine — prevents asyncpg "another operation is in progress" errors when tests share an app-level connection pool
- `async def client()` fixture with `yield` — fresh `AsyncClient` per test, no connection reuse across tests
- `@WebMvcTest` slice tests for Spring Boot — loads only the web layer, no Kafka or DB wired up
- Google OAuth sentinel test — `verify_password("anything", "GOOGLE_OAUTH_NO_PASSWORD")` must return `False`, not raise. Caught a real production crash path.

---

## Notable Engineering Decisions

**Why LangGraph over a single LLM call?**
The 3-node graph (retrieve → analyze → generate) makes each step independently observable and testable. The execution trace returned in the API response is the same state the graph actually ran — not reconstructed after the fact.

**Why pgvector instead of Pinecone/Weaviate?**
One less service to operate. The FTS fallback (PostgreSQL `ts_rank`) means the RAG pipeline works on day one even without embeddings, and the same database handles both. The `method` field in each retrieved document tells the frontend (and you) which path ran.

**Why keep hardcoded budget defaults at all?**
New users need sensible starting values without a configuration step. `GET /budgets` returns system defaults for any category the user hasn't configured yet. `PUT /budgets` persists their changes. The agent always uses what's in the database — the hardcoded constants in `budget_monitor.py` are only a fallback for tests that don't supply budgets.

**Why `resolver 127.0.0.11` in nginx?**
nginx's `upstream {}` blocks resolve container names to IPs at startup and cache them. When a container restarts it gets a new IP — the old one is gone and nginx returns 502. Using `set $backend` with a variable forces nginx to go through Docker's DNS on every request.

---

## Project Structure

```
fincore-ai/
├── services/
│   ├── core-api/
│   │   ├── app/
│   │   │   ├── models/          # SQLAlchemy: User, Account, Transaction, Budget
│   │   │   ├── routers/         # auth, accounts, transactions, budgets, demo, oauth
│   │   │   ├── services/        # auth_service (bcrypt, JWT), demo_seeder, plaid_service
│   │   │   └── middleware/      # JWT bearer auth dependency
│   │   └── tests/               # 32 tests (unit + integration)
│   ├── ai-service/
│   │   ├── app/
│   │   │   ├── agents/          # financial_advisor.py (LangGraph), budget_monitor.py
│   │   │   ├── rag/             # embeddings.py — OpenAI + pgvector + FTS fallback
│   │   │   └── routers/         # chat, insights, embeddings
│   │   └── tests/               # 16 tests (unit, all mocked)
│   └── ingestion-service/
│       └── src/
│           ├── main/java/       # SyncController, PlaidSyncService, TransactionProducer
│           └── test/java/       # 19 tests (@WebMvcTest, Mockito, AssertJ)
├── frontend/
│   └── src/
│       ├── app/
│       │   ├── (auth)/          # login, register
│       │   └── (dashboard)/     # dashboard, advisor, transactions, accounts
│       ├── components/
│       │   ├── chat/            # AiChat — pipeline trace + RAG context panels
│       │   ├── dashboard/       # StatCard
│       │   └── layout/          # Sidebar
│       └── lib/
│           ├── api.ts           # axios clients: authApi, accountsApi, budgetsApi, aiChatApi
│           └── utils.ts         # formatCurrency, formatCategory, getCategoryColor
├── nginx/
│   └── nginx.conf               # Dynamic DNS resolver, rewrite-based prefix stripping
├── terraform/                   # ECS Fargate, RDS, ElastiCache, MSK, ECR, ALB
└── docker-compose.yml
```

---

## Environment Variables

Copy `.env.example` to `.env` and fill in:

| Variable | Description |
|---|---|
| `POSTGRES_PASSWORD` | Database password |
| `JWT_SECRET` | Random 32-byte hex string |
| `ANTHROPIC_API_KEY` | From console.anthropic.com |
| `OPENAI_API_KEY` | For `text-embedding-3-small` |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Google OAuth (optional) |
| `PLAID_CLIENT_ID` / `PLAID_SECRET` | Plaid sandbox credentials |

`REDIS_URL` and `KAFKA_BOOTSTRAP_SERVERS` default to the Docker Compose service names and don't need to be set for local development.

---

Built by [Siddartha Reddy Chinthala](https://github.com/siddarthareddychinthala)
