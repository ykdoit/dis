"""公众端接口：首页、内容、指南、场所、答题、个人中心与反馈。"""
from datetime import timedelta
from math import asin, cos, radians, sin, sqrt
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.civic_schemas import (
    ActivityOut,
    BannerOut,
    ContentOut,
    FeedbackIn,
    FeedbackOut,
    GuideOut,
    LearningRecordIn,
    LearningRecordOut,
    ProfileUpdateIn,
    QuizActivityOut,
    QuizAttemptOut,
    QuizSubmitIn,
    SupplyOut,
)
from app.core.db import get_db
from app.core.deps import get_current_user, get_optional_user
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.core.responses import ok, page_data
from app.core.utils import utcnow
from app.models.civic import (
    Activity,
    Banner,
    Category,
    Content,
    Disaster,
    Exam,
    Feedback,
    Guide,
    LearningRecord,
    Place,
    PlaceCategory,
    Question,
    QuizActivity,
    QuizAttempt,
    Supply,
    User,
)
from app.services.civic_common import (
    apply_sort,
    best_quiz_attempts,
    check_idempotency,
    get_or_404,
    paginate,
    save_idempotency,
)

router = APIRouter(prefix="/public", tags=["civic-public"])


def _name_map(db: Session, model) -> Dict[int, str]:
    return {row.id: row.name for row in db.query(model).all()}


def _content_item(content: Content, disasters: Dict[int, str], categories: Dict[int, str]) -> dict:
    data = ContentOut.model_validate(content).model_dump()
    data["disaster_name"] = disasters.get(content.disaster_id) if content.disaster_id else None
    data["category_name"] = categories.get(content.category_id) if content.category_id else None
    return data


def _published_content_query(db: Session):
    return db.query(Content).filter(Content.status == "published")


def _content_list(
    db: Session,
    query,
    keyword: Optional[str] = None,
    disaster_id: Optional[int] = None,
    category_id: Optional[int] = None,
    content_type: Optional[str] = None,
    sort: Optional[str] = None,
    page: int = 1,
    page_size: int = 10,
):
    if disaster_id is not None:
        query = query.filter(Content.disaster_id == disaster_id)
    if category_id is not None:
        query = query.filter(Content.category_id == category_id)
    if content_type is not None:
        query = query.filter(Content.content_type == content_type)
    if keyword:
        pattern = f"%{keyword.strip()}%"
        query = query.filter(
            or_(
                Content.title.ilike(pattern),
                Content.summary.ilike(pattern),
                Content.body.ilike(pattern),
            )
        )
    query = apply_sort(
        query,
        sort,
        {
            "published_at": Content.published_at,
            "view_count": Content.view_count,
            "created_at": Content.created_at,
            "id": Content.id,
        },
        Content.id.desc(),
    )
    items, total = paginate(query, page, page_size)
    disasters = _name_map(db, Disaster)
    categories = _name_map(db, Category)
    rows = [_content_item(item, disasters, categories) for item in items]
    return page_data(rows, page, page_size, total)


@router.get("/home")
def public_home(request: Request, db: Session = Depends(get_db)):
    now = utcnow()
    banners = (
        db.query(Banner)
        .filter(
            Banner.status == "published",
            Banner.position == "home",
            or_(Banner.start_at.is_(None), Banner.start_at <= now),
            or_(Banner.end_at.is_(None), Banner.end_at >= now),
        )
        .order_by(Banner.sort_order.asc(), Banner.id.desc())
        .limit(10)
        .all()
    )
    disasters = (
        db.query(Disaster)
        .filter(Disaster.enabled.is_(True))
        .order_by(Disaster.sort_order.asc(), Disaster.id.asc())
        .all()
    )
    contents = (
        _published_content_query(db)
        .order_by(Content.published_at.desc(), Content.id.desc())
        .limit(6)
        .all()
    )
    activities = (
        db.query(Activity)
        .filter(
            Activity.status == "published",
            or_(Activity.start_at.is_(None), Activity.start_at <= now),
            or_(Activity.end_at.is_(None), Activity.end_at >= now),
        )
        .order_by(Activity.start_at.asc(), Activity.id.desc())
        .limit(5)
        .all()
    )
    disaster_names = {d.id: d.name for d in disasters}
    categories = _name_map(db, Category)
    return ok(
        request,
        {
            "banners": [BannerOut.model_validate(b).model_dump() for b in banners],
            "disasters": [
                {
                    "id": d.id,
                    "code": d.code,
                    "name": d.name,
                    "icon_url": d.icon_url,
                    "summary": d.summary,
                }
                for d in disasters
            ],
            "recommended_contents": [_content_item(c, disaster_names, categories) for c in contents],
            "recent_activities": [ActivityOut.model_validate(a).model_dump() for a in activities],
            "latest_alerts": [],
        },
    )


@router.get("/disasters")
def public_disasters(request: Request, db: Session = Depends(get_db)):
    rows = (
        db.query(Disaster)
        .filter(Disaster.enabled.is_(True))
        .order_by(Disaster.sort_order.asc(), Disaster.id.asc())
        .all()
    )
    return ok(
        request,
        [
            {
                "id": d.id,
                "code": d.code,
                "name": d.name,
                "icon_url": d.icon_url,
                "summary": d.summary,
                "description": d.description,
                "enabled": d.enabled,
            }
            for d in rows
        ],
    )


@router.get("/categories")
def public_categories(
    request: Request,
    disaster_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(Category).filter(Category.enabled.is_(True))
    if disaster_id is not None:
        query = query.filter(or_(Category.disaster_id == disaster_id, Category.disaster_id.is_(None)))
    rows = query.order_by(Category.sort_order.asc(), Category.id.asc()).all()
    return ok(
        request,
        [
            {
                "id": c.id,
                "code": c.code,
                "name": c.name,
                "disaster_id": c.disaster_id,
                "sort_order": c.sort_order,
            }
            for c in rows
        ],
    )


@router.get("/banners")
def public_banners(
    request: Request,
    position: Optional[str] = Query(None, max_length=32),
    db: Session = Depends(get_db),
):
    now = utcnow()
    query = db.query(Banner).filter(
        Banner.status == "published",
        or_(Banner.start_at.is_(None), Banner.start_at <= now),
        or_(Banner.end_at.is_(None), Banner.end_at >= now),
    )
    if position:
        query = query.filter(Banner.position == position)
    rows = query.order_by(Banner.sort_order.asc(), Banner.id.desc()).all()
    return ok(request, [BannerOut.model_validate(b).model_dump() for b in rows])


@router.get("/contents")
def public_contents(
    request: Request,
    disaster_id: Optional[int] = Query(None),
    category_id: Optional[int] = Query(None),
    content_type: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None, max_length=100),
    sort: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = _published_content_query(db)
    return ok(
        request,
        _content_list(db, query, keyword, disaster_id, category_id, content_type, sort, page, page_size),
    )


@router.get("/contents/{content_id}")
def public_content_detail(content_id: int, request: Request, db: Session = Depends(get_db)):
    content = _published_content_query(db).filter(Content.id == content_id).first()
    if content is None:
        raise NotFoundError("内容不存在或已下架")
    content.view_count = (content.view_count or 0) + 1
    db.commit()
    db.refresh(content)
    return ok(request, _content_item(content, _name_map(db, Disaster), _name_map(db, Category)))


@router.get("/cases")
def public_cases(
    request: Request,
    disaster_id: Optional[int] = Query(None),
    keyword: Optional[str] = Query(None, max_length=100),
    sort: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = _published_content_query(db)
    return ok(
        request,
        _content_list(db, query, keyword, disaster_id, None, "case", sort, page, page_size),
    )


@router.get("/cases/{content_id}")
def public_case_detail(content_id: int, request: Request, db: Session = Depends(get_db)):
    content = (
        _published_content_query(db)
        .filter(Content.id == content_id, Content.content_type == "case")
        .first()
    )
    if content is None:
        raise NotFoundError("案例不存在或已下架")
    content.view_count = (content.view_count or 0) + 1
    db.commit()
    db.refresh(content)
    return ok(request, _content_item(content, _name_map(db, Disaster), _name_map(db, Category)))


@router.get("/search")
def public_search(
    request: Request,
    q: str = Query(..., min_length=1, max_length=100),
    disaster_id: Optional[int] = Query(None),
    content_type: Optional[str] = Query(None),
    sort: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = _published_content_query(db)
    return ok(
        request,
        _content_list(db, query, q, disaster_id, None, content_type, sort, page, page_size),
    )


@router.get("/guides")
def public_guides(
    request: Request,
    disaster_id: Optional[int] = Query(None),
    stage: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Guide).filter(Guide.status == "published")
    if disaster_id is not None:
        query = query.filter(Guide.disaster_id == disaster_id)
    if stage:
        query = query.filter(Guide.stage == stage)
    if keyword:
        pattern = f"%{keyword.strip()}%"
        query = query.filter(or_(Guide.title.ilike(pattern), Guide.summary.ilike(pattern), Guide.content.ilike(pattern)))
    query = query.order_by(Guide.sort_order.asc(), Guide.id.desc())
    items, total = paginate(query, page, page_size)
    disasters = _name_map(db, Disaster)
    rows = []
    for item in items:
        row = GuideOut.model_validate(item).model_dump()
        row["disaster_name"] = disasters.get(item.disaster_id) if item.disaster_id else None
        rows.append(row)
    return ok(request, page_data(rows, page, page_size, total))


@router.get("/guides/{guide_id}")
def public_guide_detail(guide_id: int, request: Request, db: Session = Depends(get_db)):
    guide = db.query(Guide).filter(Guide.id == guide_id, Guide.status == "published").first()
    if guide is None:
        raise NotFoundError("指南不存在或已下架")
    data = GuideOut.model_validate(guide).model_dump()
    data["disaster_name"] = _name_map(db, Disaster).get(guide.disaster_id) if guide.disaster_id else None
    return ok(request, data)


@router.get("/supplies")
def public_supplies(
    request: Request,
    disaster_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(Supply)
    if disaster_id is not None:
        query = query.filter(or_(Supply.disaster_id == disaster_id, Supply.disaster_id.is_(None)))
    rows = query.order_by(Supply.sort_order.asc(), Supply.id.asc()).all()
    disasters = _name_map(db, Disaster)
    items = []
    for supply in rows:
        item = SupplyOut.model_validate(supply).model_dump()
        item["disaster_name"] = disasters.get(supply.disaster_id) if supply.disaster_id else None
        items.append(item)
    return ok(request, items)


@router.get("/activities")
def public_activities(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    now = utcnow()
    query = (
        db.query(Activity)
        .filter(
            Activity.status == "published",
            or_(Activity.end_at.is_(None), Activity.end_at >= now),
        )
        .order_by(Activity.start_at.asc(), Activity.id.desc())
    )
    items, total = paginate(query, page, page_size)
    return ok(
        request,
        page_data([ActivityOut.model_validate(a).model_dump() for a in items], page, page_size, total),
    )


@router.get("/activities/{activity_id}")
def public_activity_detail(activity_id: int, request: Request, db: Session = Depends(get_db)):
    activity = db.get(Activity, activity_id)
    if activity is None or activity.status != "published":
        raise NotFoundError("活动不存在或已下架")
    return ok(request, ActivityOut.model_validate(activity).model_dump())
def _distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    radius = 6371.0
    dlat = radians(lat2 - lat1)
    dlng = radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return round(2 * radius * asin(sqrt(a)), 2)


def _place_payload(
    place: Place,
    category_names: Dict[int, str],
    disaster_names: Dict[int, str],
    lat: Optional[float] = None,
    lng: Optional[float] = None,
) -> dict:
    distance = None
    if lat is not None and lng is not None:
        distance = _distance_km(lat, lng, place.latitude, place.longitude)
    return {
        "id": place.id,
        "name": place.name,
        "address": place.address,
        "longitude": place.longitude,
        "latitude": place.latitude,
        "distance_km": distance,
        "category_id": place.category_id,
        "category_name": category_names.get(place.category_id) if place.category_id else None,
        "disaster_id": place.disaster_id,
        "disaster_name": disaster_names.get(place.disaster_id) if place.disaster_id else None,
        "capacity": place.capacity,
        "level": place.level,
        "contact_phone": place.contact_phone,
        "open_hours": place.open_hours,
        "description": place.description,
        "facilities": place.facilities or [],
        "images": place.images or [],
        "status": place.status,
        "created_at": place.created_at,
        "updated_at": place.updated_at,
    }


@router.get("/places/nearby")
def public_places_nearby(
    request: Request,
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(10, gt=0, le=100),
    disaster_id: Optional[int] = Query(None),
    category_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Place).filter(Place.status == "published")
    if disaster_id is not None:
        query = query.filter(Place.disaster_id == disaster_id)
    if category_id is not None:
        query = query.filter(Place.category_id == category_id)
    categories = _name_map(db, PlaceCategory)
    disasters = _name_map(db, Disaster)
    matched = []
    for place in query.all():
        row = _place_payload(place, categories, disasters, lat, lng)
        if row["distance_km"] is not None and row["distance_km"] <= radius_km:
            matched.append(row)
    matched.sort(key=lambda item: (item["distance_km"], item["id"]))
    total = len(matched)
    start = (page - 1) * page_size
    return ok(request, page_data(matched[start : start + page_size], page, page_size, total))


@router.get("/places")
def public_places(
    request: Request,
    disaster_id: Optional[int] = Query(None),
    category_id: Optional[int] = Query(None),
    keyword: Optional[str] = Query(None, max_length=100),
    lat: Optional[float] = Query(None, ge=-90, le=90),
    lng: Optional[float] = Query(None, ge=-180, le=180),
    radius_km: Optional[float] = Query(None, gt=0, le=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    if (lat is None) != (lng is None):
        raise BadRequestError("lat 与 lng 必须同时提供", "VALIDATION_ERROR")
    query = db.query(Place).filter(Place.status == "published")
    if disaster_id is not None:
        query = query.filter(Place.disaster_id == disaster_id)
    if category_id is not None:
        query = query.filter(Place.category_id == category_id)
    if keyword:
        pattern = f"%{keyword.strip()}%"
        query = query.filter(or_(Place.name.ilike(pattern), Place.address.ilike(pattern)))
    categories = _name_map(db, PlaceCategory)
    disasters = _name_map(db, Disaster)
    rows = [_place_payload(p, categories, disasters, lat, lng) for p in query.order_by(Place.id.asc()).all()]
    if lat is not None and lng is not None:
        if radius_km is not None:
            rows = [r for r in rows if r["distance_km"] is not None and r["distance_km"] <= radius_km]
        rows.sort(key=lambda item: (item["distance_km"], item["id"]))
    total = len(rows)
    start = (page - 1) * page_size
    return ok(request, page_data(rows[start : start + page_size], page, page_size, total))


@router.get("/places/{place_id}/route")
def public_place_route(
    place_id: int,
    request: Request,
    from_lat: float = Query(..., ge=-90, le=90),
    from_lng: float = Query(..., ge=-180, le=180),
    mode: str = Query("walking"),
    db: Session = Depends(get_db),
):
    place = db.get(Place, place_id)
    if place is None or place.status != "published":
        raise NotFoundError("场所不存在或未发布")
    if mode not in ("walking", "driving"):
        raise BadRequestError("mode 仅支持 walking 或 driving", "VALIDATION_ERROR")
    distance = _distance_km(from_lat, from_lng, place.latitude, place.longitude)
    speed = 5.0 if mode == "walking" else 40.0
    minutes = max(1, int(round(distance / speed * 60))) if distance > 0 else 0
    return ok(
        request,
        {
            "place_id": place.id,
            "mode": mode,
            "distance_km": distance,
            "estimated_minutes": minutes,
            "polyline": [[from_lat, from_lng], [place.latitude, place.longitude]],
            "degraded": True,
            "provider": "straight_line_fallback",
            "message": "路线服务不可用，已返回直线距离估算",
        },
    )


@router.get("/places/{place_id}")
def public_place_detail(place_id: int, request: Request, db: Session = Depends(get_db)):
    place = db.get(Place, place_id)
    if place is None or place.status != "published":
        raise NotFoundError("场所不存在或未发布")
    return ok(
        request,
        _place_payload(place, _name_map(db, PlaceCategory), _name_map(db, Disaster)),
    )


@router.get("/profile")
def public_profile(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    learning_count = db.query(func.count(LearningRecord.id)).filter(LearningRecord.user_id == user.id).scalar() or 0
    duration = (
        db.query(func.coalesce(func.sum(LearningRecord.duration_seconds), 0))
        .filter(LearningRecord.user_id == user.id)
        .scalar()
        or 0
    )
    attempt_count = db.query(func.count(QuizAttempt.id)).filter(QuizAttempt.user_id == user.id).scalar() or 0
    avg_score = (
        db.query(func.coalesce(func.avg(QuizAttempt.score), 0))
        .filter(QuizAttempt.user_id == user.id)
        .scalar()
        or 0
    )
    passed_count = (
        db.query(func.count(QuizAttempt.id))
        .filter(QuizAttempt.user_id == user.id, QuizAttempt.passed.is_(True))
        .scalar()
        or 0
    )
    feedback_count = db.query(func.count(Feedback.id)).filter(Feedback.user_id == user.id).scalar() or 0
    return ok(
        request,
        {
            "id": user.id,
            "username": user.username,
            "phone": user.phone,
            "nickname": user.nickname,
            "avatar_url": user.avatar_url,
            "user_type": user.user_type,
            "status": user.status,
            "roles": [role.code for role in user.roles],
            "permissions": user.permission_codes(),
            "learning": {"records": int(learning_count), "duration_seconds": int(duration)},
            "quiz": {
                "attempts": int(attempt_count),
                "average_score": round(float(avg_score), 2),
                "passed": int(passed_count),
            },
            "feedback_count": int(feedback_count),
        },
    )


@router.patch("/profile")
def public_profile_update(
    payload: ProfileUpdateIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.nickname is not None:
        nickname = payload.nickname.strip()
        if not nickname:
            raise BadRequestError("昵称不能为空", "VALIDATION_ERROR")
        user.nickname = nickname
    if payload.avatar_url is not None:
        user.avatar_url = payload.avatar_url
    db.commit()
    db.refresh(user)
    return ok(
        request,
        {
            "id": user.id,
            "username": user.username,
            "phone": user.phone,
            "nickname": user.nickname,
            "avatar_url": user.avatar_url,
            "user_type": user.user_type,
            "status": user.status,
            "roles": [role.code for role in user.roles],
            "permissions": user.permission_codes(),
        },
    )


@router.get("/learning-records")
def public_learning_records(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(LearningRecord)
        .filter(LearningRecord.user_id == user.id)
        .order_by(LearningRecord.updated_at.desc(), LearningRecord.id.desc())
    )
    items, total = paginate(query, page, page_size)
    content_ids = {item.content_id for item in items}
    titles = {}
    if content_ids:
        titles = {c.id: c.title for c in db.query(Content).filter(Content.id.in_(content_ids)).all()}
    rows = []
    for item in items:
        row = LearningRecordOut.model_validate(item).model_dump()
        row["content_title"] = titles.get(item.content_id)
        rows.append(row)
    return ok(request, page_data(rows, page, page_size, total))


@router.post("/learning-records")
def public_learning_record_submit(
    payload: LearningRecordIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content = db.get(Content, payload.content_id)
    if content is None or content.status != "published":
        raise NotFoundError("内容不存在或已下架")
    record = (
        db.query(LearningRecord)
        .filter(LearningRecord.user_id == user.id, LearningRecord.content_id == payload.content_id)
        .first()
    )
    if record is None:
        record = LearningRecord(
            user_id=user.id,
            content_id=payload.content_id,
            duration_seconds=payload.duration_seconds,
            progress=payload.progress,
        )
        db.add(record)
    else:
        record.duration_seconds = max(record.duration_seconds or 0, payload.duration_seconds)
        record.progress = max(record.progress or 0, payload.progress)
    db.commit()
    db.refresh(record)
    data = LearningRecordOut.model_validate(record).model_dump()
    data["content_title"] = content.title
    return ok(request, data)


def _question_public(q: Question) -> dict:
    return {
        "id": q.id,
        "disaster_id": q.disaster_id,
        "question_type": q.question_type,
        "stem": q.stem,
        "options": q.options or [],
        "difficulty": q.difficulty,
        "score": q.score,
    }


def _activity_base(
    activity: QuizActivity,
    question_count: int,
    participant_count: int,
    duration_minutes: int = 10,
) -> dict:
    data = QuizActivityOut.model_validate(activity).model_dump()
    data["question_count"] = question_count
    data["participant_count"] = participant_count
    data["duration_minutes"] = duration_minutes
    return data


def _activity_question_ids(db: Session, activity: QuizActivity) -> List[int]:
    exam = db.get(Exam, activity.exam_id)
    return list(exam.question_ids or []) if exam else []


@router.get("/quiz/activities")
def public_quiz_activities(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    now = utcnow()
    query = (
        db.query(QuizActivity)
        .filter(
            QuizActivity.status == "published",
            or_(QuizActivity.end_at.is_(None), QuizActivity.end_at >= now),
        )
        .order_by(QuizActivity.start_at.asc(), QuizActivity.id.desc())
    )
    items, total = paginate(query, page, page_size)
    rows = []
    for activity in items:
        participant_count = (
            db.query(func.count(func.distinct(QuizAttempt.user_id)))
            .filter(QuizAttempt.activity_id == activity.id)
            .scalar()
            or 0
        )
        exam = db.get(Exam, activity.exam_id)
        rows.append(
            _activity_base(
                activity,
                len(exam.question_ids or []) if exam else 0,
                int(participant_count),
                exam.duration_minutes if exam else 10,
            )
        )
    return ok(request, page_data(rows, page, page_size, total))


def _published_activity(db: Session, activity_id: int) -> QuizActivity:
    now = utcnow()
    activity = (
        db.query(QuizActivity)
        .filter(
            QuizActivity.id == activity_id,
            QuizActivity.status == "published",
            or_(QuizActivity.end_at.is_(None), QuizActivity.end_at >= now),
        )
        .first()
    )
    if activity is None:
        raise NotFoundError("答题活动不存在或已结束")
    return activity


@router.get("/quiz/activities/{activity_id}")
def public_quiz_activity_detail(activity_id: int, request: Request, db: Session = Depends(get_db)):
    activity = _published_activity(db, activity_id)
    exam = db.get(Exam, activity.exam_id)
    if exam is None:
        raise NotFoundError("答题活动关联试卷不存在")
    question_ids = list(exam.question_ids or [])
    questions = []
    if question_ids:
        found = {
            q.id: q
            for q in db.query(Question).filter(Question.id.in_(question_ids), Question.enabled.is_(True)).all()
        }
        questions = [_question_public(found[qid]) for qid in question_ids if qid in found]
    participant_count = (
        db.query(func.count(func.distinct(QuizAttempt.user_id)))
        .filter(QuizAttempt.activity_id == activity.id)
        .scalar()
        or 0
    )
    data = _activity_base(activity, len(questions), int(participant_count), exam.duration_minutes)
    data["exam_title"] = exam.title
    data["questions"] = questions
    return ok(request, data)


def _masked_public_name(value: str) -> str:
    value = (value or "").strip()
    if not value:
        return "匿名用户"
    if len(value) == 1:
        return f"{value}*"
    if len(value) == 2:
        return f"{value[0]}*"
    return f"{value[0]}{'*' * min(3, len(value) - 2)}{value[-1]}"


def _public_display_name(owner: Optional[User], user_id: int) -> str:
    if owner is not None:
        nickname = (owner.nickname or "").strip()
        if nickname:
            return nickname
        return _masked_public_name(owner.username or f"用户{user_id}")
    return f"用户{user_id}"


@router.get("/quiz/activities/{activity_id}/ranking")
def public_quiz_activity_ranking(
    activity_id: int,
    request: Request,
    limit: int = Query(20, ge=1, le=100),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    activity = _published_activity(db, activity_id)
    ordered = best_quiz_attempts(db, activity.id)
    user_ids = [attempt.user_id for attempt in ordered]
    users = (
        {row.id: row for row in db.query(User).filter(User.id.in_(user_ids)).all()}
        if user_ids
        else {}
    )
    items = []
    my_rank = None
    for index, attempt in enumerate(ordered, start=1):
        entry = {
            "rank": index,
            "display_name": _public_display_name(users.get(attempt.user_id), attempt.user_id),
            "score": attempt.score or 0,
            "passed": bool(attempt.passed),
            "correct_count": attempt.correct_count or 0,
            "total_count": attempt.total_count or 0,
            "duration_seconds": attempt.duration_seconds or 0,
            "submitted_at": attempt.submitted_at or attempt.created_at,
            "is_me": bool(user is not None and attempt.user_id == user.id),
        }
        if entry["is_me"]:
            my_rank = entry
        if index <= limit:
            items.append(entry)
    return ok(
        request,
        {
            "activity_id": activity.id,
            "total_participants": len(ordered),
            "items": items,
            "me": my_rank,
        },
    )


def _attempt_payload(attempt: QuizAttempt, include_identity: bool = True) -> dict:
    data = QuizAttemptOut.model_validate(attempt).model_dump(mode="json")
    data["attempt_id"] = attempt.id
    if include_identity:
        data["activity_id"] = attempt.activity_id
    return data


@router.post("/quiz/attempts")
def public_quiz_submit(
    payload: QuizSubmitIn,
    request: Request,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scope = f"quiz_attempt:{user.id}"
    request_payload = payload.model_dump(mode="json")
    existing, request_hash, key = check_idempotency(db, scope, idempotency_key, request_payload, user.id)
    if existing is not None:
        return ok(request, existing)
    if payload.activity_id is None:
        raise BadRequestError("activity_id 不能为空", "VALIDATION_ERROR")
    activity = _published_activity(db, payload.activity_id)
    now = utcnow()
    if activity.start_at is not None and now < activity.start_at:
        raise BadRequestError("答题活动尚未开始", "QUIZ_NOT_ACTIVE")
    attempt_count = (
        db.query(func.count(QuizAttempt.id))
        .filter(QuizAttempt.activity_id == activity.id, QuizAttempt.user_id == user.id)
        .scalar()
        or 0
    )
    if attempt_count >= (activity.max_attempts or 1):
        raise ConflictError("已达到该活动的最大答题次数", "CONFLICT")
    exam = db.get(Exam, activity.exam_id)
    if exam is None:
        raise NotFoundError("答题活动关联试卷不存在")
    question_ids = list(exam.question_ids or [])
    questions = {}
    if question_ids:
        questions = {
            q.id: q
            for q in db.query(Question).filter(Question.id.in_(question_ids), Question.enabled.is_(True)).all()
        }
    answer_map: Dict[int, List[int]] = {}
    for item in payload.answers:
        if item.question_id in answer_map:
            raise BadRequestError("同一题目不能重复作答", "VALIDATION_ERROR")
        question = questions.get(item.question_id)
        if question is None:
            raise BadRequestError("题目不属于该活动", "VALIDATION_ERROR")
        valid_ids = {
            int(option.get("id", idx + 1)) if isinstance(option, dict) else idx + 1
            for idx, option in enumerate(question.options or [])
        }
        option_ids = [int(v) for v in item.option_ids]
        if any(opt not in valid_ids for opt in option_ids):
            raise BadRequestError("选项不属于该题目", "VALIDATION_ERROR")
        if question.question_type in ("single", "judge") and len(set(option_ids)) > 1:
            raise BadRequestError("单选题只能选择一个选项", "VALIDATION_ERROR")
        answer_map[question.id] = option_ids
    total_score = 0
    score = 0
    correct_count = 0
    details: List[dict] = []
    for qid in question_ids:
        question = questions.get(qid)
        if question is None:
            continue
        correct_option_ids = [int(v) for v in (question.answer or [])]
        selected = answer_map.get(qid, [])
        is_correct = sorted(set(selected)) == sorted(set(correct_option_ids))
        total_score += question.score
        if is_correct:
            score += question.score
            correct_count += 1
        details.append(
            {
                "question_id": qid,
                "stem": question.stem,
                "option_ids": selected,
                "correct_option_ids": correct_option_ids,
                "is_correct": is_correct,
                "score": question.score if is_correct else 0,
                "max_score": question.score,
                "analysis": question.analysis,
            }
        )
    passed = score >= (activity.pass_score or 0)
    attempt = QuizAttempt(
        id=str(uuid4()),
        activity_id=activity.id,
        exam_id=activity.exam_id,
        user_id=user.id,
        status="submitted",
        score=score,
        passed=passed,
        correct_count=correct_count,
        total_count=len(details),
        answers=details,
        started_at=now,
        submitted_at=now,
        duration_seconds=payload.duration_seconds,
        idempotency_key=key,
    )
    db.add(attempt)
    db.flush()
    data = _attempt_payload(attempt)
    save_idempotency(db, scope, key, request_hash, user.id, data)
    db.commit()
    return ok(request, data)


@router.get("/quiz/attempts/{attempt_id}")
def public_quiz_attempt_detail(
    attempt_id: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempt = db.get(QuizAttempt, attempt_id)
    if attempt is None or attempt.user_id != user.id:
        raise NotFoundError("答卷不存在")
    return ok(request, _attempt_payload(attempt))


@router.get("/quiz/records")
def public_quiz_records(
    request: Request,
    activity_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(QuizAttempt).filter(QuizAttempt.user_id == user.id)
    if activity_id is not None:
        query = query.filter(QuizAttempt.activity_id == activity_id)
    query = query.order_by(QuizAttempt.created_at.desc(), QuizAttempt.id.desc())
    items, total = paginate(query, page, page_size)
    activity_ids = {item.activity_id for item in items}
    titles = {}
    if activity_ids:
        titles = {
            a.id: a.title
            for a in db.query(QuizActivity).filter(QuizActivity.id.in_(activity_ids)).all()
        }
    rows = []
    for item in items:
        row = _attempt_payload(item)
        row["activity_title"] = titles.get(item.activity_id)
        rows.append(row)
    return ok(request, page_data(rows, page, page_size, total))


@router.get("/feedback")
def public_feedback_list(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Feedback)
        .filter(Feedback.user_id == user.id)
        .order_by(Feedback.created_at.desc(), Feedback.id.desc())
    )
    items, total = paginate(query, page, page_size)
    return ok(
        request,
        page_data([FeedbackOut.model_validate(item).model_dump() for item in items], page, page_size, total),
    )


@router.post("/feedback")
def public_feedback_submit(
    payload: FeedbackIn,
    request: Request,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scope = f"feedback:{user.id}"
    request_payload = payload.model_dump(mode="json")
    existing, request_hash, key = check_idempotency(db, scope, idempotency_key, request_payload, user.id)
    if existing is not None:
        return ok(request, existing)
    feedback = Feedback(
        user_id=user.id,
        type=payload.type,
        title=payload.title,
        content=payload.content,
        contact=payload.contact,
        attachment_ids=[str(v) for v in payload.attachment_ids],
        status="pending",
    )
    db.add(feedback)
    db.flush()
    data = FeedbackOut.model_validate(feedback).model_dump()
    save_idempotency(db, scope, key, request_hash, user.id, data)
    db.commit()
    return ok(request, data)


@router.get("/feedback/{feedback_id}")
def public_feedback_detail(
    feedback_id: int,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    feedback = db.get(Feedback, feedback_id)
    if feedback is None or feedback.user_id != user.id:
        raise NotFoundError("反馈不存在")
    return ok(request, FeedbackOut.model_validate(feedback).model_dump())
