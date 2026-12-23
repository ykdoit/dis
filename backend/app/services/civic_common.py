"""科普系统路由共用辅助：分页、排序、幂等、序列化。"""
from datetime import timedelta
from hashlib import sha256
import json
from typing import Any, Dict, Iterable, Optional, Tuple

from sqlalchemy.orm import Query
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.core.utils import utcnow
from app.models.civic import IdempotencyRecord

IDEMPOTENCY_TTL_HOURS = 24


def get_or_404(db: Session, model, obj_id: Any, label: str = "资源"):
    obj = db.get(model, obj_id)
    if obj is None:
        raise NotFoundError(f"{label}不存在")
    return obj


def apply_updates(obj: Any, payload: Any, fields: Optional[Iterable[str]] = None) -> None:
    allowed = set(fields) if fields is not None else None
    for key, value in payload.model_dump(exclude_unset=True).items():
        if allowed is not None and key not in allowed:
            continue
        setattr(obj, key, value)


def paginate(query: Query, page: int, page_size: int) -> Tuple[list, int]:
    total = query.order_by(None).count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    return items, total


def apply_sort(query: Query, sort: Optional[str], allowed: Dict[str, Any], default: Any) -> Query:
    if not sort:
        return query.order_by(default)
    raw = sort.strip()
    direction = "asc"
    if raw.startswith("-"):
        direction = "desc"
        raw = raw[1:]
    elif raw.startswith("+"):
        raw = raw[1:]
    column = allowed.get(raw)
    if column is None:
        raise BadRequestError(f"不支持的排序字段：{raw}", "VALIDATION_ERROR")
    return query.order_by(column.desc() if direction == "desc" else column.asc())


def effective_time_filter(column, now=None):
    now = now or utcnow()
    return (column.is_(None)) | (column <= now)


def _request_hash(user_id: Optional[int], payload: Any) -> str:
    canonical = json.dumps(
        {"user_id": user_id, "payload": payload},
        sort_keys=True,
        ensure_ascii=False,
        default=str,
        separators=(",", ":"),
    )
    return sha256(canonical.encode("utf-8")).hexdigest()


def check_idempotency(
    db: Session,
    scope: str,
    key: Optional[str],
    payload: Any,
    user_id: Optional[int],
) -> Tuple[Optional[Any], str, str]:
    if not key or not key.strip():
        raise BadRequestError("缺少 Idempotency-Key 请求头", "IDEMPOTENCY_KEY_REQUIRED")
    normalized = key.strip()
    if len(normalized) > 128:
        raise BadRequestError("Idempotency-Key 过长", "VALIDATION_ERROR")
    request_hash = _request_hash(user_id, payload)
    record = (
        db.query(IdempotencyRecord)
        .filter(IdempotencyRecord.scope == scope, IdempotencyRecord.key == normalized)
        .first()
    )
    if record is not None:
        if record.expires_at <= utcnow():
            db.delete(record)
            db.flush()
        else:
            if record.request_hash != request_hash:
                raise ConflictError("Idempotency-Key 已被不同请求使用", "IDEMPOTENCY_CONFLICT")
            body = record.response_body or {}
            return body.get("data"), request_hash, normalized
    return None, request_hash, normalized


def save_idempotency(
    db: Session,
    scope: str,
    key: str,
    request_hash: str,
    user_id: Optional[int],
    data: Any,
) -> None:
    db.add(
        IdempotencyRecord(
            scope=scope,
            key=key,
            request_hash=request_hash,
            user_id=user_id,
            status_code=200,
            response_body=json.loads(json.dumps({"data": data}, ensure_ascii=False, default=str)),
            expires_at=utcnow() + timedelta(hours=IDEMPOTENCY_TTL_HOURS),
        )
    )


def best_quiz_attempts(db: Session, activity_id: Optional[int] = None) -> list:
    """每个用户取最佳成绩（得分高优先，同分用时短优先，再按提交时间早优先）。"""
    from app.models.civic import QuizAttempt

    query = db.query(QuizAttempt).filter(QuizAttempt.status != "in_progress")
    if activity_id is not None:
        query = query.filter(QuizAttempt.activity_id == activity_id)
    best = {}
    for attempt in query.all():
        submitted = attempt.submitted_at or attempt.created_at
        key = (-(attempt.score or 0), attempt.duration_seconds or 0, submitted, attempt.id)
        current = best.get(attempt.user_id)
        if current is None or key < current[0]:
            best[attempt.user_id] = (key, attempt)
    ordered = sorted(best.values(), key=lambda item: item[0])
    return [item[1] for item in ordered]
