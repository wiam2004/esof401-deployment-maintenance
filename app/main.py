import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.routing import Match

from app import models
from app.database import check_database, init_db
from app.logging_config import setup_logging
from app.metrics import record_request
from app.schemas import Assignment, AssignmentCreate, AssignmentUpdate

setup_logging()
logger = logging.getLogger("assignment_tracker")

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logger.info("Application started", extra={"event": "startup"})
    yield
    logger.info("Application stopped", extra={"event": "shutdown"})


app = FastAPI(
    title="University Assignment Tracker",
    description="REST API for managing university assignments.",
    version="1.0.0",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def get_route_path(request: Request) -> str:
    partial_match = None
    for route in request.app.router.routes:
        match, _ = route.matches(request.scope)
        if match == Match.FULL:
            return route.path
        if match == Match.PARTIAL and partial_match is None:
            partial_match = route.path
    return partial_match or "unmatched"


@app.middleware("http")
async def observe_requests(request: Request, call_next):
    route_path = get_route_path(request)
    if route_path == "/metrics":
        return await call_next(request)

    start_time = time.perf_counter()
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        duration_seconds = time.perf_counter() - start_time
        record_request(request.method, route_path, status_code, duration_seconds)
        logger.info(
            "Request completed",
            extra={
                "event": "request_completed",
                "method": request.method,
                "path": request.url.path,
                "status_code": status_code,
                "duration_ms": round(duration_seconds * 1000, 2),
            },
        )


@app.get("/", include_in_schema=False)
def web_page():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    invalid_fields = [".".join(str(part) for part in error["loc"]) for error in exc.errors()]
    logger.warning(
        "Invalid request data",
        extra={
            "event": "validation_failed",
            "method": request.method,
            "path": request.url.path,
            "invalid_fields": invalid_fields,
        },
    )
    return await request_validation_exception_handler(request, exc)


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception):
    logger.error(
        "Unexpected server error",
        exc_info=exc,
        extra={
            "event": "unhandled_exception",
            "method": request.method,
            "path": request.url.path,
        },
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )


def assignment_not_found(assignment_id: int) -> HTTPException:
    logger.warning(
        "Assignment not found",
        extra={"event": "assignment_not_found", "assignment_id": assignment_id},
    )
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Assignment {assignment_id} not found",
    )


@app.get("/health")
def health():
    if not check_database():
        logger.error("Health check failed", extra={"event": "health_check_failed"})
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unavailable", "database": "unreachable"},
        )
    return {"status": "ok", "database": "ok"}


@app.get("/assignments", response_model=list[Assignment])
def list_assignments():
    assignments = models.list_assignments()
    logger.info(
        "Assignments listed",
        extra={"event": "assignments_listed", "count": len(assignments)},
    )
    return assignments


@app.post(
    "/assignments",
    response_model=Assignment,
    status_code=status.HTTP_201_CREATED,
)
def create_assignment(payload: AssignmentCreate):
    assignment = models.create_assignment(payload.model_dump())
    logger.info(
        "Assignment created",
        extra={"event": "assignment_created", "assignment_id": assignment["id"]},
    )
    return assignment


@app.patch("/assignments/{assignment_id}", response_model=Assignment)
def update_assignment(assignment_id: int, payload: AssignmentUpdate):
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        logger.warning(
            "Update request without fields",
            extra={"event": "empty_update", "assignment_id": assignment_id},
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided to update",
        )
    updated = models.update_assignment(assignment_id, changes)
    if updated is None:
        raise assignment_not_found(assignment_id)
    logger.info(
        "Assignment updated",
        extra={
            "event": "assignment_updated",
            "assignment_id": assignment_id,
            "updated_fields": sorted(changes),
        },
    )
    return updated


@app.delete(
    "/assignments/{assignment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_assignment(assignment_id: int):
    if not models.delete_assignment(assignment_id):
        raise assignment_not_found(assignment_id)
    logger.info(
        "Assignment deleted",
        extra={"event": "assignment_deleted", "assignment_id": assignment_id},
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
