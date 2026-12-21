from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1.routes import private, public
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.db.session import engine

app = FastAPI(title="Doxa Recruitment System API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origins,
                   allow_methods=["*"], allow_headers=["Authorization", "Content-Type"])
register_error_handlers(app)
app.include_router(public)
app.include_router(private)


@app.get("/health", tags=["system"])
async def health():
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ok"}
