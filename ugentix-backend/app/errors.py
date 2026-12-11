"""Consistent error body, as proposed in INTERFACES.md section 3: {error_code, message, details}."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status_code: int, error_code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.message = message
        self.details = details or {}


def not_found(message: str) -> ApiError:
    return ApiError(404, "not_found", message)


def _body(code: str, message: str, details: dict | None = None) -> dict:
    return {"error_code": code, "message": message, "details": details or {}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return JSONResponse(status_code=exc.status_code, content=_body(exc.error_code, exc.message, exc.details))

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        fields = {}
        for err in exc.errors():
            loc = ".".join(str(p) for p in err["loc"] if p not in ("body", "query", "path"))
            fields[loc or "request"] = str(err["msg"]).removeprefix("Value error, ")
        return JSONResponse(status_code=422, content=_body("validation_error", "The request data is not valid.", {"fields": fields}))

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception):  # pragma: no cover - safety net
        logging.getLogger("ugentix").exception("Unhandled error", exc_info=exc)
        return JSONResponse(status_code=500, content=_body("server_error", "Something went wrong on the server."))
