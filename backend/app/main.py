import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, OperationalError
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from app.api import api_router
from app.api.auth import router as auth_router
from app.api.sign_recognition import router as sign_router
from app.api.speech import router as speech_router
from app.api.ai_assistant import router as ai_assistant_router
from app.api.videos import router as videos_router
from app.core.config import enforce_security, settings
from app.core.exceptions import AppException
from app.core.logging import logger
from app.database.base import Base
from app.database.session import check_db_connection, engine
import app.models  # Registers all 6 SQLAlchemy models with Base.metadata


# =====================================================================
# Request Logging Middleware
# =====================================================================
class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        start_time = time.time()
        client_ip = request.client.host if request.client else "unknown"
        method = request.method
        path = request.url.path

        try:
            response = await call_next(request)
            duration_ms = (time.time() - start_time) * 1000
            logger.info(f"{client_ip} | {method} {path} | Status: {response.status_code} | {duration_ms:.2f}ms")
            response.headers["X-Process-Time-Ms"] = f"{duration_ms:.2f}"
            return response
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            logger.error(f"{client_ip} | {method} {path} | Error after {duration_ms:.2f}ms: {e}")
            raise e


# =====================================================================
# Application Lifespan (Startup & Shutdown)
# =====================================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Starting {settings.APP_NAME} [{settings.APP_ENV}]...")
    for finding in enforce_security(settings):
        logger.warning(f"SECURITY: {finding}")
    # Verify MySQL connection & initialize tables
    if check_db_connection():
        try:
            Base.metadata.create_all(bind=engine)
            logger.info("Database tables verified and initialized successfully.")
        except Exception as e:
            logger.error(f"Error initializing database tables: {e}")
    else:
        logger.warning("Could not connect to MySQL database. Verify credentials in .env.")
    yield
    logger.info(f"Shutting down {settings.APP_NAME} gracefully.")


# =====================================================================
# FastAPI Application Initialization
# =====================================================================
app = FastAPI(
    title=settings.APP_NAME,
    description="Clean, production-ready backend foundation for Sanketika AI Accessibility Platform.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    lifespan=lifespan
)

# 1. CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 2. Request Logging Middleware
app.add_middleware(RequestLoggingMiddleware)


# =====================================================================
# Centralized Exception Handlers
# =====================================================================
@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    logger.warning(f"AppException: {exc.status_code} - {exc.detail} on {request.url.path}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {
                "code": exc.status_code,
                "message": exc.detail,
                "path": request.url.path
            }
        },
        headers=exc.headers
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    safe_errors = jsonable_encoder(exc.errors())
    logger.warning(f"Validation error on {request.url.path}: {safe_errors}")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "success": False,
            "error": {
                "code": status.HTTP_422_UNPROCESSABLE_ENTITY,
                "message": "Input validation error occurred.",
                "details": safe_errors,
                "path": request.url.path
            }
        }
    )


@app.exception_handler(OperationalError)
@app.exception_handler(DBAPIError)
async def database_unavailable_handler(request: Request, exc: Exception):
    """Database unreachable / connection dropped: say so honestly (503, nothing was saved) instead of a generic 500. No connection details are returned."""
    logger.error(f"Database unavailable on {request.url.path}: {type(exc).__name__}")
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "success": False,
            "error": {
                "code": status.HTTP_503_SERVICE_UNAVAILABLE,
                "message": "The database is temporarily unreachable, so nothing was saved. Please try again in a moment.",
                "path": request.url.path
            }
        }
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.critical(f"Unhandled error on {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "error": {
                "code": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "message": "An internal server error occurred.",
                "path": request.url.path
            }
        }
    )


# =====================================================================
# Route Registration
# =====================================================================
app.include_router(api_router, prefix=settings.API_V1_PREFIX)
# Direct /api/auth mount to support /api/auth/* endpoints alongside /api/v1/auth/*
app.include_router(auth_router, prefix="/api")
# Direct mount to support POST /predict-sign and /sign-recognition/* at root and /api
app.include_router(sign_router)
app.include_router(sign_router, prefix="/api")
# Direct mount to support POST /speech-to-text and /speech/* at root and /api
app.include_router(speech_router)
app.include_router(speech_router, prefix="/api")
# Direct mount to support POST /api/ai-assistant/* endpoints
app.include_router(ai_assistant_router, prefix="/api")
# Direct mount to support /api/videos/* endpoints
app.include_router(videos_router, prefix="/api")


@app.get("/", tags=["System"])
def root():
    return {
        "service": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "version": "1.0.0",
        "documentation": "/docs",
        "api_prefix": settings.API_V1_PREFIX
    }


@app.get("/health", tags=["System"])
def health_check():
    is_healthy = check_db_connection()
    return {
        "status": "healthy" if is_healthy else "degraded",
        "database_connected": is_healthy,
        "database_dialect": engine.dialect.name
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=settings.DEBUG)
