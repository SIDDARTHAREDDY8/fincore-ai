# FinCore AI

**Bank-grade personal finance intelligence platform** — built with microservices, event-driven architecture, and AI-powered insights.

---

## Architecture

```
[Browser] → [Nginx API Gateway]
               ├── Core API (Python/FastAPI)      — Auth, accounts, analytics
               ├── AI Service (Python/LangGraph)  — RAG pipeline + agents
               └── Ingestion Service (Java/Spring) — Plaid + Kafka publishing

                     ↕ Apache Kafka ↕

          PostgreSQL + pgvector  |  Redis  |  Plaid Sandbox
```

## Tech Stack

| Layer | Technologies |
|---|---|
| **Frontend** | Next.js 14, React, TypeScript, Tailwind CSS, Recharts |
| **Core API** | Python 3.11, FastAPI, SQLAlchemy, Alembic, OAuth2/JWT |
| **AI Service** | LangGraph, LangChain, Claude API, OpenAI embeddings, RAG |
| **Ingestion** | Java 17, Spring Boot 3, Spring Kafka, Plaid SDK |
| **Database** | PostgreSQL 15 + pgvector extension |
| **Cache** | Redis 7 |
| **Streaming** | Apache Kafka |
| **Cloud** | AWS (ECS Fargate, RDS, ElastiCache, MSK, ECR, S3) |
| **IaC** | Terraform |
| **CI/CD** | GitHub Actions + Docker |

## Key Features

- **Plaid Sandbox** bank connection (real-looking OAuth flow)
- **LangGraph agents** — Financial Advisor Agent + Budget Monitor Agent
- **RAG pipeline** — transactions embedded with OpenAI, similarity search via pgvector
- **Real-time Kafka streaming** — transactions flow from Plaid → Kafka → embeddings
- **Bank-grade auth** — OAuth2 + JWT with refresh tokens, bcrypt passwords
- **Interactive AI chat** — ask questions about your spending, grounded in real data
- **Analytics dashboard** — spending by category, monthly trends, net savings

## Quick Start

### Prerequisites
- Docker + Docker Compose
- Plaid developer account (free sandbox)
- Anthropic API key
- OpenAI API key

### Setup

```bash
# Clone
git clone https://github.com/SIDDARTHAREDDY8/fincore-ai
cd fincore-ai

# Configure
cp .env.example .env
# Edit .env with your API keys

# Start everything
docker-compose up --build

# Access
# Frontend:    http://localhost
# Core API:    http://localhost/api/docs
# AI Service:  http://localhost/ai/docs
# Kafka UI:    http://localhost:8090
```

## Project Structure

```
fincore-ai/
├── services/
│   ├── core-api/          # Python/FastAPI — Auth, accounts, transactions
│   ├── ai-service/        # Python/FastAPI — LangGraph agents + RAG
│   └── ingestion-service/ # Java/Spring Boot — Plaid + Kafka
├── frontend/              # Next.js + TypeScript + Tailwind
├── nginx/                 # API Gateway config
├── terraform/             # AWS infrastructure as code
├── .github/workflows/     # CI/CD pipeline
└── docs/                  # Architecture + design docs
```

## AI Agents

### Financial Advisor Agent (LangGraph)
Multi-step graph: `retrieve_context → analyze_spending → generate_advice`
- Fetches relevant transactions via semantic similarity search (RAG)
- Analyzes spending patterns with Claude
- Generates personalized, grounded financial advice

### Budget Monitor Agent (LangGraph)
Graph: `check_thresholds → generate_report`
- Compares spending against configurable category budgets
- Classifies alerts by severity (medium/high)
- Generates actionable improvement reports

## Running Tests

```bash
# Core API
cd services/core-api && pytest tests/ -v

# AI Service
cd services/ai-service && pytest tests/ -v

# Ingestion Service
cd services/ingestion-service && mvn test

# Frontend
cd frontend && npm test
```

## Deployment

```bash
cd terraform
terraform init
terraform plan -var="db_password=your_password"
terraform apply
```

CI/CD automatically builds and pushes Docker images to ECR on every push to `main`.

---

Built with Claude Code · Showcases: LangGraph, RAG, FastAPI, Spring Boot, Kafka, pgvector, Next.js, Terraform, AWS
