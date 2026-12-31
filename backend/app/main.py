import logging
import os
import threading
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.v1.router import api_router
from app.repositories.postgresql.connection import init_postgres_pool, close_postgres_pool, check_postgres_health
from app.repositories.mongodb.connection import close_mongo_client, check_mongo_health
from app.services.ocr.ocr_engine import ocr_engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: attempt to initialize database pool and pre-warm PaddleOCR in background
    logger.info("Initializing backend application resources...")
    init_postgres_pool()
    if os.getenv("DISABLE_OCR_WARMUP", "false").lower() not in ("true", "1", "yes"):
        threading.Thread(target=ocr_engine.warm_up, name="ocr-warmup", daemon=True).start()
    yield
    # Shutdown: gracefully close pools
    logger.info("Shutting down backend application resources...")
    close_postgres_pool()
    close_mongo_client()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Backend API for AI-Powered Document Intelligence for MSMEs. Integrates PostgreSQL and MongoDB.",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Configure CORS strictly for frontend origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Include v1 API routes
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/health", tags=["Health"])
def health_check():
    """Health check endpoint displaying system and database status."""
    pg_ok = check_postgres_health()
    mongo_ok = check_mongo_health()
    return {
        "status": "healthy" if (pg_ok and mongo_ok) else "degraded",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "databases": {
            "postgresql": "connected" if pg_ok else "unreachable",
            "mongodb": "connected" if mongo_ok else "unreachable"
        }
    }


@app.get("/", tags=["Root"])
def root():
    return {
        "message": f"Welcome to {settings.APP_NAME} API",
        "version": settings.APP_VERSION,
        "docs_url": "/docs"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.DEBUG
    )
