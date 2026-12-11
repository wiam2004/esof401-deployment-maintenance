from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Response, status
from fastapi.responses import JSONResponse

from app import models
from app.database import check_database, init_db
from app.schemas import Assignment, AssignmentCreate, AssignmentUpdate


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="University Assignment Tracker",
    description="REST API for managing university assignments.",
    version="1.0.0",
    lifespan=lifespan,
)


def assignment_not_found(assignment_id: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Assignment {assignment_id} not found",
    )


@app.get("/health")
def health():
    if not check_database():
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unavailable", "database": "unreachable"},
        )
    return {"status": "ok", "database": "ok"}


@app.get("/assignments", response_model=list[Assignment])
def list_assignments():
    return models.list_assignments()


@app.post(
    "/assignments",
    response_model=Assignment,
    status_code=status.HTTP_201_CREATED,
)
def create_assignment(payload: AssignmentCreate):
    return models.create_assignment(payload.model_dump())


@app.patch("/assignments/{assignment_id}", response_model=Assignment)
def update_assignment(assignment_id: int, payload: AssignmentUpdate):
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided to update",
        )
    updated = models.update_assignment(assignment_id, changes)
    if updated is None:
        raise assignment_not_found(assignment_id)
    return updated


@app.delete(
    "/assignments/{assignment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_assignment(assignment_id: int):
    if not models.delete_assignment(assignment_id):
        raise assignment_not_found(assignment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
