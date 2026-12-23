"""后台统计、用户角色、菜单、系统配置、数据字典与日志接口。"""
from datetime import datetime
from typing import Any, List, Optional

from fastapi import APIRouter, Body, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_any_permission, require_permission
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.core.responses import ok, page_data
from app.core.security import hash_password
from app.core.utils import utcnow
from app.models.civic import (
    Activity,
    Content,
    DictItem,
    DictType,
    Disaster,
    Category,
    Exam,
    Feedback,
    Guide,
    LearningRecord,
    LoginLog,
    News,
    OperationLog,
    Permission,
    Place,
    PlaceCategory,
    Question,
    QuizActivity,
    QuizAttempt,
    Role,
    SystemConfig,
    User,
)
from app.services.audit import log_operation
from app.services.civic_common import apply_updates, get_or_404, paginate

router = APIRouter()

STAT_READ = require_permission("statistics:read")
USER_MANAGE = require_permission("system:user:manage")
ROLE_MANAGE = require_permission("system:role:manage")
CONFIG_MANAGE = require_permission("system:config:manage")
LOG_READ = require_permission("system:log:read")
ADMIN_ANY = require_any_permission("system:user:manage", "system:role:manage", "system:config:manage", "system:log:read")

SENSITIVE_WORDS = ("password", "secret", "token", "private_key", "access_key", "api_key")


def _is_sensitive(key: str) -> bool:
    lowered = (key or "").lower()
    return any(word in lowered for word in SENSITIVE_WORDS)


def _parse_time(value: Optional[str], field: str) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        raise BadRequestError(f"{field} 时间格式不正确", "VALIDATION_ERROR")


# ---------------- 统计 ----------------
@router.get("/admin/statistics/overview")
def statistics_overview(request: Request, db: Session = Depends(get_db), _user: User = Depends(STAT_READ)):
    data = {
        "content_total": db.query(func.count(Content.id)).scalar() or 0,
        "content_published": db.query(func.count(Content.id)).filter(Content.status == "published").scalar() or 0,
        "content_pending": db.query(func.count(Content.id)).filter(Content.status == "pending_review").scalar() or 0,
        "user_total": db.query(func.count(User.id)).filter(User.user_type == "public").scalar() or 0,
        "quiz_attempt_total": db.query(func.count(QuizAttempt.id)).scalar() or 0,
        "feedback_total": db.query(func.count(Feedback.id)).scalar() or 0,
        "feedback_pending": db.query(func.count(Feedback.id)).filter(Feedback.status == "pending").scalar() or 0,
        "place_total": db.query(func.count(Place.id)).scalar() or 0,
        "place_published": db.query(func.count(Place.id)).filter(Place.status == "published").scalar() or 0,
        "place_pending": db.query(func.count(Place.id)).filter(Place.status == "pending_review").scalar() or 0,
        "place_open": db.query(func.count(Place.id)).filter(Place.operation_status == "open").scalar() or 0,
        "question_total": db.query(func.count(Question.id)).scalar() or 0,
        "exam_total": db.query(func.count(Exam.id)).scalar() or 0,
        "quiz_activity_total": db.query(func.count(QuizActivity.id)).scalar() or 0,
        "guide_total": db.query(func.count(Guide.id)).scalar() or 0,
        "news_total": db.query(func.count(News.id)).scalar() or 0,
        "activity_total": db.query(func.count(Activity.id)).scalar() or 0,
    }
    return ok(request, data)


@router.get("/admin/statistics/contents")
def statistics_contents(
    request: Request,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    disaster_id: Optional[int] = None,
    category_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _user: User = Depends(STAT_READ),
):
    start_at = _parse_time(start_date, "start_date")
    end_at = _parse_time(end_date, "end_date")
    query = db.query(Content)
    if start_at is not None:
        query = query.filter(Content.created_at >= start_at)
    if end_at is not None:
        query = query.filter(Content.created_at <= end_at)
    if disaster_id is not None:
        query = query.filter(Content.disaster_id == disaster_id)
    if category_id is not None:
        query = query.filter(Content.category_id == category_id)
    rows = query.all()
    by_status: dict[str, int] = {}
    by_disaster: dict[int, dict[str, Any]] = {}
    by_category: dict[int, int] = {}
    by_date: dict[str, dict[str, int]] = {}
    total_views = 0
    total_learns = db.query(func.count(LearningRecord.id)).scalar() or 0
    for row in rows:
        by_status[row.status] = by_status.get(row.status, 0) + 1
        total_views += row.view_count or 0
        if row.disaster_id is not None:
            item = by_disaster.setdefault(row.disaster_id, {"disaster_id": row.disaster_id, "count": 0, "published": 0})
            item["count"] += 1
            if row.status == "published":
                item["published"] += 1
        if row.category_id is not None:
            by_category[row.category_id] = by_category.get(row.category_id, 0) + 1
        day = row.created_at.strftime("%Y-%m-%d") if row.created_at else ""
        bucket = by_date.setdefault(day, {"date": day, "count": 0, "published": 0})
        bucket["count"] += 1
        if row.status == "published":
            bucket["published"] += 1
    disaster_names = {d.id: d.name for d in db.query(Disaster).all()}
    category_names = {c.id: c.name for c in db.query(Category).all()}
    return ok(
        request,
        {
            "total": len(rows),
            "total_views": total_views,
            "total_learns": total_learns,
            "by_status": by_status,
            "by_disaster": [
                {**item, "disaster_name": disaster_names.get(item["disaster_id"], "")}
                for item in by_disaster.values()
            ],
            "by_category": [
                {"category_id": cid, "category_name": category_names.get(cid, ""), "count": count}
                for cid, count in by_category.items()
            ],
            "by_date": sorted(by_date.values(), key=lambda item: item["date"]),
        },
    )


@router.get("/admin/statistics/quiz")
def statistics_quiz(
    request: Request,
    activity_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _user: User = Depends(STAT_READ),
):
    query = db.query(QuizAttempt)
    if activity_id is not None:
        query = query.filter(QuizAttempt.activity_id == activity_id)
    attempts = query.all()
    participants = {item.user_id for item in attempts}
    scores = [item.score or 0 for item in attempts]
    question_stats: dict[str, dict[str, Any]] = {}
    for item in attempts:
        for answer in item.answers or []:
            qid = str(answer.get("question_id", ""))
            if not qid:
                continue
            stat = question_stats.setdefault(
                qid,
                {"question_id": answer.get("question_id"), "stem": "", "total": 0, "correct": 0},
            )
            stat["total"] += 1
            if answer.get("is_correct") or answer.get("correct"):
                stat["correct"] += 1
    question_ids = []
    for stat in question_stats.values():
        try:
            question_ids.append(int(stat["question_id"]))
        except (TypeError, ValueError):
            continue
    question_map = (
        {q.id: q.stem for q in db.query(Question).filter(Question.id.in_(question_ids)).all()}
        if question_ids
        else {}
    )
    questions = [
        {
            **stat,
            "stem": question_map.get(int(stat["question_id"]), "") if stat["question_id"] is not None else "",
            "accuracy": round(stat["correct"] / stat["total"], 4) if stat["total"] else 0.0,
        }
        for stat in question_stats.values()
    ]
    return ok(
        request,
        {
            "attempt_count": len(attempts),
            "participant_count": len(participants),
            "completed_count": sum(1 for item in attempts if item.status == "submitted"),
            "average_score": round(sum(scores) / len(scores), 2) if scores else 0.0,
            "pass_count": sum(1 for item in attempts if item.passed),
            "questions": sorted(questions, key=lambda item: str(item["question_id"])),
        },
    )


@router.get("/admin/statistics/places")
def statistics_places(request: Request, db: Session = Depends(get_db), _user: User = Depends(STAT_READ)):
    rows = db.query(Place).all()
    by_status: dict[str, int] = {}
    by_disaster: dict[int, int] = {}
    by_category: dict[int, int] = {}
    by_operation: dict[str, int] = {}
    for row in rows:
        by_status[row.status] = by_status.get(row.status, 0) + 1
        operation = row.operation_status or "open"
        by_operation[operation] = by_operation.get(operation, 0) + 1
        if row.disaster_id is not None:
            by_disaster[row.disaster_id] = by_disaster.get(row.disaster_id, 0) + 1
        if row.category_id is not None:
            by_category[row.category_id] = by_category.get(row.category_id, 0) + 1
    disaster_names = {d.id: d.name for d in db.query(Disaster).all()}
    category_names = {c.id: c.name for c in db.query(PlaceCategory).all()}
    return ok(
        request,
        {
            "total": len(rows),
            "by_status": by_status,
            "by_operation_status": by_operation,
            "by_disaster": [
                {"disaster_id": k, "count": v, "disaster_name": disaster_names.get(k, "")}
                for k, v in by_disaster.items()
            ],
            "by_category": [
                {"category_id": k, "count": v, "category_name": category_names.get(k, "")}
                for k, v in by_category.items()
            ],
        },
    )


@router.get("/admin/statistics/export")
def statistics_export(
    request: Request,
    format: str = Query(default="csv"),
    db: Session = Depends(get_db),
    user: User = Depends(STAT_READ),
):
    if format not in ("csv", "xlsx"):
        raise BadRequestError("导出格式仅支持 csv 或 xlsx", "VALIDATION_ERROR")
    from app.services.civic_export import build_table_response

    headers = ["指标", "数值"]
    overview = {
        "内容总数": db.query(func.count(Content.id)).scalar() or 0,
        "已发布内容": db.query(func.count(Content.id)).filter(Content.status == "published").scalar() or 0,
        "注册用户": db.query(func.count(User.id)).filter(User.user_type == "public").scalar() or 0,
        "答题次数": db.query(func.count(QuizAttempt.id)).scalar() or 0,
        "反馈数": db.query(func.count(Feedback.id)).scalar() or 0,
        "场所数": db.query(func.count(Place.id)).scalar() or 0,
    }
    log_operation(db, request, user, "statistics.export", "statistics", None, detail={"format": format})
    db.commit()
    return build_table_response(headers, [[k, str(v)] for k, v in overview.items()], format, "statistics")


# ---------------- 用户管理 ----------------
class AdminUserIn(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    nickname: str = Field(default="", max_length=64)
    phone: Optional[str] = Field(default=None, max_length=32)
    user_type: str = Field(default="admin")
    status: str = Field(default="active")
    role_ids: List[int] = Field(default_factory=list)


class AdminUserUpdate(BaseModel):
    password: Optional[str] = Field(default=None, min_length=6, max_length=128)
    nickname: Optional[str] = Field(default=None, max_length=64)
    phone: Optional[str] = Field(default=None, max_length=32)
    user_type: Optional[str] = None
    status: Optional[str] = None
    role_ids: Optional[List[int]] = None


class UserStatusIn(BaseModel):
    status: str


def _user_dict(user: User, roles: Optional[List[Role]] = None) -> dict:
    role_rows = roles if roles is not None else list(user.roles or [])
    return {
        "id": user.id,
        "username": user.username,
        "phone": user.phone,
        "nickname": user.nickname,
        "avatar_url": user.avatar_url,
        "user_type": user.user_type,
        "status": user.status,
        "role_ids": [role.id for role in role_rows],
        "roles": [{"id": role.id, "code": role.code, "name": role.name} for role in role_rows],
        "created_at": user.created_at,
        "updated_at": user.updated_at,
    }


def _resolve_roles(db: Session, role_ids: List[int]) -> List[Role]:
    if not role_ids:
        return []
    roles = db.query(Role).filter(Role.id.in_(role_ids)).all()
    found = {role.id for role in roles}
    missing = [rid for rid in role_ids if rid not in found]
    if missing:
        raise BadRequestError(f"角色不存在：{missing}", "VALIDATION_ERROR")
    return roles


@router.get("/admin/users")
def admin_users(
    request: Request,
    status: Optional[str] = None,
    role_id: Optional[int] = None,
    keyword: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(USER_MANAGE),
):
    query = db.query(User)
    if status:
        query = query.filter(User.status == status)
    if role_id is not None:
        query = query.filter(User.roles.any(Role.id == role_id))
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(or_(User.username.like(like), User.nickname.like(like), User.phone.like(like)))
    total = query.count()
    rows = query.order_by(User.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return ok(request, page_data([_user_dict(row) for row in rows], page, page_size, total))


@router.post("/admin/users", status_code=201)
def admin_user_create(
    request: Request,
    payload: AdminUserIn,
    db: Session = Depends(get_db),
    operator: User = Depends(USER_MANAGE),
):
    if payload.user_type not in ("admin", "public"):
        raise BadRequestError("用户类型不正确", "VALIDATION_ERROR")
    if payload.status not in ("active", "disabled"):
        raise BadRequestError("用户状态不正确", "VALIDATION_ERROR")
    roles = _resolve_roles(db, payload.role_ids)
    if payload.user_type == "admin" and not roles:
        raise BadRequestError("后台用户至少需要一个角色", "VALIDATION_ERROR")
    exists = db.query(User).filter(User.username == payload.username).first()
    if exists:
        raise ConflictError("用户名已存在", "CONFLICT")
    if payload.phone:
        if db.query(User).filter(User.phone == payload.phone).first():
            raise ConflictError("手机号已存在", "CONFLICT")
    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        nickname=payload.nickname or payload.username,
        phone=payload.phone or None,
        user_type=payload.user_type,
        status=payload.status,
        roles=roles,
    )
    db.add(user)
    db.flush()
    log_operation(db, request, operator, "user.create", "user", user.id)
    db.commit()
    db.refresh(user)
    return ok(request, _user_dict(user), status_code=201)


@router.get("/admin/users/{user_id}")
def admin_user_detail(request: Request, user_id: int, db: Session = Depends(get_db), _user: User = Depends(USER_MANAGE)):
    user = get_or_404(db, User, user_id, "用户不存在")
    data = _user_dict(user)
    learning = (
        db.query(LearningRecord, Content.title)
        .outerjoin(Content, Content.id == LearningRecord.content_id)
        .filter(LearningRecord.user_id == user_id)
        .order_by(LearningRecord.updated_at.desc())
        .all()
    )
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.created_at.desc())
        .all()
    )
    feedbacks = (
        db.query(Feedback)
        .filter(Feedback.user_id == user_id)
        .order_by(Feedback.created_at.desc())
        .all()
    )
    data["learning_records"] = [
        {
            "id": row.id,
            "content_id": row.content_id,
            "content_title": title or "",
            "progress": row.progress,
            "duration_seconds": row.duration_seconds,
            "updated_at": row.updated_at,
        }
        for row, title in learning[:20]
    ]
    data["quiz_attempts"] = [
        {
            "id": row.id,
            "activity_id": row.activity_id,
            "exam_id": row.exam_id,
            "score": row.score,
            "passed": row.passed,
            "created_at": row.created_at,
        }
        for row in attempts[:20]
    ]
    data["feedbacks"] = [
        {
            "id": row.id,
            "content": row.content,
            "status": row.status,
            "reply": row.reply,
            "created_at": row.created_at,
        }
        for row in feedbacks[:20]
    ]
    data["summary"] = {
        "learning_count": len(learning),
        "quiz_attempt_count": len(attempts),
        "quiz_passed_count": sum(1 for row in attempts if row.passed),
        "feedback_count": len(feedbacks),
    }
    return ok(request, data)


@router.put("/admin/users/{user_id}")
def admin_user_update(
    request: Request,
    user_id: int,
    payload: AdminUserUpdate,
    db: Session = Depends(get_db),
    operator: User = Depends(USER_MANAGE),
):
    user = get_or_404(db, User, user_id, "用户不存在")
    if payload.user_type is not None and payload.user_type not in ("admin", "public"):
        raise BadRequestError("用户类型不正确", "VALIDATION_ERROR")
    if payload.status is not None and payload.status not in ("active", "disabled"):
        raise BadRequestError("用户状态不正确", "VALIDATION_ERROR")
    if payload.status == "disabled" and user.id == operator.id:
        raise ConflictError("不能停用当前登录账号", "CONFLICT")
    if payload.phone is not None:
        phone = payload.phone or None
        if phone:
            dup = db.query(User).filter(User.phone == phone, User.id != user.id).first()
            if dup:
                raise ConflictError("手机号已存在", "CONFLICT")
        user.phone = phone
    if payload.role_ids is not None:
        if user.id == operator.id and user.user_type == "admin" and not payload.role_ids:
            raise ConflictError("不能移除当前登录账号的全部角色", "CONFLICT")
        user.roles = _resolve_roles(db, payload.role_ids)
    if payload.password:
        user.password_hash = hash_password(payload.password)
    updates = payload.model_dump(exclude_unset=True, exclude={"password", "phone", "role_ids"})
    apply_updates(user, updates)
    log_operation(db, request, operator, "user.update", "user", user.id)
    db.commit()
    db.refresh(user)
    return ok(request, _user_dict(user))


@router.delete("/admin/users/{user_id}")
def admin_user_delete(
    request: Request,
    user_id: int,
    db: Session = Depends(get_db),
    operator: User = Depends(USER_MANAGE),
):
    user = get_or_404(db, User, user_id, "用户不存在")
    if user.id == operator.id:
        raise ConflictError("不能删除当前登录账号", "CONFLICT")
    user.status = "disabled"
    log_operation(db, request, operator, "user.delete", "user", user.id)
    db.commit()
    return ok(request, _user_dict(user))


@router.patch("/admin/users/{user_id}/status")
def admin_user_status(
    request: Request,
    user_id: int,
    payload: UserStatusIn,
    db: Session = Depends(get_db),
    operator: User = Depends(USER_MANAGE),
):
    if payload.status not in ("active", "disabled"):
        raise BadRequestError("用户状态不正确", "VALIDATION_ERROR")
    user = get_or_404(db, User, user_id, "用户不存在")
    if payload.status == "disabled" and user.id == operator.id:
        raise ConflictError("不能停用当前登录账号", "CONFLICT")
    user.status = payload.status
    log_operation(db, request, operator, "user.status", "user", user.id, detail={"status": payload.status})
    db.commit()
    return ok(request, _user_dict(user))


# ---------------- 角色与权限 ----------------
class RoleIn(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=255)
    permission_codes: List[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=64)
    description: Optional[str] = Field(default=None, max_length=255)
    permission_codes: Optional[List[str]] = None


def _role_dict(role: Role) -> dict:
    return {
        "id": role.id,
        "code": role.code,
        "name": role.name,
        "description": role.description,
        "is_system": role.is_system,
        "permission_codes": sorted(p.code for p in (role.permissions or [])),
        "user_count": len(role.users or []),
        "created_at": role.created_at,
        "updated_at": role.updated_at,
    }


def _resolve_permissions(db: Session, codes: List[str]) -> List[Permission]:
    if not codes:
        return []
    rows = db.query(Permission).filter(Permission.code.in_(codes)).all()
    found = {p.code for p in rows}
    missing = [code for code in codes if code not in found]
    if missing:
        raise BadRequestError(f"权限编码不存在：{missing}", "VALIDATION_ERROR")
    return rows


@router.get("/admin/roles")
def admin_roles(request: Request, db: Session = Depends(get_db), _user: User = Depends(ROLE_MANAGE)):
    roles = db.query(Role).order_by(Role.id.asc()).all()
    return ok(request, {"items": [_role_dict(role) for role in roles], "total": len(roles)})


@router.post("/admin/roles", status_code=201)
def admin_role_create(
    request: Request,
    payload: RoleIn,
    db: Session = Depends(get_db),
    operator: User = Depends(ROLE_MANAGE),
):
    if db.query(Role).filter(Role.code == payload.code).first():
        raise ConflictError("角色编码已存在", "CONFLICT")
    permissions = _resolve_permissions(db, payload.permission_codes)
    role = Role(
        code=payload.code,
        name=payload.name,
        description=payload.description,
        is_system=False,
        permissions=permissions,
    )
    db.add(role)
    db.flush()
    log_operation(db, request, operator, "role.create", "role", role.id)
    db.commit()
    db.refresh(role)
    return ok(request, _role_dict(role), status_code=201)


@router.get("/admin/roles/{role_id}")
def admin_role_detail(request: Request, role_id: int, db: Session = Depends(get_db), _user: User = Depends(ROLE_MANAGE)):
    role = get_or_404(db, Role, role_id, "角色不存在")
    return ok(request, _role_dict(role))


@router.put("/admin/roles/{role_id}")
def admin_role_update(
    request: Request,
    role_id: int,
    payload: RoleUpdate,
    db: Session = Depends(get_db),
    operator: User = Depends(ROLE_MANAGE),
):
    role = get_or_404(db, Role, role_id, "角色不存在")
    if payload.name is not None:
        role.name = payload.name
    if payload.description is not None:
        role.description = payload.description
    if payload.permission_codes is not None:
        role.permissions = _resolve_permissions(db, payload.permission_codes)
    log_operation(db, request, operator, "role.update", "role", role.id)
    db.commit()
    db.refresh(role)
    return ok(request, _role_dict(role))


@router.delete("/admin/roles/{role_id}")
def admin_role_delete(
    request: Request,
    role_id: int,
    db: Session = Depends(get_db),
    operator: User = Depends(ROLE_MANAGE),
):
    role = get_or_404(db, Role, role_id, "角色不存在")
    if role.is_system:
        raise ConflictError("系统内置角色不能删除", "CONFLICT")
    if role.users:
        raise ConflictError("角色已绑定用户，不能删除", "CONFLICT")
    db.delete(role)
    log_operation(db, request, operator, "role.delete", "role", role_id)
    db.commit()
    return ok(request, {"id": role_id, "deleted": True})


# ---------------- 菜单、配置、字典 ----------------
def _default_menus() -> List[dict]:
    return [
        {"key": "stats", "name": "数据看板", "path": "/admin.html#stats", "permission": "statistics:read", "children": []},
        {
            "key": "cms",
            "name": "科普内容",
            "path": "/admin.html#cms",
            "permission": "cms:content:read",
            "children": [
                {"key": "cms-contents", "name": "内容与案例", "path": "/admin.html#cms/contents", "permission": "cms:content:read"},
                {"key": "cms-taxonomy", "name": "灾种与分类", "path": "/admin.html#cms/taxonomy", "permission": "cms:taxonomy:manage"},
            ],
        },
        {
            "key": "content",
            "name": "内容运营",
            "path": "/admin.html#content",
            "permission": "cms:promotion:manage",
            "children": [
                {"key": "content-banners", "name": "轮播图", "path": "/admin.html#content/banners", "permission": "cms:promotion:manage"},
                {"key": "content-news", "name": "资讯公告", "path": "/admin.html#content/news", "permission": "cms:promotion:manage"},
                {"key": "content-columns", "name": "宣传栏目", "path": "/admin.html#content/columns", "permission": "cms:promotion:manage"},
                {"key": "content-activities", "name": "线下活动", "path": "/admin.html#content/activities", "permission": "cms:promotion:manage"},
            ],
        },
        {"key": "media", "name": "媒体库", "path": "/admin.html#media", "permission": "file:manage", "children": []},
        {
            "key": "places",
            "name": "科普场所",
            "path": "/admin.html#places",
            "permission": "place:place:manage",
            "children": [
                {"key": "place-list", "name": "避难场所", "path": "/admin.html#places/places", "permission": "place:place:manage"},
                {"key": "place-categories", "name": "场所分类", "path": "/admin.html#places/categories", "permission": "place:place:manage"},
            ],
        },
        {
            "key": "quiz",
            "name": "答题题库",
            "path": "/admin.html#quiz",
            "permission": "quiz:manage",
            "children": [
                {"key": "quiz-questions", "name": "题库", "path": "/admin.html#quiz/questions", "permission": "quiz:manage"},
                {"key": "quiz-exams", "name": "试卷", "path": "/admin.html#quiz/exams", "permission": "quiz:manage"},
                {"key": "quiz-activities", "name": "答题活动", "path": "/admin.html#quiz/activities", "permission": "quiz:manage"},
                {"key": "quiz-attempts", "name": "答题记录", "path": "/admin.html#quiz/attempts", "permission": "quiz:manage"},
                {"key": "quiz-rules", "name": "规则配置", "path": "/admin.html#quiz/rules", "permission": "quiz:manage"},
            ],
        },
        {
            "key": "growth",
            "name": "用户与反馈",
            "path": "/admin.html#growth",
            "permission": "feedback:manage",
            "children": [
                {"key": "growth-feedback", "name": "意见反馈", "path": "/admin.html#growth/feedback", "permission": "feedback:manage"},
                {"key": "growth-rules", "name": "积分规则", "path": "/admin.html#growth/rules", "permission": "statistics:read"},
                {"key": "growth-ledgers", "name": "积分流水与调整", "path": "/admin.html#growth/ledgers", "permission": "statistics:read"},
                {"key": "growth-badges", "name": "勋章管理", "path": "/admin.html#growth/badges", "permission": "statistics:read"},
                {"key": "growth-records", "name": "学习记录", "path": "/admin.html#growth/records", "permission": "statistics:read"},
            ],
        },
        {
            "key": "system",
            "name": "系统管理",
            "path": "/admin.html#system",
            "permission": "system:user:manage",
            "children": [
                {"key": "system-users", "name": "用户管理", "path": "/admin.html#system/users", "permission": "system:user:manage"},
                {"key": "system-roles", "name": "角色权限", "path": "/admin.html#system/roles", "permission": "system:role:manage"},
                {"key": "system-menus", "name": "菜单管理", "path": "/admin.html#system/menus", "permission": "system:config:manage"},
                {"key": "system-configs", "name": "系统配置", "path": "/admin.html#system/configs", "permission": "system:config:manage"},
                {"key": "system-dicts", "name": "数据字典", "path": "/admin.html#system/dicts", "permission": "system:config:manage"},
                {"key": "system-share", "name": "分享配置", "path": "/admin.html#system/share", "permission": "system:config:manage"},
                {"key": "system-logs", "name": "系统日志", "path": "/admin.html#system/logs", "permission": "system:log:read"},
            ],
        },
    ]


def _filter_menus(nodes: List[dict], user: User) -> List[dict]:
    result = []
    for node in nodes:
        children = _filter_menus(node.get("children") or [], user)
        required = node.get("permission")
        if required and not user.has_permission(required):
            continue
        item = {**node, "children": children}
        result.append(item)
    return result


@router.get("/admin/menus")
def admin_menus_get(request: Request, db: Session = Depends(get_db), user: User = Depends(ADMIN_ANY)):
    record = db.query(SystemConfig).filter(SystemConfig.key == "admin_menu_tree").first()
    tree = record.value if record and isinstance(record.value, list) and record.value else _default_menus()
    return ok(request, {"items": _filter_menus(tree, user), "tree": tree})


@router.put("/admin/menus")
def admin_menus_update(
    request: Request,
    payload: Any = Body(...),
    db: Session = Depends(get_db),
    operator: User = Depends(CONFIG_MANAGE),
):
    tree = payload.get("items", payload.get("tree")) if isinstance(payload, dict) else payload
    if not isinstance(tree, list):
        raise BadRequestError("菜单数据必须为数组", "VALIDATION_ERROR")
    record = db.query(SystemConfig).filter(SystemConfig.key == "admin_menu_tree").first()
    if record is None:
        record = SystemConfig(key="admin_menu_tree", value=tree, description="后台菜单树")
        db.add(record)
    else:
        record.value = tree
        record.updated_by = operator.id
    log_operation(db, request, operator, "menu.update", "menu", None)
    db.commit()
    return ok(request, {"items": tree})


class ConfigIn(BaseModel):
    key: str = Field(min_length=1, max_length=128)
    value: Any = None
    description: str = Field(default="", max_length=255)


def _config_dict(record: SystemConfig) -> dict:
    sensitive = _is_sensitive(record.key)
    return {
        "id": record.id,
        "key": record.key,
        "value": "******" if sensitive else record.value,
        "sensitive": sensitive,
        "description": record.description,
        "updated_by": record.updated_by,
        "updated_at": record.updated_at,
    }


@router.get("/admin/configs")
def admin_configs_get(request: Request, db: Session = Depends(get_db), _user: User = Depends(CONFIG_MANAGE)):
    rows = db.query(SystemConfig).order_by(SystemConfig.id.asc()).all()
    items = [_config_dict(row) for row in rows]
    values = {item["key"]: item["value"] for item in items}
    return ok(request, {"items": items, "values": values})


@router.put("/admin/configs")
def admin_configs_update(
    request: Request,
    payload: Any = Body(...),
    db: Session = Depends(get_db),
    operator: User = Depends(CONFIG_MANAGE),
):
    entries: List[dict] = []
    if isinstance(payload, list):
        entries = payload
    elif isinstance(payload, dict) and isinstance(payload.get("items"), list):
        entries = payload["items"]
    elif isinstance(payload, dict):
        if "key" in payload:
            entries = [payload]
        else:
            entries = [{"key": k, "value": v} for k, v in payload.items() if k != "description"]
    if not entries:
        raise BadRequestError("配置内容不能为空", "VALIDATION_ERROR")
    result = []
    for entry in entries:
        if not isinstance(entry, dict) or not entry.get("key"):
            raise BadRequestError("配置项缺少 key", "VALIDATION_ERROR")
        key = str(entry["key"])[:128]
        value = entry.get("value")
        record = db.query(SystemConfig).filter(SystemConfig.key == key).first()
        if record is None:
            record = SystemConfig(key=key, value=value, description=str(entry.get("description", ""))[:255])
            db.add(record)
        else:
            if not (_is_sensitive(key) and value == "******"):
                record.value = value
            if entry.get("description") is not None:
                record.description = str(entry["description"])[:255]
        record.updated_by = operator.id
        record.updated_at = utcnow()
        db.flush()
        result.append(_config_dict(record))
    log_operation(db, request, operator, "config.update", "config", None, detail={"keys": [r["key"] for r in result]})
    db.commit()
    return ok(request, {"items": result})


class DictTypeIn(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=255)


def _dict_type_dict(db: Session, dtype: DictType) -> dict:
    items = db.query(DictItem).filter(DictItem.dict_id == dtype.id).order_by(DictItem.sort_order.asc(), DictItem.id.asc()).all()
    return {
        "id": dtype.id,
        "code": dtype.code,
        "name": dtype.name,
        "description": dtype.description,
        "created_at": dtype.created_at,
        "items": [
            {
                "id": item.id,
                "dict_id": item.dict_id,
                "label": item.label,
                "value": item.value,
                "sort_order": item.sort_order,
                "enabled": item.enabled,
            }
            for item in items
        ],
    }


@router.get("/admin/dicts")
def admin_dicts_list(request: Request, db: Session = Depends(get_db), _user: User = Depends(CONFIG_MANAGE)):
    rows = db.query(DictType).order_by(DictType.id.asc()).all()
    return ok(request, {"items": [_dict_type_dict(db, row) for row in rows], "total": len(rows)})


@router.post("/admin/dicts", status_code=201)
def admin_dict_create(
    request: Request,
    payload: DictTypeIn,
    db: Session = Depends(get_db),
    operator: User = Depends(CONFIG_MANAGE),
):
    if db.query(DictType).filter(DictType.code == payload.code).first():
        raise ConflictError("字典类型编码已存在", "CONFLICT")
    dtype = DictType(code=payload.code, name=payload.name, description=payload.description)
    db.add(dtype)
    db.flush()
    log_operation(db, request, operator, "dict.create", "dict", dtype.id)
    db.commit()
    db.refresh(dtype)
    return ok(request, _dict_type_dict(db, dtype), status_code=201)


@router.get("/admin/dicts/{dict_id}/items")
def admin_dict_items(request: Request, dict_id: int, db: Session = Depends(get_db), _user: User = Depends(CONFIG_MANAGE)):
    dtype = get_or_404(db, DictType, dict_id, "字典类型不存在")
    return ok(request, _dict_type_dict(db, dtype))


@router.put("/admin/dicts/{dict_id}/items")
def admin_dict_items_update(
    request: Request,
    dict_id: int,
    payload: Any = Body(...),
    db: Session = Depends(get_db),
    operator: User = Depends(CONFIG_MANAGE),
):
    dtype = get_or_404(db, DictType, dict_id, "字典类型不存在")
    entries = payload if isinstance(payload, list) else (payload.get("items") if isinstance(payload, dict) else None)
    if not isinstance(entries, list):
        raise BadRequestError("字典项必须为数组", "VALIDATION_ERROR")
    db.query(DictItem).filter(DictItem.dict_id == dtype.id).delete(synchronize_session=False)
    seen = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise BadRequestError("字典项格式不正确", "VALIDATION_ERROR")
        label = str(entry.get("label", "")).strip()
        value = str(entry.get("value", "")).strip()
        if not label or not value:
            raise BadRequestError("字典项 label 与 value 不能为空", "VALIDATION_ERROR")
        if value in seen:
            raise BadRequestError("字典项 value 重复", "VALIDATION_ERROR")
        seen.add(value)
        db.add(
            DictItem(
                dict_id=dtype.id,
                label=label[:64],
                value=value[:64],
                sort_order=int(entry.get("sort_order", index)),
                enabled=bool(entry.get("enabled", True)),
            )
        )
    log_operation(db, request, operator, "dict.items.update", "dict", dtype.id)
    db.commit()
    return ok(request, _dict_type_dict(db, dtype))


@router.delete("/admin/dicts/{dict_id}/items")
def admin_dict_items_delete(
    request: Request,
    dict_id: int,
    item_id: Optional[int] = None,
    db: Session = Depends(get_db),
    operator: User = Depends(CONFIG_MANAGE),
):
    dtype = get_or_404(db, DictType, dict_id, "字典类型不存在")
    if item_id is not None:
        item = db.query(DictItem).filter(DictItem.id == item_id, DictItem.dict_id == dtype.id).first()
        if item is None:
            raise NotFoundError("字典项不存在")
        db.delete(item)
        log_operation(db, request, operator, "dict.item.delete", "dict", dtype.id, detail={"item_id": item_id})
    else:
        db.query(DictItem).filter(DictItem.dict_id == dtype.id).delete(synchronize_session=False)
        db.delete(dtype)
        log_operation(db, request, operator, "dict.delete", "dict", dict_id)
    db.commit()
    return ok(request, {"id": dict_id, "deleted": True})


# ---------------- 日志 ----------------
@router.get("/admin/logs/operation")
def admin_operation_logs(
    request: Request,
    operator: Optional[str] = None,
    action: Optional[str] = None,
    resource: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(LOG_READ),
):
    query = db.query(OperationLog)
    if operator:
        query = query.filter(OperationLog.operator_name.like(f"%{operator}%"))
    if action:
        query = query.filter(OperationLog.action.like(f"%{action}%"))
    if resource:
        query = query.filter(OperationLog.resource_type.like(f"%{resource}%"))
    start_at = _parse_time(start_time, "start_time")
    end_at = _parse_time(end_time, "end_time")
    if start_at is not None:
        query = query.filter(OperationLog.created_at >= start_at)
    if end_at is not None:
        query = query.filter(OperationLog.created_at <= end_at)
    total = query.count()
    rows = query.order_by(OperationLog.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    items = [
        {
            "id": row.id,
            "operator_id": row.operator_id,
            "operator_name": row.operator_name,
            "action": row.action,
            "resource_type": row.resource_type,
            "resource_id": row.resource_id,
            "method": row.method,
            "path": row.path,
            "request_id": row.request_id,
            "ip": row.ip,
            "result": row.result,
            "detail": row.detail,
            "created_at": row.created_at,
        }
        for row in rows
    ]
    return ok(request, page_data(items, page, page_size, total))


@router.get("/admin/logs/login")
def admin_login_logs(
    request: Request,
    account: Optional[str] = None,
    ip: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(LOG_READ),
):
    query = db.query(LoginLog)
    if account:
        query = query.filter(LoginLog.account.like(f"%{account}%"))
    if ip:
        query = query.filter(LoginLog.ip.like(f"%{ip}%"))
    start_at = _parse_time(start_time, "start_time")
    end_at = _parse_time(end_time, "end_time")
    if start_at is not None:
        query = query.filter(LoginLog.created_at >= start_at)
    if end_at is not None:
        query = query.filter(LoginLog.created_at <= end_at)
    total = query.count()
    rows = query.order_by(LoginLog.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    items = [
        {
            "id": row.id,
            "user_id": row.user_id,
            "account": row.account,
            "success": row.success,
            "failure_reason": row.failure_reason,
            "ip": row.ip,
            "user_agent": row.user_agent,
            "created_at": row.created_at,
        }
        for row in rows
    ]
    return ok(request, page_data(items, page, page_size, total))
