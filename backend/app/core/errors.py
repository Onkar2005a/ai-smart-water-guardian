from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


def error_payload(request: Request, code: str, message: str, details: list[dict] | None = None) -> dict:
    return {"error": {
        "code": code,
        "message": message,
        "request_id": getattr(request.state, "request_id", "unknown"),
        "details": details or [],
    }}


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, str) else "Request failed"
    code = detail.upper().replace(" ", "_") if detail else "HTTP_ERROR"
    status = exc.status_code
    return JSONResponse(status_code=status, content=error_payload(request, code, detail))


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    details = [{"field": ".".join(str(x) for x in e.get("loc", ())), "message": e.get("msg", "Invalid value")} for e in exc.errors()]
    return JSONResponse(status_code=422, content=error_payload(request, "VALIDATION_ERROR", "Request validation failed", details))


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content=error_payload(request, "INTERNAL_ERROR", "An unexpected error occurred"))
