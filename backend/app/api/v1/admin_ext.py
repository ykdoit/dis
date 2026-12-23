"""管理后台扩展接口：资讯公告、宣传栏目、审核流、答题记录、积分徽章、访问与宣传统计等。"""
from datetime import date, datetime, timedelta
from typing import Any, List, Optional

from fastapi import APIRouter, Body, Depends, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_optional_user, require_any_permission, require_permission
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.core.responses import ok, page_data
from app.core.utils import utcnow
from app.models.civic import (
    AccessLog,
    Activity,
    Badge,
    Content,
    Feedback,
    LearningRecord,
    News,
    Place,
    PlaceCategory,
    PointLedger,
    PointRule,
    PromoColumn,
    PromotionEvent,
    QuizActivity,
    QuizAttempt,
    ReviewRecord,
    SystemConfig,
    User,
    UserBadge,
)
from app.services.audit import client_ip, log_operation, user_agent
from app.services.civic_common import best_quiz_attempts, get_or_404, paginate

router = APIRouter()
public_router = APIRouter()

CMS_READ = require_any_permission("cms:content:read", "cms:promotion:manage", "cms:content:review")
PROMO = require_permission("cms:promotion:manage")
REVIEW = require_any_permission("cms:promotion:manage", "cms:content:review", "place:place:manage", "quiz:manage")
PLACE = require_permission("place:place:manage")
QUIZ = require_permission("quiz:manage")
USER_MANAGE = require_permission("system:user:manage")
CONFIG = require_permission("system:config:manage")
STAT = require_permission("statistics:read")
FEEDBACK = require_permission("feedback:manage")


def _fields(row, fields: List[str]) -> dict:
    return {name: getattr(row, name) for name in fields}


NEWS_FIELDS = [
    "id", "title", "summary", "content", "cover_url", "category", "status", "is_top",
    "sort_order", "view_count", "author_id", "published_at", "created_at", "updated_at",
]
COLUMN_FIELDS = [
    "id", "code", "name", "description", "cover_url", "link_url", "sort_order",
    "status", "created_at", "updated_at",
]
REVIEW_FIELDS = ["id", "resource_type", "resource_id", "action", "comment", "reviewer_id", "created_at"]
POINT_RULE_FIELDS = [
    "id", "code", "name", "event", "points", "description", "enabled", "created_at", "updated_at",
]
LEDGER_FIELDS = ["id", "user_id", "rule_id", "points", "balance", "reason", "operator_id", "created_at"]
BADGE_FIELDS = [
    "id", "code", "name", "description", "icon_url", "condition_text", "enabled", "created_at", "updated_at",
]


class NewsIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(default="", max_length=500)
    content: str = ""
    cover_url: Optional[str] = Field(default=None, max_length=255)
    category: str = Field(default="news", max_length=32)
    is_top: bool = False
    sort_order: int = 0
    status: str = "draft"


class NewsUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    summary: Optional[str] = Field(default=None, max_length=500)
    content: Optional[str] = None
    cover_url: Optional[str] = Field(default=None, max_length=255)
    category: Optional[str] = Field(default=None, max_length=32)
    is_top: Optional[bool] = None
    sort_order: Optional[int] = None
    status: Optional[str] = None


class StatusIn(BaseModel):
    status: str


class ReviewIn(BaseModel):
    decision: str
    comment: str = Field(default="", max_length=1000)


class ColumnIn(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    description: str = Field(default="", max_length=500)
    cover_url: Optional[str] = Field(default=None, max_length=255)
    link_url: Optional[str] = Field(default=None, max_length=255)
    sort_order: int = 0
    status: str = "enabled"


class ColumnUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=128)
    description: Optional[str] = Field(default=None, max_length=500)
    cover_url: Optional[str] = None
    link_url: Optional[str] = None
    sort_order: Optional[int] = None
    status: Optional[str] = None


class PromotionEventIn(BaseModel):
    event_type: str = Field(default="view", max_length=32)
    target_type: str = Field(default="banner", max_length=32)
    target_id: int = Field(ge=1)


class AccessEventIn(BaseModel):
    path: str = Field(default="", max_length=255)
    page: str = Field(default="", max_length=128)
    source: str = Field(default="direct", max_length=64)
    duration_ms: int = Field(default=0, ge=0, le=86400000)


class PointRuleIn(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    event: str = Field(default="manual", max_length=64)
    points: int = 0
    description: str = Field(default="", max_length=500)
    enabled: bool = True


class PointRuleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=128)
    event: Optional[str] = Field(default=None, max_length=64)
    points: Optional[int] = None
    description: Optional[str] = Field(default=None, max_length=500)
    enabled: Optional[bool] = None


class PointAdjustIn(BaseModel):
    user_id: int
    points: int
    reason: str = Field(default="", max_length=500)
    rule_id: Optional[int] = None


class BadgeIn(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    description: str = Field(default="", max_length=500)
    icon_url: Optional[str] = Field(default=None, max_length=255)
    condition_text: str = Field(default="", max_length=255)
    enabled: bool = True


class BadgeUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=128)
    description: Optional[str] = Field(default=None, max_length=500)
    icon_url: Optional[str] = None
    condition_text: Optional[str] = Field(default=None, max_length=255)
    enabled: Optional[bool] = None


class BadgeGrantIn(BaseModel):
    user_id: int


def _get_config(db: Session, key: str, default: Any = None) -> Any:
    row = db.query(SystemConfig).filter(SystemConfig.key == key).first()
    return row.value if row is not None else default


def _put_config(db: Session, key: str, value: Any, description: str, user: User) -> SystemConfig:
    row = db.query(SystemConfig).filter(SystemConfig.key == key).first()
    if row is None:
        row = SystemConfig(key=key, value=value, description=description, updated_by=user.id)
        db.add(row)
    else:
        row.value = value
        row.description = description or row.description
        row.updated_by = user.id
        row.updated_at = utcnow()
    return row


def _validate_status(value: str, allowed: set, label: str = "状态") -> str:
    if value not in allowed:
        raise BadRequestError(f"{label}不正确", "VALIDATION_ERROR")
    return value


# ---------------- 资讯公告 ----------------
@router.get("/news")
def admin_news_list(
    request: Request,
    status: Optional[str] = None,
    category: Optional[str] = None,
    keyword: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: User = Depends(CMS_READ),
    db: Session = Depends(get_db),
):
    query = db.query(News)
    if status:
        query = query.filter(News.status == status)
    if category:
        query = query.filter(News.category == category)
    if keyword:
        pattern = f"%{keyword.strip()}%"
        query = query.filter(or_(News.title.ilike(pattern), News.summary.ilike(pattern)))
    query = query.order_by(News.is_top.desc(), News.sort_order.asc(), News.id.desc())
    items, total = paginate(query, page, page_size)
    return ok(request, page_data([_fields(r, NEWS_FIELDS) for r in items], page, page_size, total))


@router.post("/news", status_code=201)
def admin_news_create(
    payload: NewsIn, request: Request, user: User = Depends(PROMO), db: Session = Depends(get_db)
):
    _validate_status(payload.status, {"draft", "published", "offline"}, "公告状态")
    data = payload.model_dump()
    row = News(**data, author_id=user.id)
    if row.status == "published":
        row.published_at = utcnow()
    db.add(row)
    db.flush()
    log_operation(db, request, user, "news.create", "news", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, _fields(row, NEWS_FIELDS), status_code=201)


@router.get("/news/{news_id}")
def admin_news_detail(
    news_id: int, request: Request, user: User = Depends(CMS_READ), db: Session = Depends(get_db)
):
    row = get_or_404(db, News, news_id, "资讯公告")
    return ok(request, _fields(row, NEWS_FIELDS))


@router.put("/news/{news_id}")
def admin_news_update(
    news_id: int, payload: NewsUpdate, request: Request, user: User = Depends(PROMO), db: Session = Depends(get_db)
):
    row = get_or_404(db, News, news_id, "资讯公告")
    data = payload.model_dump(exclude_unset=True)
    if "status" in data:
        _validate_status(data["status"], {"draft", "published", "offline"}, "公告状态")
        if data["status"] == "published":
            row.published_at = row.published_at or utcnow()
    for key, value in data.items():
        setattr(row, key, value)
    log_operation(db, request, user, "news.update", "news", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, _fields(row, NEWS_FIELDS))


@router.patch("/news/{news_id}/status")
def admin_news_status(
    news_id: int, payload: StatusIn, request: Request, user: User = Depends(PROMO), db: Session = Depends(get_db)
):
    _validate_status(payload.status, {"draft", "published", "offline"}, "公告状态")
    row = get_or_404(db, News, news_id, "资讯公告")
    row.status = payload.status
    if payload.status == "published":
        row.published_at = utcnow()
    log_operation(db, request, user, f"news.{payload.status}", "news", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, _fields(row, NEWS_FIELDS))


@router.delete("/news/{news_id}", status_code=204)
def admin_news_delete(
    news_id: int, request: Request, user: User = Depends(PROMO), db: Session = Depends(get_db)
):
    row = get_or_404(db, News, news_id, "资讯公告")
    db.delete(row)
    log_operation(db, request, user, "news.delete", "news", news_id)
    db.commit()
    return Response(status_code=204)


@public_router.get("/news")
def public_news_list(
    request: Request,
    category: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    query = db.query(News).filter(News.status == "published")
    if category:
        query = query.filter(News.category == category)
    query = query.order_by(News.is_top.desc(), News.sort_order.asc(), News.published_at.desc(), News.id.desc())
    items, total = paginate(query, page, page_size)
    return ok(request, page_data([_fields(r, NEWS_FIELDS) for r in items], page, page_size, total))


# ---------------- 宣传栏目 ----------------
@router.get("/promo-columns")
def admin_column_list(
    request: Request, status: Optional[str] = None,
    user: User = Depends(CMS_READ), db: Session = Depends(get_db),
):
    query = db.query(PromoColumn)
    if status:
        query = query.filter(PromoColumn.status == status)
    rows = query.order_by(PromoColumn.sort_order.asc(), PromoColumn.id.asc()).all()
    return ok(request, [_fields(r, COLUMN_FIELDS) for r in rows])


@router.post("/promo-columns", status_code=201)
def admin_column_create(
    payload: ColumnIn, request: Request, user: User = Depends(PROMO), db: Session = Depends(get_db)
):
    if db.query(PromoColumn).filter(PromoColumn.code == payload.code).first():
        raise ConflictError("栏目编码已存在", "CONFLICT")
    _validate_status(payload.status, {"enabled", "disabled"}, "栏目状态")
    row = PromoColumn(**payload.model_dump())
    db.add(row)
    db.flush()
    log_operation(db, request, user, "column.create", "promo_column", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, _fields(row, COLUMN_FIELDS), status_code=201)


@router.get("/promo-columns/{column_id}")
def admin_column_detail(
    column_id: int, request: Request, user: User = Depends(CMS_READ), db: Session = Depends(get_db)
):
    return ok(request, _fields(get_or_404(db, PromoColumn, column_id, "栏目"), COLUMN_FIELDS))


@router.put("/promo-columns/{column_id}")
def admin_column_update(
    column_id: int, payload: ColumnUpdate, request: Request,
    user: User = Depends(PROMO), db: Session = Depends(get_db),
):
    row = get_or_404(db, PromoColumn, column_id, "栏目")
    data = payload.model_dump(exclude_unset=True)
    if "status" in data:
        _validate_status(data["status"], {"enabled", "disabled"}, "栏目状态")
    for key, value in data.items():
        setattr(row, key, value)
    log_operation(db, request, user, "column.update", "promo_column", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, _fields(row, COLUMN_FIELDS))


@router.delete("/promo-columns/{column_id}", status_code=204)
def admin_column_delete(
    column_id: int, request: Request, user: User = Depends(PROMO), db: Session = Depends(get_db)
):
    row = get_or_404(db, PromoColumn, column_id, "栏目")
    db.delete(row)
    log_operation(db, request, user, "column.delete", "promo_column", column_id)
    db.commit()
    return Response(status_code=204)


# ---------------- 内容审核（活动 / 避难场所共享审核记录） ----------------
def _resource_or_404(db: Session, resource_type: str, resource_id: int):
    if resource_type == "activity":
        return get_or_404(db, Activity, resource_id, "活动")
    if resource_type == "place":
        return get_or_404(db, Place, resource_id, "避难场所")
    raise BadRequestError("审核资源类型不正确", "VALIDATION_ERROR")


def _review_action(request: Request, user: User, db: Session, resource_type: str, row, decision: str, comment: str):
    decision = decision.lower()
    if decision not in {"approve", "reject"}:
        raise BadRequestError("审核结论不正确", "VALIDATION_ERROR")
    if row.status not in {"pending_review", "draft"}:
        raise ConflictError("当前状态不可审核", "INVALID_STATE_TRANSITION")
    row.status = "published" if decision == "approve" else "rejected"
    if resource_type == "place" and hasattr(row, "reviewed_at"):
        row.reviewed_at = utcnow()
    db.add(ReviewRecord(
        resource_type=resource_type, resource_id=row.id, action=decision,
        comment=comment[:1000], reviewer_id=user.id,
    ))
    log_operation(db, request, user, f"{resource_type}.{decision}", resource_type, row.id,
                  detail={"comment": comment})
    db.commit()
    db.refresh(row)


def _reviews(db: Session, resource_type: str, resource_id: int) -> list:
    rows = (
        db.query(ReviewRecord)
        .filter(ReviewRecord.resource_type == resource_type, ReviewRecord.resource_id == resource_id)
        .order_by(ReviewRecord.id.desc()).all()
    )
    return [_fields(r, REVIEW_FIELDS) for r in rows]


@router.post("/activities/{activity_id}/submit-review")
def admin_activity_submit_review(
    activity_id: int, request: Request, user: User = Depends(REVIEW), db: Session = Depends(get_db)
):
    row = get_or_404(db, Activity, activity_id, "活动")
    if row.status not in {"draft", "rejected"}:
        raise ConflictError("当前状态不可提交审核", "INVALID_STATE_TRANSITION")
    row.status = "pending_review"
    log_operation(db, request, user, "activity.submit_review", "activity", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, {"id": row.id, "status": row.status})


@router.post("/activities/{activity_id}/review")
def admin_activity_review(
    activity_id: int, payload: ReviewIn, request: Request,
    user: User = Depends(REVIEW), db: Session = Depends(get_db),
):
    row = get_or_404(db, Activity, activity_id, "活动")
    _review_action(request, user, db, "activity", row, payload.decision, payload.comment)
    return ok(request, {"id": row.id, "status": row.status})


@router.post("/activities/{activity_id}/publish")
def admin_activity_publish(
    activity_id: int, request: Request, user: User = Depends(REVIEW), db: Session = Depends(get_db)
):
    row = get_or_404(db, Activity, activity_id, "活动")
    if row.status not in {"draft", "pending_review", "rejected", "offline"}:
        raise ConflictError("当前状态不可发布", "INVALID_STATE_TRANSITION")
    row.status = "published"
    log_operation(db, request, user, "activity.publish", "activity", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, {"id": row.id, "status": row.status})


@router.post("/activities/{activity_id}/offline")
def admin_activity_offline(
    activity_id: int, request: Request, user: User = Depends(REVIEW), db: Session = Depends(get_db)
):
    row = get_or_404(db, Activity, activity_id, "活动")
    if row.status != "published":
        raise ConflictError("当前状态不可下线", "INVALID_STATE_TRANSITION")
    row.status = "offline"
    log_operation(db, request, user, "activity.offline", "activity", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, {"id": row.id, "status": row.status})


@router.get("/activities/{activity_id}/reviews")
def admin_activity_reviews(
    activity_id: int, request: Request, user: User = Depends(CMS_READ), db: Session = Depends(get_db)
):
    get_or_404(db, Activity, activity_id, "活动")
    return ok(request, _reviews(db, "activity", activity_id))


@router.post("/places/{place_id}/submit-review")
def admin_place_submit_review(
    place_id: int, request: Request, user: User = Depends(PLACE), db: Session = Depends(get_db)
):
    row = get_or_404(db, Place, place_id, "避难场所")
    if row.status not in {"draft", "rejected"}:
        raise ConflictError("当前状态不可提交审核", "INVALID_STATE_TRANSITION")
    row.status = "pending_review"
    log_operation(db, request, user, "place.submit_review", "place", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, {"id": row.id, "status": row.status})


@router.post("/places/{place_id}/review")
def admin_place_review(
    place_id: int, payload: ReviewIn, request: Request,
    user: User = Depends(REVIEW), db: Session = Depends(get_db),
):
    row = get_or_404(db, Place, place_id, "避难场所")
    _review_action(request, user, db, "place", row, payload.decision, payload.comment)
    return ok(request, {"id": row.id, "status": row.status})


@router.get("/places/{place_id}/reviews")
def admin_place_reviews(
    place_id: int, request: Request, user: User = Depends(CMS_READ), db: Session = Depends(get_db)
):
    get_or_404(db, Place, place_id, "避难场所")
    return ok(request, _reviews(db, "place", place_id))


@router.patch("/places/{place_id}/operation-status")
def admin_place_operation_status(
    place_id: int, payload: StatusIn, request: Request,
    user: User = Depends(PLACE), db: Session = Depends(get_db),
):
    _validate_status(payload.status, {"open", "closed", "full"}, "场所开放状态")
    row = get_or_404(db, Place, place_id, "避难场所")
    row.operation_status = payload.status
    content_status = "published" if payload.status == "open" else "offline"
    if row.status in {"draft", "pending_review", "rejected"}:
        row.status = "published" if payload.status == "open" else row.status
    else:
        row.status = content_status
    log_operation(db, request, user, f"place.{payload.status}", "place", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, {"id": row.id, "status": row.status, "operation_status": row.operation_status})


# ---------------- 分类维护 ----------------
@router.put("/place-categories/{category_id}")
def admin_place_category_update(
    category_id: int, request: Request, payload: dict = Body(...),
    user: User = Depends(PLACE), db: Session = Depends(get_db),
):
    row = get_or_404(db, PlaceCategory, category_id, "场所分类")
    if "name" in payload:
        name = str(payload["name"]).strip()
        if not name:
            raise BadRequestError("分类名称不能为空", "VALIDATION_ERROR")
        row.name = name[:64]
    if "sort_order" in payload:
        row.sort_order = int(payload["sort_order"])
    if "capacity" in payload:
        try:
            capacity = int(payload["capacity"])
        except (TypeError, ValueError):
            raise BadRequestError("容量必须为整数", "VALIDATION_ERROR")
        if capacity < 0:
            raise BadRequestError("容量不能小于 0", "VALIDATION_ERROR")
        row.capacity = capacity
    if "level" in payload:
        level = str(payload["level"] or "").strip()
        if len(level) > 32:
            raise BadRequestError("级别长度不能超过 32", "VALIDATION_ERROR")
        row.level = level
    log_operation(db, request, user, "place_category.update", "place_category", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, {
        "id": row.id, "code": row.code, "name": row.name,
        "capacity": row.capacity, "level": row.level, "sort_order": row.sort_order,
    })


@router.delete("/place-categories/{category_id}", status_code=204)
def admin_place_category_delete(
    category_id: int, request: Request,
    user: User = Depends(PLACE), db: Session = Depends(get_db),
):
    row = get_or_404(db, PlaceCategory, category_id, "场所分类")
    used = db.query(func.count(Place.id)).filter(Place.category_id == category_id).scalar() or 0
    if used:
        raise ConflictError("该分类已被场所使用，无法删除", "CONFLICT")
    db.delete(row)
    log_operation(db, request, user, "place_category.delete", "place_category", category_id)
    db.commit()
    return Response(status_code=204)


@router.post("/place-categories/reorder")
def admin_place_category_reorder(
    request: Request, payload: dict = Body(...),
    user: User = Depends(PLACE), db: Session = Depends(get_db),
):
    ids = payload.get("ids")
    if not isinstance(ids, list) or not all(isinstance(i, int) for i in ids):
        raise BadRequestError("ids 必须为整数数组", "VALIDATION_ERROR")
    rows = db.query(PlaceCategory).filter(PlaceCategory.id.in_(ids)).all() if ids else []
    mapping = {row.id: row for row in rows}
    for index, category_id in enumerate(ids):
        if category_id in mapping:
            mapping[category_id].sort_order = index
    log_operation(db, request, user, "place_category.reorder", "place_category", None, detail={"ids": ids})
    db.commit()
    return ok(request, {"ids": ids})


# ---------------- 答题记录 ----------------
ATTEMPT_FIELDS = [
    "id", "activity_id", "exam_id", "user_id", "status", "score", "passed",
    "correct_count", "total_count", "started_at", "submitted_at", "duration_seconds", "created_at",
]


def _attempt_dict(row: QuizAttempt, username: Optional[str] = None) -> dict:
    data = _fields(row, ATTEMPT_FIELDS)
    if username is not None:
        data["username"] = username
    return data


@router.get("/quiz-attempts")
def admin_quiz_attempts(
    request: Request,
    activity_id: Optional[int] = None,
    user_id: Optional[int] = None,
    passed: Optional[bool] = None,
    score_min: Optional[int] = Query(None, ge=0),
    score_max: Optional[int] = Query(None, ge=0),
    keyword: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: User = Depends(QUIZ),
    db: Session = Depends(get_db),
):
    query = db.query(QuizAttempt, User.username).outerjoin(User, User.id == QuizAttempt.user_id)
    if activity_id is not None:
        query = query.filter(QuizAttempt.activity_id == activity_id)
    if user_id is not None:
        query = query.filter(QuizAttempt.user_id == user_id)
    if passed is not None:
        query = query.filter(QuizAttempt.passed == passed)
    if score_min is not None:
        query = query.filter(QuizAttempt.score >= score_min)
    if score_max is not None:
        query = query.filter(QuizAttempt.score <= score_max)
    if keyword:
        query = query.filter(or_(User.username.ilike(f"%{keyword.strip()}%"), QuizAttempt.id.ilike(f"%{keyword.strip()}%")))
    if date_from:
        query = query.filter(QuizAttempt.created_at >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        query = query.filter(QuizAttempt.created_at < datetime.combine(date_to + timedelta(days=1), datetime.min.time()))
    query = query.order_by(QuizAttempt.created_at.desc(), QuizAttempt.id.desc())
    total = query.order_by(None).count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    items = [_attempt_dict(row, username) for row, username in rows]
    return ok(request, page_data(items, page, page_size, total))


@router.get("/quiz-attempts/export")
def admin_quiz_attempts_export(
    request: Request,
    activity_id: Optional[int] = None,
    passed: Optional[bool] = None,
    user: User = Depends(QUIZ),
    db: Session = Depends(get_db),
):
    import csv
    import io

    query = db.query(QuizAttempt, User.username).outerjoin(User, User.id == QuizAttempt.user_id)
    if activity_id is not None:
        query = query.filter(QuizAttempt.activity_id == activity_id)
    if passed is not None:
        query = query.filter(QuizAttempt.passed == passed)
    rows = query.order_by(QuizAttempt.created_at.desc()).limit(10000).all()
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["id", "activity_id", "username", "score", "passed", "correct_count", "total_count", "submitted_at"])
    for row, username in rows:
        writer.writerow([
            row.id, row.activity_id, username or "", row.score, row.passed,
            row.correct_count, row.total_count, row.submitted_at.isoformat() if row.submitted_at else "",
        ])
    content = "\ufeff" + buffer.getvalue()
    log_operation(db, request, user, "quiz_attempt.export", "quiz_attempt", None)
    db.commit()
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="quiz-attempts.csv"'},
    )


@router.get("/quiz-attempts/{attempt_id}")
def admin_quiz_attempt_detail(
    attempt_id: str, request: Request, user: User = Depends(QUIZ), db: Session = Depends(get_db)
):
    row = get_or_404(db, QuizAttempt, attempt_id, "答题记录")
    data = _attempt_dict(row)
    data["answers"] = row.answers or []
    data["idempotency_key"] = row.idempotency_key
    return ok(request, data)


@router.delete("/quiz-attempts/{attempt_id}", status_code=204)
def admin_quiz_attempt_delete(
    attempt_id: str, request: Request, user: User = Depends(QUIZ), db: Session = Depends(get_db)
):
    row = get_or_404(db, QuizAttempt, attempt_id, "答题记录")
    db.delete(row)
    log_operation(db, request, user, "quiz_attempt.delete", "quiz_attempt", attempt_id)
    db.commit()
    return Response(status_code=204)


# ---------------- 积分规则 / 积分流水 ----------------
@router.get("/point-rules")
def admin_point_rules(
    request: Request, keyword: Optional[str] = None, enabled: Optional[bool] = None,
    user: User = Depends(STAT), db: Session = Depends(get_db),
):
    query = db.query(PointRule)
    if keyword:
        query = query.filter(or_(PointRule.name.ilike(f"%{keyword}%"), PointRule.code.ilike(f"%{keyword}%")))
    if enabled is not None:
        query = query.filter(PointRule.enabled == enabled)
    rows = query.order_by(PointRule.id.asc()).all()
    return ok(request, [_fields(r, POINT_RULE_FIELDS) for r in rows])


@router.post("/point-rules", status_code=201)
def admin_point_rule_create(
    payload: PointRuleIn, request: Request, user: User = Depends(STAT), db: Session = Depends(get_db)
):
    if db.query(PointRule).filter(PointRule.code == payload.code).first():
        raise ConflictError("规则编码已存在", "CONFLICT")
    row = PointRule(**payload.model_dump())
    db.add(row)
    db.flush()
    log_operation(db, request, user, "point_rule.create", "point_rule", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, _fields(row, POINT_RULE_FIELDS), status_code=201)


@router.put("/point-rules/{rule_id}")
def admin_point_rule_update(
    rule_id: int, payload: PointRuleUpdate, request: Request,
    user: User = Depends(STAT), db: Session = Depends(get_db),
):
    row = get_or_404(db, PointRule, rule_id, "积分规则")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    log_operation(db, request, user, "point_rule.update", "point_rule", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, _fields(row, POINT_RULE_FIELDS))


@router.delete("/point-rules/{rule_id}", status_code=204)
def admin_point_rule_delete(
    rule_id: int, request: Request, user: User = Depends(STAT), db: Session = Depends(get_db)
):
    row = get_or_404(db, PointRule, rule_id, "积分规则")
    row.enabled = False
    log_operation(db, request, user, "point_rule.disable", "point_rule", rule_id)
    db.commit()
    return Response(status_code=204)


@router.get("/point-ledgers")
def admin_point_ledgers(
    request: Request, user_id: Optional[int] = None,
    page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100),
    user: User = Depends(STAT), db: Session = Depends(get_db),
):
    query = db.query(PointLedger)
    if user_id is not None:
        query = query.filter(PointLedger.user_id == user_id)
    query = query.order_by(PointLedger.id.desc())
    items, total = paginate(query, page, page_size)
    return ok(request, page_data([_fields(r, LEDGER_FIELDS) for r in items], page, page_size, total))


@router.post("/point-ledgers/adjust")
def admin_point_adjust(
    payload: PointAdjustIn, request: Request, user: User = Depends(STAT), db: Session = Depends(get_db),
):
    target = get_or_404(db, User, payload.user_id, "用户")
    if payload.rule_id is not None:
        get_or_404(db, PointRule, payload.rule_id, "积分规则")
    latest = db.query(PointLedger).filter(PointLedger.user_id == target.id).order_by(PointLedger.id.desc()).first()
    current = latest.balance if latest else 0
    balance = current + payload.points
    if balance < 0:
        raise BadRequestError("积分余额不足", "INSUFFICIENT_POINTS")
    row = PointLedger(
        user_id=target.id, rule_id=payload.rule_id, points=payload.points,
        balance=balance, reason=payload.reason, operator_id=user.id,
    )
    db.add(row)
    db.flush()
    log_operation(db, request, user, "point.adjust", "user", target.id, detail={"points": payload.points, "balance": balance})
    db.commit()
    db.refresh(row)
    return ok(request, _fields(row, LEDGER_FIELDS))


# ---------------- 徽章 ----------------
@router.get("/badges")
def admin_badges(
    request: Request, enabled: Optional[bool] = None, keyword: Optional[str] = None,
    user: User = Depends(STAT), db: Session = Depends(get_db),
):
    query = db.query(Badge)
    if enabled is not None:
        query = query.filter(Badge.enabled == enabled)
    if keyword:
        query = query.filter(or_(Badge.name.ilike(f"%{keyword}%"), Badge.code.ilike(f"%{keyword}%")))
    rows = query.order_by(Badge.id.asc()).all()
    return ok(request, [_fields(r, BADGE_FIELDS) for r in rows])


@router.post("/badges", status_code=201)
def admin_badge_create(
    payload: BadgeIn, request: Request, user: User = Depends(STAT), db: Session = Depends(get_db)
):
    if db.query(Badge).filter(Badge.code == payload.code).first():
        raise ConflictError("徽章编码已存在", "CONFLICT")
    row = Badge(**payload.model_dump())
    db.add(row)
    db.flush()
    log_operation(db, request, user, "badge.create", "badge", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, _fields(row, BADGE_FIELDS), status_code=201)


@router.put("/badges/{badge_id}")
def admin_badge_update(
    badge_id: int, payload: BadgeUpdate, request: Request,
    user: User = Depends(STAT), db: Session = Depends(get_db),
):
    row = get_or_404(db, Badge, badge_id, "徽章")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    log_operation(db, request, user, "badge.update", "badge", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, _fields(row, BADGE_FIELDS))


@router.delete("/badges/{badge_id}", status_code=204)
def admin_badge_delete(
    badge_id: int, request: Request, user: User = Depends(STAT), db: Session = Depends(get_db)
):
    row = get_or_404(db, Badge, badge_id, "徽章")
    row.enabled = False
    log_operation(db, request, user, "badge.disable", "badge", badge_id)
    db.commit()
    return Response(status_code=204)


@router.get("/badges/{badge_id}/grants")
def admin_badge_grants(
    badge_id: int, request: Request, user: User = Depends(STAT), db: Session = Depends(get_db)
):
    get_or_404(db, Badge, badge_id, "徽章")
    rows = db.query(UserBadge, User.username).outerjoin(User, User.id == UserBadge.user_id).filter(
        UserBadge.badge_id == badge_id
    ).order_by(UserBadge.id.desc()).all()
    return ok(request, [{
        "id": item.id, "user_id": item.user_id, "badge_id": item.badge_id,
        "username": username, "granted_at": getattr(item, "granted_at", None),
        "created_at": getattr(item, "created_at", None),
    } for item, username in rows])


@router.post("/badges/{badge_id}/grant")
def admin_badge_grant(
    badge_id: int, payload: BadgeGrantIn, request: Request,
    user: User = Depends(STAT), db: Session = Depends(get_db),
):
    get_or_404(db, Badge, badge_id, "徽章")
    get_or_404(db, User, payload.user_id, "用户")
    exists = db.query(UserBadge).filter(UserBadge.badge_id == badge_id, UserBadge.user_id == payload.user_id).first()
    if exists:
        return ok(request, {"id": exists.id, "user_id": exists.user_id, "badge_id": exists.badge_id})
    row = UserBadge(user_id=payload.user_id, badge_id=badge_id)
    db.add(row)
    db.flush()
    log_operation(db, request, user, "badge.grant", "badge", badge_id, detail={"user_id": payload.user_id})
    db.commit()
    db.refresh(row)
    return ok(request, {"id": row.id, "user_id": row.user_id, "badge_id": row.badge_id}, status_code=201)


@router.delete("/badges/{badge_id}/grant/{user_id}", status_code=204)
def admin_badge_revoke(
    badge_id: int, user_id: int, request: Request,
    user: User = Depends(STAT), db: Session = Depends(get_db),
):
    row = db.query(UserBadge).filter(UserBadge.badge_id == badge_id, UserBadge.user_id == user_id).first()
    if row:
        db.delete(row)
    log_operation(db, request, user, "badge.revoke", "badge", badge_id, detail={"user_id": user_id})
    db.commit()
    return Response(status_code=204)


# ---------------- 学习记录管理 ----------------
LEARNING_READ = require_any_permission("system:user:manage", "cms:content:read", "statistics:read")


@router.get("/learning-records")
def admin_learning_records(
    request: Request,
    user_id: Optional[int] = None,
    content_id: Optional[int] = None,
    keyword: Optional[str] = None,
    min_progress: Optional[int] = Query(None, ge=0, le=100),
    max_progress: Optional[int] = Query(None, ge=0, le=100),
    completed: Optional[bool] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: User = Depends(LEARNING_READ),
    db: Session = Depends(get_db),
):
    query = (
        db.query(LearningRecord, User.username, Content.title)
        .outerjoin(User, User.id == LearningRecord.user_id)
        .outerjoin(Content, Content.id == LearningRecord.content_id)
    )
    if user_id is not None:
        query = query.filter(LearningRecord.user_id == user_id)
    if content_id is not None:
        query = query.filter(LearningRecord.content_id == content_id)
    if keyword:
        pattern = f"%{keyword.strip()}%"
        query = query.filter(or_(User.username.ilike(pattern), Content.title.ilike(pattern)))
    if min_progress is not None:
        query = query.filter(LearningRecord.progress >= min_progress)
    if max_progress is not None:
        query = query.filter(LearningRecord.progress <= max_progress)
    if completed is True:
        query = query.filter(LearningRecord.progress >= 100)
    elif completed is False:
        query = query.filter(LearningRecord.progress < 100)
    query = query.order_by(LearningRecord.updated_at.desc(), LearningRecord.id.desc())
    total = query.order_by(None).count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    items = [
        {
            "id": row.id,
            "user_id": row.user_id,
            "username": username or "",
            "content_id": row.content_id,
            "content_title": title or "",
            "duration_seconds": row.duration_seconds,
            "progress": row.progress,
            "completed": row.progress >= 100,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }
        for row, username, title in rows
    ]
    return ok(request, page_data(items, page, page_size, total))


@router.get("/learning-records/{record_id}")
def admin_learning_record_detail(
    record_id: int, request: Request,
    user: User = Depends(LEARNING_READ), db: Session = Depends(get_db),
):
    row = get_or_404(db, LearningRecord, record_id, "学习记录")
    username = db.query(User.username).filter(User.id == row.user_id).scalar() or ""
    title = db.query(Content.title).filter(Content.id == row.content_id).scalar() or ""
    return ok(request, {
        "id": row.id, "user_id": row.user_id, "username": username,
        "content_id": row.content_id, "content_title": title,
        "duration_seconds": row.duration_seconds, "progress": row.progress,
        "completed": row.progress >= 100, "created_at": row.created_at, "updated_at": row.updated_at,
    })


# ---------------- 评分规则 / 竞赛 / 排行榜配置 ----------------
SCORING_DEFAULTS = {
    "single": "standard",
    "multiple": "all_or_nothing",
    "judge": "standard",
    "allow_partial": False,
    "description": "单选/判断按标准答案计分，多选默认全对得分",
}
COMPETITION_DEFAULTS = {
    "enabled": False,
    "activity_ids": [],
    "rank_limit": 50,
    "description": "知识竞赛取用户最佳成绩排名",
}
LEADERBOARD_DEFAULTS = {
    "enabled": True,
    "dimension": "score",
    "limit": 20,
    "description": "排行榜默认按最佳答题成绩排序",
}


def _merge_config(db: Session, key: str, defaults: dict, payload: dict) -> dict:
    current = _get_config(db, key, {})
    return {**defaults, **(current if isinstance(current, dict) else {}), **payload}


@router.get("/quiz-scoring-rules")
def admin_scoring_rules_get(
    request: Request, user: User = Depends(QUIZ), db: Session = Depends(get_db),
):
    return ok(request, _merge_config(db, "quiz.scoring", SCORING_DEFAULTS, {}))


@router.put("/quiz-scoring-rules")
def admin_scoring_rules_put(
    request: Request, payload: dict = Body(...),
    user: User = Depends(QUIZ), db: Session = Depends(get_db),
):
    allowed = set(SCORING_DEFAULTS.keys())
    data = {k: v for k, v in payload.items() if k in allowed}
    for key in ("single", "judge"):
        if key in data and data[key] != "standard":
            raise BadRequestError("单选/判断题仅支持 standard 计分", "VALIDATION_ERROR")
    if "multiple" in data and data["multiple"] not in ("all_or_nothing", "per_correct"):
        raise BadRequestError("多选计分规则不正确", "VALIDATION_ERROR")
    if "allow_partial" in data:
        data["allow_partial"] = bool(data["allow_partial"])
    merged = _merge_config(db, "quiz.scoring", SCORING_DEFAULTS, data)
    _put_config(db, "quiz.scoring", merged, "答题评分规则", user)
    log_operation(db, request, user, "quiz_scoring.update", "system_config", "quiz.scoring")
    db.commit()
    return ok(request, merged)


@router.get("/competition-config")
def admin_competition_config_get(
    request: Request, user: User = Depends(QUIZ), db: Session = Depends(get_db),
):
    return ok(request, _merge_config(db, "quiz.competition", COMPETITION_DEFAULTS, {}))


@router.put("/competition-config")
def admin_competition_config_put(
    request: Request, payload: dict = Body(...),
    user: User = Depends(QUIZ), db: Session = Depends(get_db),
):
    allowed = set(COMPETITION_DEFAULTS.keys())
    data = {k: v for k, v in payload.items() if k in allowed}
    if "enabled" in data:
        data["enabled"] = bool(data["enabled"])
    if "activity_ids" in data:
        ids = data["activity_ids"]
        if not isinstance(ids, list) or not all(isinstance(i, int) for i in ids):
            raise BadRequestError("activity_ids 必须为整数数组", "VALIDATION_ERROR")
        existing = {row.id for row in db.query(QuizActivity.id).filter(QuizActivity.id.in_(ids)).all()} if ids else set()
        if any(i not in existing for i in ids):
            raise BadRequestError("包含不存在的答题活动", "VALIDATION_ERROR")
        data["activity_ids"] = ids
    if "rank_limit" in data:
        try:
            rank_limit = int(data["rank_limit"])
        except (TypeError, ValueError):
            raise BadRequestError("展示人数必须为整数", "VALIDATION_ERROR")
        if rank_limit < 1 or rank_limit > 200:
            raise BadRequestError("展示人数范围为 1-200", "VALIDATION_ERROR")
        data["rank_limit"] = rank_limit
    merged = _merge_config(db, "quiz.competition", COMPETITION_DEFAULTS, data)
    _put_config(db, "quiz.competition", merged, "知识竞赛配置", user)
    log_operation(db, request, user, "competition_config.update", "system_config", "quiz.competition")
    db.commit()
    return ok(request, merged)


def _best_score_ranking(db: Session, activity_id: Optional[int], limit: int) -> List[dict]:
    attempts = best_quiz_attempts(db, activity_id)[:limit]
    user_ids = {attempt.user_id for attempt in attempts}
    names = (
        {row.id: row.username for row in db.query(User).filter(User.id.in_(user_ids)).all()}
        if user_ids
        else {}
    )
    return [
        {
            "rank": index,
            "user_id": attempt.user_id,
            "username": names.get(attempt.user_id, ""),
            "activity_id": attempt.activity_id,
            "score": attempt.score,
            "passed": attempt.passed,
            "duration_seconds": attempt.duration_seconds,
            "submitted_at": attempt.submitted_at or attempt.created_at,
        }
        for index, attempt in enumerate(attempts, start=1)
    ]


@router.get("/competition/ranking")
def admin_competition_ranking(
    request: Request, activity_id: Optional[int] = None,
    limit: int = Query(50, ge=1, le=200),
    user: User = Depends(QUIZ), db: Session = Depends(get_db),
):
    if activity_id is None:
        config = _merge_config(db, "quiz.competition", COMPETITION_DEFAULTS, {})
        ids = config.get("activity_ids") or []
        if len(ids) == 1:
            activity_id = ids[0]
    return ok(request, {"activity_id": activity_id, "items": _best_score_ranking(db, activity_id, limit)})


@router.get("/leaderboard/config")
def admin_leaderboard_config_get(
    request: Request, user: User = Depends(STAT), db: Session = Depends(get_db),
):
    return ok(request, _merge_config(db, "leaderboard.config", LEADERBOARD_DEFAULTS, {}))


@router.put("/leaderboard/config")
def admin_leaderboard_config_put(
    request: Request, payload: dict = Body(...),
    user: User = Depends(STAT), db: Session = Depends(get_db),
):
    allowed = set(LEADERBOARD_DEFAULTS.keys())
    data = {k: v for k, v in payload.items() if k in allowed}
    if "enabled" in data:
        data["enabled"] = bool(data["enabled"])
    if "dimension" in data and data["dimension"] not in ("score", "points"):
        raise BadRequestError("排行榜维度仅支持 score 或 points", "VALIDATION_ERROR")
    if "limit" in data:
        try:
            limit = int(data["limit"])
        except (TypeError, ValueError):
            raise BadRequestError("展示人数必须为整数", "VALIDATION_ERROR")
        if limit < 1 or limit > 200:
            raise BadRequestError("展示人数范围为 1-200", "VALIDATION_ERROR")
        data["limit"] = limit
    merged = _merge_config(db, "leaderboard.config", LEADERBOARD_DEFAULTS, data)
    _put_config(db, "leaderboard.config", merged, "排行榜配置", user)
    log_operation(db, request, user, "leaderboard_config.update", "system_config", "leaderboard.config")
    db.commit()
    return ok(request, merged)


@router.get("/leaderboard/preview")
def admin_leaderboard_preview(
    request: Request,
    dimension: Optional[str] = None,
    activity_id: Optional[int] = None,
    limit: Optional[int] = Query(None, ge=1, le=200),
    user: User = Depends(STAT), db: Session = Depends(get_db),
):
    config = _merge_config(db, "leaderboard.config", LEADERBOARD_DEFAULTS, {})
    dim = dimension or config.get("dimension", "score")
    if dim not in ("score", "points"):
        raise BadRequestError("排行榜维度仅支持 score 或 points", "VALIDATION_ERROR")
    size = limit or int(config.get("limit", 20))
    if dim == "score":
        items = _best_score_ranking(db, activity_id, size)
    else:
        rows = (
            db.query(PointLedger, User.username)
            .outerjoin(User, User.id == PointLedger.user_id)
            .order_by(PointLedger.created_at.asc(), PointLedger.id.asc())
            .all()
        )
        latest = {}
        for ledger, username in rows:
            latest[ledger.user_id] = (ledger.balance, username or "")
        ordered = sorted(latest.items(), key=lambda item: (-item[1][0], item[0]))[:size]
        items = [
            {"rank": index, "user_id": uid, "username": username, "points": balance}
            for index, (uid, (balance, username)) in enumerate(ordered, start=1)
        ]
    return ok(request, {"dimension": dim, "limit": size, "items": items})


# ---------------- 分享与系统配置扩展 ----------------
SHARE_DEFAULTS = {
    "title": "自然灾害公众科普",
    "description": "学习防灾减灾知识，查询避难场所",
    "keywords": "防灾减灾,应急避险,避难场所",
    "share_image": "",
    "base_url": "",
}


@router.get("/share-config")
def admin_share_config_get(
    request: Request, user: User = Depends(CONFIG), db: Session = Depends(get_db)
):
    value = _get_config(db, "share.config", {})
    return ok(request, {**SHARE_DEFAULTS, **(value if isinstance(value, dict) else {})})


@router.put("/share-config")
def admin_share_config_put(
    request: Request, payload: dict = Body(...),
    user: User = Depends(CONFIG), db: Session = Depends(get_db),
):
    allowed = set(SHARE_DEFAULTS.keys())
    data = {k: str(v) if v is not None else "" for k, v in payload.items() if k in allowed}
    merged = {**SHARE_DEFAULTS, **_get_config(db, "share.config", {}), **data}
    _put_config(db, "share.config", merged, "站点分享配置", user)
    log_operation(db, request, user, "share_config.update", "system_config", "share.config")
    db.commit()
    return ok(request, merged)


# ---------------- 访问统计 / 宣传统计 ----------------
@router.get("/statistics/promotion")
def admin_statistics_promotion(
    request: Request, days: int = Query(30, ge=1, le=365),
    user: User = Depends(STAT), db: Session = Depends(get_db),
):
    since = utcnow() - timedelta(days=days)
    base = db.query(PromotionEvent).filter(PromotionEvent.created_at >= since)
    total = base.count()
    by_event = [
        {"event_type": event_type, "count": count}
        for event_type, count in db.query(PromotionEvent.event_type, func.count(PromotionEvent.id))
        .filter(PromotionEvent.created_at >= since).group_by(PromotionEvent.event_type).all()
    ]
    by_target = [
        {"target_type": target_type, "target_id": target_id, "count": count}
        for target_type, target_id, count in db.query(
            PromotionEvent.target_type, PromotionEvent.target_id, func.count(PromotionEvent.id)
        ).filter(PromotionEvent.created_at >= since).group_by(
            PromotionEvent.target_type, PromotionEvent.target_id
        ).order_by(func.count(PromotionEvent.id).desc()).limit(50).all()
    ]
    daily = [
        {"date": (created if isinstance(created, str) else created.date().isoformat())[:10], "count": count}
        for created, count in db.query(func.date(PromotionEvent.created_at), func.count(PromotionEvent.id))
        .filter(PromotionEvent.created_at >= since).group_by(func.date(PromotionEvent.created_at))
        .order_by(func.date(PromotionEvent.created_at)).all()
    ]
    return ok(request, {"days": days, "total": total, "by_event_type": by_event, "by_target": by_target, "daily": daily})


@router.get("/statistics/access")
def admin_statistics_access(
    request: Request, days: int = Query(30, ge=1, le=365),
    user: User = Depends(STAT), db: Session = Depends(get_db),
):
    since = utcnow() - timedelta(days=days)
    base = db.query(AccessLog).filter(AccessLog.created_at >= since)
    total = base.count()
    avg_duration = db.query(func.avg(AccessLog.duration_ms)).filter(AccessLog.created_at >= since).scalar() or 0
    by_page = [
        {"page": page, "count": count}
        for page, count in db.query(AccessLog.page, func.count(AccessLog.id))
        .filter(AccessLog.created_at >= since).group_by(AccessLog.page)
        .order_by(func.count(AccessLog.id).desc()).limit(20).all()
    ]
    by_source = [
        {"source": source, "count": count}
        for source, count in db.query(AccessLog.source, func.count(AccessLog.id))
        .filter(AccessLog.created_at >= since).group_by(AccessLog.source)
        .order_by(func.count(AccessLog.id).desc()).limit(20).all()
    ]
    daily = [
        {"date": (created if isinstance(created, str) else created.date().isoformat())[:10], "count": count}
        for created, count in db.query(func.date(AccessLog.created_at), func.count(AccessLog.id))
        .filter(AccessLog.created_at >= since).group_by(func.date(AccessLog.created_at))
        .order_by(func.date(AccessLog.created_at)).all()
    ]
    return ok(request, {
        "days": days, "total": total, "avg_duration_ms": round(float(avg_duration or 0), 2),
        "by_page": by_page, "by_source": by_source, "daily": daily,
    })


# ---------------- 公开埋点与宣传栏目 ----------------
@public_router.get("/promo-columns")
def public_promo_columns(request: Request, db: Session = Depends(get_db)):
    rows = (
        db.query(PromoColumn).filter(PromoColumn.status == "enabled")
        .order_by(PromoColumn.sort_order.asc(), PromoColumn.id.asc()).all()
    )
    return ok(request, [_fields(r, COLUMN_FIELDS) for r in rows])


@public_router.post("/events/promotion", status_code=201)
def public_promotion_event(
    payload: PromotionEventIn, request: Request,
    user: Optional[User] = Depends(get_optional_user), db: Session = Depends(get_db),
):
    _validate_status(payload.event_type, {"view", "click", "share", "exposure"}, "事件类型")
    row = PromotionEvent(
        event_type=payload.event_type, target_type=payload.target_type,
        target_id=payload.target_id, user_id=user.id if user else None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return ok(request, {"id": row.id}, status_code=201)


@public_router.post("/events/access", status_code=201)
def public_access_event(
    payload: AccessEventIn, request: Request,
    user: Optional[User] = Depends(get_optional_user), db: Session = Depends(get_db),
):
    row = AccessLog(
        path=payload.path, page=payload.page, source=payload.source or "direct",
        ip=client_ip(request), user_id=user.id if user else None,
        user_agent=user_agent(request), duration_ms=payload.duration_ms,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return ok(request, {"id": row.id}, status_code=201)
