from datetime import datetime, timezone

from app.database import get_connection

UPDATABLE_FIELDS = ("title", "course", "description", "due_date", "status")


def _to_dict(row) -> dict:
    return dict(row) if row else None


def list_assignments() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM assignments ORDER BY due_date, id"
        ).fetchall()
    return [dict(row) for row in rows]


def get_assignment(assignment_id: int) -> dict | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM assignments WHERE id = ?", (assignment_id,)
        ).fetchone()
    return _to_dict(row)


def create_assignment(data: dict) -> dict:
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO assignments (title, course, description, due_date, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                data["title"],
                data["course"],
                data["description"],
                data["due_date"].isoformat(),
                data["status"].value,
                created_at,
            ),
        )
        new_id = cursor.lastrowid
    return get_assignment(new_id)


def update_assignment(assignment_id: int, changes: dict) -> dict | None:
    fields = [field for field in UPDATABLE_FIELDS if field in changes]
    values = []
    for field in fields:
        value = changes[field]
        if field == "due_date":
            value = value.isoformat()
        elif field == "status":
            value = value.value
        values.append(value)
    set_clause = ", ".join(f"{field} = ?" for field in fields)
    with get_connection() as connection:
        cursor = connection.execute(
            f"UPDATE assignments SET {set_clause} WHERE id = ?",
            (*values, assignment_id),
        )
        if cursor.rowcount == 0:
            return None
    return get_assignment(assignment_id)


def delete_assignment(assignment_id: int) -> bool:
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM assignments WHERE id = ?", (assignment_id,)
        )
    return cursor.rowcount > 0
