from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.database import engine, Base
from app.models import budget as _budget_model  # noqa: F401 — registers Budget with Base.metadata
from app.routers import auth, accounts, transactions, demo, oauth, budgets
from app.config import get_settings

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(
    title="FinCore AI — Core API",
    version="1.0.0",
    description="Bank-grade personal finance platform — Core Service",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(oauth.router)
app.include_router(accounts.router)
app.include_router(transactions.router)
app.include_router(demo.router)
app.include_router(budgets.router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "core-api", "environment": settings.environment}
