"""FastAPI 应用入口。"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat, websocket
from app.config import get_settings
from app.models.database import init_db

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 开发期放开；生产按域名收敛
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(websocket.router)


@app.get("/")
async def root() -> dict:
    """服务根路径：返回可用入口，避免直接访问时 404。"""
    return {
        "name": settings.app_name,
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
        "chat_api": "POST /api/chat",
        "websocket": "/ws/{session_id}",
        "frontend": "http://localhost:5173",
        "mode": "mock" if settings.use_mock_data else "real",
    }


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "env": settings.env,
        "mock_data": settings.use_mock_data,
        "llm_enabled": bool(settings.llm_api_key),
        "llm_provider": settings.llm_provider,
    }
