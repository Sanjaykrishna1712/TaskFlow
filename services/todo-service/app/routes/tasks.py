from datetime import date
from math import ceil
from uuid import UUID

from flask import Blueprint, g, jsonify, request
from sqlalchemy import func, or_, select

from app.db import get_db
from app.models import Task
from app.services.auth import require_user

tasks_bp = Blueprint("tasks", __name__, url_prefix="/api/v1/tasks")
STATUSES = {"TODO", "IN_PROGRESS", "COMPLETED"}
PRIORITIES = {"LOW", "MEDIUM", "HIGH"}
SORT_FIELDS = {"created_at", "updated_at", "due_date", "title", "status", "priority"}
MUTABLE_FIELDS = {"title", "description", "status", "priority", "due_date"}


def error_response(status, code, message, details=None):
    return jsonify({"error": {"code": code, "message": message, "details": details or {}}}), status


def parse_body(allowed):
    if not request.is_json:
        return None, error_response(400, "MALFORMED_REQUEST", "Expected a JSON request body")
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return None, error_response(400, "MALFORMED_REQUEST", "Expected a JSON object")
    unknown = set(body) - allowed
    if unknown:
        return None, error_response(422, "VALIDATION_ERROR", "Invalid request", {"unknown_fields": "Unexpected field(s)"})
    return body, None


def parse_task_fields(body, partial=False):
    details = {}
    if not partial or "title" in body:
        title = body.get("title")
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 120:
            details["title"] = "Must contain 1 to 120 characters"
        else:
            body["title"] = title.strip()
    if "description" in body and body["description"] is not None and not isinstance(body["description"], str):
        details["description"] = "Must be a string or null"
    if "status" in body and (not isinstance(body["status"], str) or body["status"] not in STATUSES):
        details["status"] = "Must be TODO, IN_PROGRESS, or COMPLETED"
    if "priority" in body and (not isinstance(body["priority"], str) or body["priority"] not in PRIORITIES):
        details["priority"] = "Must be LOW, MEDIUM, or HIGH"
    if "due_date" in body and body["due_date"] is not None:
        try:
            if not isinstance(body["due_date"], str):
                raise ValueError
            body["due_date"] = date.fromisoformat(body["due_date"])
        except ValueError:
            details["due_date"] = "Must be a valid YYYY-MM-DD date or null"
    return details


def parse_task_id(raw):
    try:
        return UUID(raw)
    except (ValueError, TypeError, AttributeError):
        return None


def serialize_task(task):
    return {
        "id": str(task.id), "user_id": str(task.user_id), "title": task.title,
        "description": task.description, "status": task.status, "priority": task.priority,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "created_at": task.created_at.isoformat().replace("+00:00", "Z"),
        "updated_at": task.updated_at.isoformat().replace("+00:00", "Z"),
    }


@tasks_bp.post("")
@require_user
def create_task():
    body, error = parse_body(MUTABLE_FIELDS)
    if error:
        return error
    details = parse_task_fields(body)
    if details:
        return error_response(422, "VALIDATION_ERROR", "Invalid request", details)
    task = Task(
        user_id=g.user_id,
        title=body["title"],
        description=body.get("description"),
        status=body.get("status", "TODO"),
        priority=body.get("priority", "MEDIUM"),
        due_date=body.get("due_date"),
    )
    db = get_db()
    db.add(task)
    db.commit()
    return jsonify(serialize_task(task)), 201


@tasks_bp.get("")
@require_user
def list_tasks():
    db = get_db()
    params = request.args
    details = {}
    status = params.get("status")
    priority = params.get("priority")
    if status and status not in STATUSES:
        details["status"] = "Unsupported status"
    if priority and priority not in PRIORITIES:
        details["priority"] = "Unsupported priority"
    q = params.get("q", "").strip()
    if len(q) > 120:
        details["q"] = "Must be at most 120 characters"
    due_after = due_before = None
    for name in ("due_after", "due_before"):
        raw = params.get(name)
        if raw:
            try:
                parsed = date.fromisoformat(raw)
                if name == "due_after":
                    due_after = parsed
                else:
                    due_before = parsed
            except ValueError:
                details[name] = "Must be a valid YYYY-MM-DD date"
    page = parse_integer(params.get("page", "1"), "page", 1, None, details)
    limit = parse_integer(params.get("limit", "20"), "limit", 1, 100, details)
    sort = params.get("sort", "created_at")
    order = params.get("order", "desc")
    if sort not in SORT_FIELDS:
        details["sort"] = "Unsupported sort field"
    if order not in {"asc", "desc"}:
        details["order"] = "Must be asc or desc"
    if due_after and due_before and due_after > due_before:
        details["due_after"] = "Must be on or before due_before"
    if details:
        return error_response(422, "VALIDATION_ERROR", "Invalid query parameters", details)

    conditions = [Task.user_id == g.user_id]
    if status:
        conditions.append(Task.status == status)
    if priority:
        conditions.append(Task.priority == priority)
    if q:
        pattern = f"%{q}%"
        conditions.append(or_(Task.title.ilike(pattern), Task.description.ilike(pattern)))
    if due_after:
        conditions.append(Task.due_date >= due_after)
    if due_before:
        conditions.append(Task.due_date <= due_before)

    where = conditions
    total = db.scalar(select(func.count()).select_from(Task).where(*where)) or 0
    sort_column = getattr(Task, sort)
    sort_expr = sort_column.asc() if order == "asc" else sort_column.desc()
    items = db.scalars(
        select(Task).where(*where).order_by(sort_expr, Task.id.asc()).offset((page - 1) * limit).limit(limit)
    ).all()
    return jsonify({
        "items": [serialize_task(task) for task in items],
        "pagination": {"page": page, "limit": limit, "total_items": total, "total_pages": ceil(total / limit) if total else 0},
    }), 200


def parse_integer(raw, name, minimum, maximum, details):
    try:
        value = int(raw)
        if str(value) != raw or value < minimum or (maximum is not None and value > maximum):
            raise ValueError
        return value
    except (ValueError, TypeError):
        details[name] = f"Must be an integer >= {minimum}" + (f" and <= {maximum}" if maximum else "")
        return minimum


def get_owned_task(raw_id):
    task_id = parse_task_id(raw_id)
    if task_id is None:
        return None, error_response(422, "VALIDATION_ERROR", "Invalid task ID", {"task_id": "Must be a UUID"})
    task = get_db().scalar(select(Task).where(Task.id == task_id, Task.user_id == g.user_id))
    if task is None:
        return None, error_response(404, "TASK_NOT_FOUND", "Task not found")
    return task, None


@tasks_bp.get("/<task_id>")
@require_user
def get_task(task_id):
    task, error = get_owned_task(task_id)
    if error:
        return error
    return jsonify(serialize_task(task)), 200


@tasks_bp.patch("/<task_id>")
@require_user
def update_task(task_id):
    task, error = get_owned_task(task_id)
    if error:
        return error
    body, error = parse_body(MUTABLE_FIELDS)
    if error:
        return error
    if not body:
        return error_response(422, "VALIDATION_ERROR", "At least one field is required", {"body": "Provide a mutable field"})
    details = parse_task_fields(body, partial=True)
    if details:
        return error_response(422, "VALIDATION_ERROR", "Invalid request", details)
    for key, value in body.items():
        setattr(task, key, value)
    db = get_db()
    db.commit()
    db.refresh(task)
    return jsonify(serialize_task(task)), 200


@tasks_bp.delete("/<task_id>")
@require_user
def delete_task(task_id):
    task, error = get_owned_task(task_id)
    if error:
        return error
    db = get_db()
    db.delete(task)
    db.commit()
    return "", 204
