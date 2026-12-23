"""后台内容资源库、审核发布、轮播与宣传活动接口。"""
from typing import Optional

from fastapi import APIRouter, Body, Depends, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.civic_schemas import (
    ActivityIn,
    ActivityOut,
    ActivityUpdate,
    BannerIn,
    BannerOut,
    BannerUpdate,
    CategoryIn,
    CategoryOut,
    CategoryUpdate,
    ContentIn,
    ContentOut,
    ContentReviewIn,
    ContentStatusUpdate,
    ContentUpdate,
    DisasterIn,
    DisasterOut,
    DisasterUpdate,
)
from app.core.db import get_db
from app.core.deps import require_any_permission, require_permission
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.core.responses import ok, page_data
from app.core.utils import utcnow
from app.models.civic import Activity, Banner, Category, Content, Disaster, User
from app.services.audit import log_operation
from app.services.civic_common import apply_sort, apply_updates, get_or_404, paginate

router = APIRouter()

CONTENT_READ = require_any_permission("cms:content:read", "cms:taxonomy:manage", "cms:content:review")
CONTENT_WRITE = require_permission("cms:content:write")
CONTENT_REVIEW = require_permission("cms:content:review")
TAXONOMY_MANAGE = require_permission("cms:taxonomy:manage")
PROMOTION_MANAGE = require_permission("cms:promotion:manage")


class SubmitReviewIn(BaseModel):
    comment: str = Field(default="", max_length=1000)


def _content_dict(content: Content, disaster_names=None, category_names=None) -> dict:
    data = ContentOut.model_validate(content).model_dump()
    if disaster_names is not None:
        data["disaster_name"] = disaster_names.get(content.disaster_id) if content.disaster_id else None
    if category_names is not None:
        data["category_name"] = category_names.get(content.category_id) if content.category_id else None
    return data


def _validate_taxonomy_refs(db: Session, disaster_id, category_id) -> None:
    if disaster_id is not None and db.get(Disaster, disaster_id) is None:
        raise BadRequestError("灾种不存在", "VALIDATION_ERROR")
    if category_id is not None and db.get(Category, category_id) is None:
        raise BadRequestError("科普分类不存在", "VALIDATION_ERROR")


def _validate_time_range(start_at, end_at) -> None:
    if start_at is not None and end_at is not None and end_at <= start_at:
        raise BadRequestError("结束时间必须晚于开始时间", "VALIDATION_ERROR")


# ---------- 灾种 ----------
@router.get("/disasters")
def admin_disasters(
    request: Request,
    enabled: Optional[bool] = Query(None),
    user: User = Depends(CONTENT_READ),
    db: Session = Depends(get_db),
):
    query = db.query(Disaster)
    if enabled is not None:
        query = query.filter(Disaster.enabled.is_(enabled))
    rows = query.order_by(Disaster.sort_order.asc(), Disaster.id.asc()).all()
    return ok(request, [DisasterOut.model_validate(row).model_dump() for row in rows])


@router.post("/disasters")
def admin_disaster_create(
    payload: DisasterIn,
    request: Request,
    user: User = Depends(TAXONOMY_MANAGE),
    db: Session = Depends(get_db),
):
    if db.query(Disaster).filter(Disaster.code == payload.code).first() is not None:
        raise ConflictError("灾种编码已存在")
    row = Disaster(**payload.model_dump())
    db.add(row)
    db.flush()
    log_operation(db, request, user, "disaster.create", "disaster", row.id, detail={"code": row.code})
    db.commit()
    db.refresh(row)
    return ok(request, DisasterOut.model_validate(row).model_dump(), status_code=201)


@router.get("/disasters/{disaster_id}")
def admin_disaster_detail(
    disaster_id: int,
    request: Request,
    user: User = Depends(CONTENT_READ),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Disaster, disaster_id, "灾种")
    return ok(request, DisasterOut.model_validate(row).model_dump())


@router.put("/disasters/{disaster_id}")
def admin_disaster_update(
    disaster_id: int,
    payload: DisasterUpdate,
    request: Request,
    user: User = Depends(TAXONOMY_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Disaster, disaster_id, "灾种")
    apply_updates(row, payload)
    log_operation(db, request, user, "disaster.update", "disaster", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, DisasterOut.model_validate(row).model_dump())


@router.delete("/disasters/{disaster_id}")
def admin_disaster_delete(
    disaster_id: int,
    request: Request,
    user: User = Depends(TAXONOMY_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Disaster, disaster_id, "灾种")
    row.enabled = False
    log_operation(db, request, user, "disaster.disable", "disaster", row.id)
    db.commit()
    return Response(status_code=204)


# ---------- 科普分类 ----------
@router.get("/categories")
def admin_categories(
    request: Request,
    disaster_id: Optional[int] = Query(None),
    user: User = Depends(CONTENT_READ),
    db: Session = Depends(get_db),
):
    query = db.query(Category)
    if disaster_id is not None:
        query = query.filter(Category.disaster_id == disaster_id)
    rows = query.order_by(Category.sort_order.asc(), Category.id.asc()).all()
    return ok(request, [CategoryOut.model_validate(row).model_dump() for row in rows])


@router.post("/categories")
def admin_category_create(
    payload: CategoryIn,
    request: Request,
    user: User = Depends(TAXONOMY_MANAGE),
    db: Session = Depends(get_db),
):
    if db.query(Category).filter(Category.code == payload.code).first() is not None:
        raise ConflictError("分类编码已存在")
    _validate_taxonomy_refs(db, payload.disaster_id, None)
    row = Category(**payload.model_dump())
    db.add(row)
    db.flush()
    log_operation(db, request, user, "category.create", "category", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, CategoryOut.model_validate(row).model_dump(), status_code=201)


@router.get("/categories/{category_id}")
def admin_category_detail(
    category_id: int,
    request: Request,
    user: User = Depends(CONTENT_READ),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Category, category_id, "科普分类")
    return ok(request, CategoryOut.model_validate(row).model_dump())


@router.put("/categories/{category_id}")
def admin_category_update(
    category_id: int,
    payload: CategoryUpdate,
    request: Request,
    user: User = Depends(TAXONOMY_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Category, category_id, "科普分类")
    data = payload.model_dump(exclude_unset=True)
    if "disaster_id" in data:
        _validate_taxonomy_refs(db, data["disaster_id"], None)
    apply_updates(row, payload)
    log_operation(db, request, user, "category.update", "category", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, CategoryOut.model_validate(row).model_dump())


@router.delete("/categories/{category_id}")
def admin_category_delete(
    category_id: int,
    request: Request,
    user: User = Depends(TAXONOMY_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Category, category_id, "科普分类")
    used = db.query(func.count(Content.id)).filter(Content.category_id == row.id).scalar() or 0
    if used:
        raise ConflictError("分类已关联内容，禁止删除")
    db.delete(row)
    log_operation(db, request, user, "category.delete", "category", category_id)
    db.commit()
    return Response(status_code=204)


# ---------- 内容管理 ----------
@router.get("/contents")
def admin_contents(
    request: Request,
    status: Optional[str] = Query(None),
    disaster_id: Optional[int] = Query(None),
    category_id: Optional[int] = Query(None),
    content_type: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None, max_length=100),
    sort: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: User = Depends(CONTENT_READ),
    db: Session = Depends(get_db),
):
    query = db.query(Content)
    if status:
        query = query.filter(Content.status == status)
    if disaster_id is not None:
        query = query.filter(Content.disaster_id == disaster_id)
    if category_id is not None:
        query = query.filter(Content.category_id == category_id)
    if content_type:
        query = query.filter(Content.content_type == content_type)
    if keyword:
        pattern = f"%{keyword.strip()}%"
        query = query.filter(or_(Content.title.ilike(pattern), Content.summary.ilike(pattern)))
    query = apply_sort(
        query,
        sort,
        {
            "created_at": Content.created_at,
            "updated_at": Content.updated_at,
            "published_at": Content.published_at,
            "id": Content.id,
        },
        Content.id.desc(),
    )
    items, total = paginate(query, page, page_size)
    disasters = {d.id: d.name for d in db.query(Disaster).all()}
    categories = {c.id: c.name for c in db.query(Category).all()}
    rows = [_content_dict(item, disasters, categories) for item in items]
    return ok(request, page_data(rows, page, page_size, total))


@router.post("/contents")
def admin_content_create(
    payload: ContentIn,
    request: Request,
    user: User = Depends(CONTENT_WRITE),
    db: Session = Depends(get_db),
):
    _validate_taxonomy_refs(db, payload.disaster_id, payload.category_id)
    row = Content(**payload.model_dump(), status="draft", author_id=user.id)
    db.add(row)
    db.flush()
    log_operation(db, request, user, "content.create", "content", row.id, detail={"title": row.title})
    db.commit()
    db.refresh(row)
    return ok(request, _content_dict(row), status_code=201)


@router.get("/content-reviews")
def admin_content_reviews(
    request: Request,
    status: Optional[str] = Query(None),
    disaster_id: Optional[int] = Query(None),
    keyword: Optional[str] = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: User = Depends(require_any_permission("cms:content:review", "cms:content:read")),
    db: Session = Depends(get_db),
):
    query = db.query(Content)
    if status:
        query = query.filter(Content.status == status)
    if disaster_id is not None:
        query = query.filter(Content.disaster_id == disaster_id)
    if keyword:
        pattern = f"%{keyword.strip()}%"
        query = query.filter(or_(Content.title.ilike(pattern), Content.summary.ilike(pattern)))
    query = query.order_by(Content.updated_at.desc(), Content.id.desc())
    items, total = paginate(query, page, page_size)
    disasters = {d.id: d.name for d in db.query(Disaster).all()}
    categories = {c.id: c.name for c in db.query(Category).all()}
    rows = [_content_dict(item, disasters, categories) for item in items]
    return ok(request, page_data(rows, page, page_size, total))


@router.get("/contents/{content_id}")
def admin_content_detail(
    content_id: int,
    request: Request,
    user: User = Depends(CONTENT_READ),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Content, content_id, "内容")
    disasters = {d.id: d.name for d in db.query(Disaster).all()}
    categories = {c.id: c.name for c in db.query(Category).all()}
    return ok(request, _content_dict(row, disasters, categories))


@router.put("/contents/{content_id}")
def admin_content_update(
    content_id: int,
    payload: ContentUpdate,
    request: Request,
    user: User = Depends(CONTENT_WRITE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Content, content_id, "内容")
    data = payload.model_dump(exclude_unset=True)
    _validate_taxonomy_refs(
        db,
        data.get("disaster_id", row.disaster_id),
        data.get("category_id", row.category_id),
    )
    apply_updates(row, payload)
    log_operation(db, request, user, "content.update", "content", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, _content_dict(row))


@router.delete("/contents/{content_id}")
def admin_content_delete(
    content_id: int,
    request: Request,
    user: User = Depends(CONTENT_WRITE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Content, content_id, "内容")
    row.status = "offline"
    row.offline_at = utcnow()
    log_operation(db, request, user, "content.archive", "content", row.id)
    db.commit()
    return Response(status_code=204)


@router.post("/contents/{content_id}/submit-review")
def admin_content_submit_review(
    content_id: int,
    request: Request,
    payload: Optional[SubmitReviewIn] = Body(default=None),
    user: User = Depends(CONTENT_WRITE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Content, content_id, "内容")
    if row.status not in ("draft", "rejected"):
        raise ConflictError("仅草稿或已驳回内容可提交审核", "INVALID_STATE_TRANSITION")
    row.status = "pending_review"
    row.review_comment = payload.comment if payload and payload.comment else None
    log_operation(db, request, user, "content.submit_review", "content", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, _content_dict(row))


@router.patch("/contents/{content_id}/review")
def admin_content_review(
    content_id: int,
    payload: ContentReviewIn,
    request: Request,
    user: User = Depends(CONTENT_REVIEW),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Content, content_id, "内容")
    if row.status != "pending_review":
        raise ConflictError("仅待审核内容可执行审核操作", "INVALID_STATE_TRANSITION")
    row.reviewer_id = user.id
    row.review_comment = payload.comment
    if payload.decision == "approve":
        row.status = "published"
        row.published_at = utcnow()
        row.offline_at = None
        action = "content.approve"
    else:
        row.status = "rejected"
        action = "content.reject"
    log_operation(db, request, user, action, "content", row.id, detail={"comment": payload.comment[:200]})
    db.commit()
    db.refresh(row)
    return ok(request, _content_dict(row))


@router.patch("/contents/{content_id}/status")
def admin_content_status(
    content_id: int,
    payload: ContentStatusUpdate,
    request: Request,
    user: User = Depends(CONTENT_REVIEW),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Content, content_id, "内容")
    target = payload.status
    if target not in ("published", "offline"):
        raise BadRequestError("仅支持 published 或 offline", "VALIDATION_ERROR")
    allowed = {
        "published": {"published", "offline"},
        "offline": {"published", "offline"},
    }
    if row.status not in allowed[target]:
        raise ConflictError("内容状态流转不合法", "INVALID_STATE_TRANSITION")
    row.status = target
    if target == "published":
        row.published_at = utcnow()
        row.offline_at = None
    else:
        row.offline_at = utcnow()
    log_operation(db, request, user, f"content.{target}", "content", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, _content_dict(row))


# ---------- 轮播 ----------
@router.get("/banners")
def admin_banners(
    request: Request,
    status: Optional[str] = Query(None),
    position: Optional[str] = Query(None),
    user: User = Depends(PROMOTION_MANAGE),
    db: Session = Depends(get_db),
):
    query = db.query(Banner)
    if status:
        query = query.filter(Banner.status == status)
    if position:
        query = query.filter(Banner.position == position)
    rows = query.order_by(Banner.sort_order.asc(), Banner.id.desc()).all()
    return ok(request, [BannerOut.model_validate(row).model_dump() for row in rows])


@router.post("/banners")
def admin_banner_create(
    payload: BannerIn,
    request: Request,
    user: User = Depends(PROMOTION_MANAGE),
    db: Session = Depends(get_db),
):
    _validate_time_range(payload.start_at, payload.end_at)
    row = Banner(**payload.model_dump())
    db.add(row)
    db.flush()
    log_operation(db, request, user, "banner.create", "banner", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, BannerOut.model_validate(row).model_dump(), status_code=201)


@router.get("/banners/{banner_id}")
def admin_banner_detail(
    banner_id: int,
    request: Request,
    user: User = Depends(PROMOTION_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Banner, banner_id, "轮播")
    return ok(request, BannerOut.model_validate(row).model_dump())


@router.put("/banners/{banner_id}")
def admin_banner_update(
    banner_id: int,
    payload: BannerUpdate,
    request: Request,
    user: User = Depends(PROMOTION_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Banner, banner_id, "轮播")
    data = payload.model_dump(exclude_unset=True)
    _validate_time_range(
        data.get("start_at", row.start_at),
        data.get("end_at", row.end_at),
    )
    apply_updates(row, payload)
    log_operation(db, request, user, "banner.update", "banner", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, BannerOut.model_validate(row).model_dump())


@router.delete("/banners/{banner_id}")
def admin_banner_delete(
    banner_id: int,
    request: Request,
    user: User = Depends(PROMOTION_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Banner, banner_id, "轮播")
    db.delete(row)
    log_operation(db, request, user, "banner.delete", "banner", banner_id)
    db.commit()
    return Response(status_code=204)


# ---------- 宣传活动 ----------
@router.get("/activities")
def admin_activities(
    request: Request,
    status: Optional[str] = Query(None),
    user: User = Depends(PROMOTION_MANAGE),
    db: Session = Depends(get_db),
):
    query = db.query(Activity)
    if status:
        query = query.filter(Activity.status == status)
    rows = query.order_by(Activity.start_at.desc(), Activity.id.desc()).all()
    return ok(request, [ActivityOut.model_validate(row).model_dump() for row in rows])


@router.post("/activities")
def admin_activity_create(
    payload: ActivityIn,
    request: Request,
    user: User = Depends(PROMOTION_MANAGE),
    db: Session = Depends(get_db),
):
    _validate_time_range(payload.start_at, payload.end_at)
    row = Activity(**payload.model_dump())
    db.add(row)
    db.flush()
    log_operation(db, request, user, "activity.create", "activity", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, ActivityOut.model_validate(row).model_dump(), status_code=201)


@router.get("/activities/{activity_id}")
def admin_activity_detail(
    activity_id: int,
    request: Request,
    user: User = Depends(PROMOTION_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Activity, activity_id, "宣传活动")
    return ok(request, ActivityOut.model_validate(row).model_dump())


@router.put("/activities/{activity_id}")
def admin_activity_update(
    activity_id: int,
    payload: ActivityUpdate,
    request: Request,
    user: User = Depends(PROMOTION_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Activity, activity_id, "宣传活动")
    data = payload.model_dump(exclude_unset=True)
    _validate_time_range(
        data.get("start_at", row.start_at),
        data.get("end_at", row.end_at),
    )
    apply_updates(row, payload)
    log_operation(db, request, user, "activity.update", "activity", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, ActivityOut.model_validate(row).model_dump())


@router.delete("/activities/{activity_id}")
def admin_activity_delete(
    activity_id: int,
    request: Request,
    user: User = Depends(PROMOTION_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Activity, activity_id, "宣传活动")
    db.delete(row)
    log_operation(db, request, user, "activity.delete", "activity", activity_id)
    db.commit()
    return Response(status_code=204)
