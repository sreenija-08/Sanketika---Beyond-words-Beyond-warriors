from datetime import datetime
from typing import Any, Dict


def format_datetime(dt: datetime) -> str:
    """Formats datetime to standard ISO 8601 string."""
    return dt.isoformat() if dt else ""


def build_response(success: bool, message: str, data: Any = None) -> Dict[str, Any]:
    """Builds a standardized API JSON response."""
    response = {
        "success": success,
        "message": message
    }
    if data is not None:
        response["data"] = data
    return response
