from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.config.logging_config import logger
from app.utils.exceptions import SanketikaException


def register_exception_handlers(app: FastAPI) -> None:
    """Registers centralized, consistent JSON exception handlers on the FastAPI app."""

    @app.exception_handler(SanketikaException)
    async def sanketika_exception_handler(request: Request, exc: SanketikaException):
        logger.warning(f"SanketikaException: {exc.status_code} - {exc.detail} on {request.url.path}")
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
        logger.warning(f"Validation error on {request.url.path}: {exc.errors()}")
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "success": False,
                "error": {
                    "code": status.HTTP_422_UNPROCESSABLE_ENTITY,
                    "message": "Input validation error occurred.",
                    "details": exc.errors(),
                    "path": request.url.path
                }
            }
        )

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.critical(f"Unhandled Internal Server Error on {request.url.path}: {exc}", exc_info=True)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "error": {
                    "code": status.HTTP_500_INTERNAL_SERVER_ERROR,
                    "message": "An internal server error occurred. Please contact the administrator.",
                    "path": request.url.path
                }
            }
        )
