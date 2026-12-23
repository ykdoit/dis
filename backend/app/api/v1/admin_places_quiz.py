"""后台场所、题库、试卷、答题活动、反馈与统计接口。"""
from typing import Optional

from fastapi import APIRouter, Body, Depends, File, Header, Query, Request, Response, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.civic_schemas import (
    ExamIn,
    ExamOut,
    ExamUpdate,
    FeedbackHandleIn,
    FeedbackOut,
    PlaceCategoryIn,
    PlaceCategoryOut,
    PlaceIn,
    PlaceOut,
    PlaceUpdate,
    QuestionIn,
    QuestionOut,
    QuestionUpdate,
    QuizActivityIn,
    QuizActivityOut,
    QuizActivityUpdate,
)
from app.core.db import get_db
from app.core.deps import require_permission
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.core.responses import ok, page_data
from app.core.utils import utcnow
from app.models.civic import (
    Category,
    Disaster,
    Feedback,
    LearningRecord,
    Place,
    PlaceCategory,
    Question,
    Exam,
    QuizActivity,
    QuizAttempt,
    User,
)
from app.services.audit import log_operation
from app.services.civic_common import apply_updates, check_idempotency, get_or_404, paginate, save_idempotency
from app.services.civic_export import build_table_response, parse_table

router = APIRouter()

PLACE_MANAGE = require_permission("place:place:manage")
QUIZ_MANAGE = require_permission("quiz:manage")
FEEDBACK_MANAGE = require_permission("feedback:manage")
STATS_READ = require_permission("statistics:read")


def _place_dict(place: Place) -> dict:
    data = PlaceOut.model_validate(place).model_dump()
    data["category_name"] = place.category.name if place.category else None
    return data


def _validate_question_ids(db: Session, question_ids) -> None:
    if not question_ids:
        return
    found = {
        row.id
        for row in db.query(Question.id).filter(Question.id.in_(list(question_ids))).all()
    }
    missing = [qid for qid in question_ids if qid not in found]
    if missing:
        raise BadRequestError(f"题目不存在：{missing}", "VALIDATION_ERROR")


def _validate_time_range(start_at, end_at) -> None:
    if start_at is not None and end_at is not None and end_at <= start_at:
        raise BadRequestError("结束时间必须晚于开始时间", "VALIDATION_ERROR")


# ---------- 场所分类与场所 ----------
@router.get("/place-categories")
def admin_place_categories(
    request: Request,
    user: User = Depends(PLACE_MANAGE),
    db: Session = Depends(get_db),
):
    rows = db.query(PlaceCategory).order_by(PlaceCategory.sort_order.asc(), PlaceCategory.id.asc()).all()
    return ok(request, [PlaceCategoryOut.model_validate(row).model_dump() for row in rows])


@router.post("/place-categories")
def admin_place_category_create(
    payload: PlaceCategoryIn,
    request: Request,
    user: User = Depends(PLACE_MANAGE),
    db: Session = Depends(get_db),
):
    if db.query(PlaceCategory).filter(PlaceCategory.code == payload.code).first() is not None:
        raise ConflictError("场所分类编码已存在")
    row = PlaceCategory(**payload.model_dump())
    db.add(row)
    db.flush()
    log_operation(db, request, user, "place_category.create", "place_category", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, PlaceCategoryOut.model_validate(row).model_dump(), status_code=201)


@router.get("/places")
def admin_places(
    request: Request,
    status: Optional[str] = Query(None),
    disaster_id: Optional[int] = Query(None),
    category_id: Optional[int] = Query(None),
    keyword: Optional[str] = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: User = Depends(PLACE_MANAGE),
    db: Session = Depends(get_db),
):
    query = db.query(Place)
    if status:
        query = query.filter(Place.status == status)
    if disaster_id is not None:
        query = query.filter(Place.disaster_id == disaster_id)
    if category_id is not None:
        query = query.filter(Place.category_id == category_id)
    if keyword:
        pattern = f"%{keyword.strip()}%"
        query = query.filter(Place.name.ilike(pattern) | Place.address.ilike(pattern))
    query = query.order_by(Place.id.desc())
    items, total = paginate(query, page, page_size)
    return ok(request, page_data([_place_dict(item) for item in items], page, page_size, total))


@router.post("/places")
def admin_place_create(
    payload: PlaceIn,
    request: Request,
    user: User = Depends(PLACE_MANAGE),
    db: Session = Depends(get_db),
):
    if payload.category_id is not None and db.get(PlaceCategory, payload.category_id) is None:
        raise BadRequestError("场所分类不存在", "VALIDATION_ERROR")
    row = Place(**payload.model_dump(), status="draft", created_by=user.id)
    db.add(row)
    db.flush()
    log_operation(db, request, user, "place.create", "place", row.id, detail={"name": row.name})
    db.commit()
    db.refresh(row)
    return ok(request, _place_dict(row), status_code=201)


@router.get("/places/export")
def admin_places_export(
    request: Request,
    status: Optional[str] = Query(None),
    disaster_id: Optional[int] = Query(None),
    category_id: Optional[int] = Query(None),
    keyword: Optional[str] = Query(None, max_length=100),
    format: str = Query(default="csv"),
    user: User = Depends(PLACE_MANAGE),
    db: Session = Depends(get_db),
):
    if format not in ("csv", "xlsx"):
        raise BadRequestError("导出格式仅支持 csv 或 xlsx", "VALIDATION_ERROR")
    query = db.query(Place)
    if status:
        query = query.filter(Place.status == status)
    if disaster_id is not None:
        query = query.filter(Place.disaster_id == disaster_id)
    if category_id is not None:
        query = query.filter(Place.category_id == category_id)
    if keyword:
        pattern = f"%{keyword.strip()}%"
        query = query.filter(Place.name.ilike(pattern) | Place.address.ilike(pattern))
    rows = query.order_by(Place.id.asc()).all()
    headers = ["id", "name", "address", "longitude", "latitude", "category_id", "disaster_id", "capacity", "status"]
    data_rows = [
        [r.id, r.name, r.address, r.longitude, r.latitude, r.category_id or "", r.disaster_id or "", r.capacity, r.status]
        for r in rows
    ]
    log_operation(db, request, user, "place.export", "place", None, detail={"format": format, "count": len(rows)})
    db.commit()
    return build_table_response(headers, data_rows, format, "places")


@router.post("/places/import")
async def admin_places_import(
    request: Request,
    file: UploadFile = File(...),
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(PLACE_MANAGE),
    db: Session = Depends(get_db),
):
    filename = file.filename or "upload.csv"
    if not (filename.lower().endswith(".csv") or filename.lower().endswith(".xlsx")):
        raise BadRequestError("仅支持 CSV 或 XLSX 文件", "VALIDATION_ERROR")
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise BadRequestError("导入文件超过 5MB 限制", "PAYLOAD_TOO_LARGE")
    payload_for_hash = {"filename": filename, "sha256": __import__("hashlib").sha256(content).hexdigest()}
    cached, request_hash, key = check_idempotency(db, "place_import", idempotency_key, payload_for_hash, user.id)
    if cached is not None:
        return ok(request, cached)
    records = parse_table(content, filename)
    if not records:
        raise BadRequestError("导入文件为空或缺少表头", "VALIDATION_ERROR")
    categories = {row.id for row in db.query(PlaceCategory.id).all()}
    disasters = {row.id for row in db.query(Disaster.id).all()}
    success = 0
    failed = []
    for index, record in enumerate(records, start=2):
        errors = []
        name = (record.get("name") or record.get("名称") or "").strip()
        address = (record.get("address") or record.get("地址") or "").strip()
        if not name:
            errors.append("name 不能为空")
        if not address:
            errors.append("address 不能为空")
        try:
            longitude = float(record.get("longitude") or record.get("经度"))
        except (TypeError, ValueError):
            errors.append("longitude 必须为数字")
            longitude = None
        try:
            latitude = float(record.get("latitude") or record.get("纬度"))
        except (TypeError, ValueError):
            errors.append("latitude 必须为数字")
            latitude = None
        if longitude is not None and not (-180 <= longitude <= 180):
            errors.append("longitude 超出范围")
        if latitude is not None and not (-90 <= latitude <= 90):
            errors.append("latitude 超出范围")
        category_id = None
        if record.get("category_id") not in (None, ""):
            try:
                category_id = int(record["category_id"])
                if category_id not in categories:
                    errors.append("category_id 不存在")
            except ValueError:
                errors.append("category_id 必须为整数")
        disaster_id = None
        if record.get("disaster_id") not in (None, ""):
            try:
                disaster_id = int(record["disaster_id"])
                if disaster_id not in disasters:
                    errors.append("disaster_id 不存在")
            except ValueError:
                errors.append("disaster_id 必须为整数")
        capacity = 0
        if record.get("capacity") not in (None, ""):
            try:
                capacity = max(0, int(float(record["capacity"])))
            except ValueError:
                errors.append("capacity 必须为数字")
        if errors:
            failed.append({"row": index, "name": name, "errors": errors})
            continue
        db.add(
            Place(
                name=name[:128],
                address=address[:255],
                longitude=longitude,
                latitude=latitude,
                category_id=category_id,
                disaster_id=disaster_id,
                capacity=capacity,
                status="draft",
                created_by=user.id,
            )
        )
        success += 1
    result = {"success_count": success, "failed_count": len(failed), "failed_rows": failed, "total": len(records)}
    log_operation(db, request, user, "place.import", "place", None, detail={"success": success, "failed": len(failed)})
    save_idempotency(db, "place_import", key, request_hash, user.id, result)
    db.commit()
    return ok(request, result)


@router.get("/places/{place_id}")
def admin_place_detail(
    place_id: int,
    request: Request,
    user: User = Depends(PLACE_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Place, place_id, "场所")
    return ok(request, _place_dict(row))


@router.put("/places/{place_id}")
def admin_place_update(
    place_id: int,
    payload: PlaceUpdate,
    request: Request,
    user: User = Depends(PLACE_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Place, place_id, "场所")
    data = payload.model_dump(exclude_unset=True)
    if data.get("category_id") is not None and db.get(PlaceCategory, data["category_id"]) is None:
        raise BadRequestError("场所分类不存在", "VALIDATION_ERROR")
    apply_updates(row, payload)
    log_operation(db, request, user, "place.update", "place", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, _place_dict(row))


@router.patch("/places/{place_id}/status")
def admin_place_status(
    place_id: int,
    request: Request,
    payload: Optional[dict] = Body(default=None),
    status: Optional[str] = Query(default=None),
    user: User = Depends(PLACE_MANAGE),
    db: Session = Depends(get_db),
):
    target = status or (payload or {}).get("status")
    allowed = {"draft": {"published"}, "published": {"offline"}, "offline": {"published"}}
    if target not in ("draft", "published", "offline"):
        raise BadRequestError("场所状态不正确", "VALIDATION_ERROR")
    row = get_or_404(db, Place, place_id, "场所")
    if target != row.status and target not in allowed.get(row.status, set()):
        raise ConflictError(f"不允许的状态流转：{row.status} -> {target}", "INVALID_STATE_TRANSITION")
    row.status = target
    log_operation(db, request, user, f"place.{target}", "place", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, _place_dict(row))


@router.delete("/places/{place_id}")
def admin_place_delete(
    place_id: int,
    request: Request,
    user: User = Depends(PLACE_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Place, place_id, "场所")
    row.status = "offline"
    log_operation(db, request, user, "place.offline", "place", row.id)
    db.commit()
    return Response(status_code=204)


# ---------- 题库 ----------
@router.get("/questions")
def admin_questions(
    request: Request,
    disaster_id: Optional[int] = Query(None),
    question_type: Optional[str] = Query(None),
    difficulty: Optional[str] = Query(None),
    enabled: Optional[bool] = Query(None),
    keyword: Optional[str] = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    query = db.query(Question)
    if disaster_id is not None:
        query = query.filter(Question.disaster_id == disaster_id)
    if question_type:
        query = query.filter(Question.question_type == question_type)
    if difficulty:
        query = query.filter(Question.difficulty == difficulty)
    if enabled is not None:
        query = query.filter(Question.enabled.is_(enabled))
    if keyword:
        query = query.filter(Question.stem.ilike(f"%{keyword.strip()}%"))
    query = query.order_by(Question.id.desc())
    items, total = paginate(query, page, page_size)
    return ok(
        request,
        page_data([QuestionOut.model_validate(item).model_dump() for item in items], page, page_size, total),
    )


def _validate_question_payload(question_type: str, options, answer) -> None:
    if not options:
        raise BadRequestError("题目选项不能为空", "VALIDATION_ERROR")
    valid_ids = set()
    for idx, option in enumerate(options):
        if isinstance(option, dict):
            opt_id = int(option.get("id", idx + 1))
        else:
            opt_id = idx + 1
        valid_ids.add(opt_id)
    if not answer:
        raise BadRequestError("题目答案不能为空", "VALIDATION_ERROR")
    if any(int(v) not in valid_ids for v in answer):
        raise BadRequestError("答案选项不存在", "VALIDATION_ERROR")
    if question_type in ("single", "judge") and len(set(answer)) != 1:
        raise BadRequestError("单选题答案只能有一个选项", "VALIDATION_ERROR")


@router.post("/questions")
def admin_question_create(
    payload: QuestionIn,
    request: Request,
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    _validate_question_payload(payload.question_type, payload.options, payload.answer)
    row = Question(**payload.model_dump())
    db.add(row)
    db.flush()
    log_operation(db, request, user, "question.create", "question", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, QuestionOut.model_validate(row).model_dump(), status_code=201)


@router.get("/questions/{question_id}")
def admin_question_detail(
    question_id: int,
    request: Request,
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Question, question_id, "题目")
    return ok(request, QuestionOut.model_validate(row).model_dump())


@router.put("/questions/{question_id}")
def admin_question_update(
    question_id: int,
    payload: QuestionUpdate,
    request: Request,
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Question, question_id, "题目")
    data = payload.model_dump(exclude_unset=True)
    qtype = data.get("question_type", row.question_type)
    options = data.get("options", row.options)
    answer = data.get("answer", row.answer)
    if any(key in data for key in ("question_type", "options", "answer")):
        _validate_question_payload(qtype, options, answer)
    apply_updates(row, payload)
    log_operation(db, request, user, "question.update", "question", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, QuestionOut.model_validate(row).model_dump())


@router.delete("/questions/{question_id}")
def admin_question_delete(
    question_id: int,
    request: Request,
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Question, question_id, "题目")
    row.enabled = False
    log_operation(db, request, user, "question.disable", "question", row.id)
    db.commit()
    return Response(status_code=204)


# ---------- 试卷 ----------
@router.get("/exams")
def admin_exams(
    request: Request,
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    rows = db.query(Exam).order_by(Exam.id.desc()).all()
    return ok(request, [ExamOut.model_validate(row).model_dump() for row in rows])


@router.post("/exams")
def admin_exam_create(
    payload: ExamIn,
    request: Request,
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    _validate_question_ids(db, payload.question_ids)
    row = Exam(**payload.model_dump())
    db.add(row)
    db.flush()
    log_operation(db, request, user, "exam.create", "exam", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, ExamOut.model_validate(row).model_dump(), status_code=201)


@router.get("/exams/{exam_id}")
def admin_exam_detail(
    exam_id: int,
    request: Request,
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Exam, exam_id, "试卷")
    return ok(request, ExamOut.model_validate(row).model_dump())


@router.put("/exams/{exam_id}")
def admin_exam_update(
    exam_id: int,
    payload: ExamUpdate,
    request: Request,
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Exam, exam_id, "试卷")
    data = payload.model_dump(exclude_unset=True)
    if "question_ids" in data and data["question_ids"] is not None:
        _validate_question_ids(db, data["question_ids"])
    apply_updates(row, payload)
    log_operation(db, request, user, "exam.update", "exam", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, ExamOut.model_validate(row).model_dump())


@router.delete("/exams/{exam_id}")
def admin_exam_delete(
    exam_id: int,
    request: Request,
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Exam, exam_id, "试卷")
    used = db.query(func.count(QuizActivity.id)).filter(QuizActivity.exam_id == row.id).scalar() or 0
    if used:
        raise ConflictError("试卷已被答题活动引用，禁止删除")
    db.delete(row)
    log_operation(db, request, user, "exam.delete", "exam", exam_id)
    db.commit()
    return Response(status_code=204)


# ---------- 答题活动 ----------
@router.get("/quiz-activities")
def admin_quiz_activities(
    request: Request,
    status: Optional[str] = Query(None),
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    query = db.query(QuizActivity)
    if status:
        query = query.filter(QuizActivity.status == status)
    rows = query.order_by(QuizActivity.id.desc()).all()
    return ok(request, [QuizActivityOut.model_validate(row).model_dump() for row in rows])


@router.post("/quiz-activities")
def admin_quiz_activity_create(
    payload: QuizActivityIn,
    request: Request,
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    if db.get(Exam, payload.exam_id) is None:
        raise BadRequestError("试卷不存在", "VALIDATION_ERROR")
    _validate_time_range(payload.start_at, payload.end_at)
    row = QuizActivity(**payload.model_dump(), status="draft")
    db.add(row)
    db.flush()
    log_operation(db, request, user, "quiz_activity.create", "quiz_activity", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, QuizActivityOut.model_validate(row).model_dump(), status_code=201)


@router.get("/quiz-activities/{activity_id}")
def admin_quiz_activity_detail(
    activity_id: int,
    request: Request,
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, QuizActivity, activity_id, "答题活动")
    return ok(request, QuizActivityOut.model_validate(row).model_dump())


@router.put("/quiz-activities/{activity_id}")
def admin_quiz_activity_update(
    activity_id: int,
    payload: QuizActivityUpdate,
    request: Request,
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, QuizActivity, activity_id, "答题活动")
    data = payload.model_dump(exclude_unset=True)
    if data.get("exam_id") is not None and db.get(Exam, data["exam_id"]) is None:
        raise BadRequestError("试卷不存在", "VALIDATION_ERROR")
    _validate_time_range(
        data.get("start_at", row.start_at),
        data.get("end_at", row.end_at),
    )
    apply_updates(row, payload)
    log_operation(db, request, user, "quiz_activity.update", "quiz_activity", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, QuizActivityOut.model_validate(row).model_dump())


@router.patch("/quiz-activities/{activity_id}/status")
def admin_quiz_activity_status(
    activity_id: int,
    request: Request,
    payload: Optional[dict] = Body(default=None),
    status: Optional[str] = Query(default=None),
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    target = status or (payload or {}).get("status")
    allowed = {
        "draft": {"published"},
        "published": {"ended", "offline"},
        "ended": {"offline"},
        "offline": set(),
    }
    if target not in ("draft", "published", "ended", "offline"):
        raise BadRequestError("答题活动状态不正确", "VALIDATION_ERROR")
    row = get_or_404(db, QuizActivity, activity_id, "答题活动")
    if target != row.status and target not in allowed.get(row.status, set()):
        raise ConflictError(f"不允许的状态流转：{row.status} -> {target}", "INVALID_STATE_TRANSITION")
    row.status = target
    log_operation(db, request, user, f"quiz_activity.{target}", "quiz_activity", row.id)
    db.commit()
    db.refresh(row)
    return ok(request, QuizActivityOut.model_validate(row).model_dump())


@router.delete("/quiz-activities/{activity_id}")
def admin_quiz_activity_delete(
    activity_id: int,
    request: Request,
    user: User = Depends(QUIZ_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, QuizActivity, activity_id, "答题活动")
    used = db.query(func.count(QuizAttempt.id)).filter(QuizAttempt.activity_id == row.id).scalar() or 0
    if used:
        row.status = "offline"
        log_operation(db, request, user, "quiz_activity.offline", "quiz_activity", row.id)
    else:
        db.delete(row)
        log_operation(db, request, user, "quiz_activity.delete", "quiz_activity", activity_id)
    db.commit()
    return Response(status_code=204)
import csv
import io
import zipfile
from datetime import date, datetime, timedelta, timezone
from xml.sax.saxutils import escape as xml_escape

BIZ_TZ = timezone(timedelta(hours=8))


def _range_bounds(start_date, end_date):
    start_dt = None
    end_dt = None
    if start_date:
        try:
            start_dt = datetime.combine(date.fromisoformat(start_date), datetime.min.time()) - timedelta(hours=8)
        except ValueError:
            raise BadRequestError("start_date 格式应为 YYYY-MM-DD", "VALIDATION_ERROR")
    if end_date:
        try:
            end_dt = datetime.combine(
                date.fromisoformat(end_date) + timedelta(days=1), datetime.min.time()
            ) - timedelta(hours=8)
        except ValueError:
            raise BadRequestError("end_date 格式应为 YYYY-MM-DD", "VALIDATION_ERROR")
    if start_dt and end_dt and end_dt <= start_dt:
        raise BadRequestError("end_date 不能早于 start_date", "VALIDATION_ERROR")
    return start_dt, end_dt


# ---------- 反馈处理 ----------
@router.get("/feedbacks")
def admin_feedbacks(
    request: Request,
    status: Optional[str] = Query(None),
    type: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: User = Depends(FEEDBACK_MANAGE),
    db: Session = Depends(get_db),
):
    query = db.query(Feedback)
    if status:
        query = query.filter(Feedback.status == status)
    if type:
        query = query.filter(Feedback.type == type)
    if keyword:
        pattern = f"%{keyword.strip()}%"
        query = query.filter(Feedback.title.ilike(pattern) | Feedback.content.ilike(pattern))
    query = query.order_by(Feedback.created_at.desc(), Feedback.id.desc())
    items, total = paginate(query, page, page_size)
    return ok(
        request,
        page_data([FeedbackOut.model_validate(item).model_dump() for item in items], page, page_size, total),
    )


@router.get("/feedbacks/{feedback_id}")
def admin_feedback_detail(
    feedback_id: int,
    request: Request,
    user: User = Depends(FEEDBACK_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Feedback, feedback_id, "反馈")
    return ok(request, FeedbackOut.model_validate(row).model_dump())


@router.patch("/feedbacks/{feedback_id}")
def admin_feedback_handle(
    feedback_id: int,
    payload: FeedbackHandleIn,
    request: Request,
    user: User = Depends(FEEDBACK_MANAGE),
    db: Session = Depends(get_db),
):
    row = get_or_404(db, Feedback, feedback_id, "反馈")
    if payload.status is None and payload.reply is None:
        raise BadRequestError("status 与 reply 至少提供一项", "VALIDATION_ERROR")
    if payload.status is not None:
        row.status = payload.status
    if payload.reply is not None:
        row.reply = payload.reply
    row.handled_by = user.id
    row.handled_at = utcnow()
    log_operation(db, request, user, "feedback.handle", "feedback", row.id, detail={"status": row.status})
    db.commit()
    db.refresh(row)
    return ok(request, FeedbackOut.model_validate(row).model_dump())

