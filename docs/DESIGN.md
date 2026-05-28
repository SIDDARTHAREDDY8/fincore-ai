# FinCore AI — System Design

## What We're Building
A bank-grade personal finance intelligence platform. Plaid Sandbox connects real-looking bank accounts. Transactions flow through Kafka into a Java/Spring Boot ingestion service, get processed by Python AI services (LangGraph agents + RAG), and surface in a polished Next.js dashboard with chat-based financial advice.

## Architecture

```
[Browser]
    │
    ▼
[Nginx API Gateway]  :80
    ├── /           → Next.js Frontend     :3000
    ├── /api/       → Core API (FastAPI)   :8000
    ├── /ai/        → AI Service (FastAPI) :8001
    └── /ingest/    → Ingestion (Spring)   :8080
         │                   │
         └─────── Kafka ──────┘
                  topics:
                  txn.raw
                  txn.processed
                  ai.insights
                      │
         ┌────────────┼────────────┐
         ▼            ▼            ▼
    PostgreSQL     pgvector      Redis
```

## Services

| Service | Language | Responsibility |
|---|---|---|
| Core API | Python / FastAPI | Auth, users, accounts, analytics |
| AI Service | Python / FastAPI | LangGraph agents, RAG, Claude API |
| Ingestion Service | Java / Spring Boot | Plaid webhooks, normalize, publish to Kafka |
| Frontend | Next.js / TypeScript | Dashboard, chat, reports |
| Nginx | - | API Gateway, routing, SSL termination |

## Tech Stack

| Layer | Tech |
|---|---|
| Frontend | Next.js 14, React, TypeScript, Tailwind CSS |
| Core API | Python 3.11, FastAPI, SQLAlchemy, Alembic |
| AI Service | Python 3.11, FastAPI, LangGraph, LangChain, Claude API |
| Ingestion | Java 17, Spring Boot 3, Spring Kafka |
| Database | PostgreSQL 15 + pgvector extension |
| Cache | Redis 7 |
| Streaming | Apache Kafka |
| Auth | OAuth2 + JWT (python-jose) |
| Plaid | Plaid Python SDK (Sandbox) |
| Cloud | AWS ECS Fargate, RDS, ElastiCache, MSK, S3, ECR |
| IaC | Terraform |
| CI/CD | GitHub Actions + Docker |

## Decision Log

| Decision | Alternatives | Why |
|---|---|---|
| Approach 1: Core Microservices + Kafka | Full microservices, Modular monolith | Best complexity-to-signal ratio; extensible |
| Nginx as API Gateway | AWS ALB only | Local dev parity; single entry point |
| pgvector for RAG | Pinecone, Weaviate | Keeps stack in Postgres; no extra cost |
| Java for Ingestion only | Java everywhere | Hits enterprise JD keyword; keeps AI in Python |
| Plaid Sandbox | CSV uploads | Looks real; free for dev |

## Assumptions
1. Plaid Sandbox (no real bank connections)
2. Public GitHub repo with clean README
3. AWS deployment target
4. pgvector handles vector storage
5. Java Spring Boot service for ingestion only
