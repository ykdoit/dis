"""文件上传、元数据查询与逻辑删除接口。"""
import hashlib
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import get_current_user, require_permission
from app.core.errors import AppError, BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.responses import ok
from app.core.utils import utcnow
from app.models.civic import Content, Feedback, FileRecord, User
from app.services.audit import log_operation

router = APIRouter()

FILE_MANAGE = require_permission("file:manage")

MAX_FILE_SIZE = 20 * 1024 * 1024
ALLOWED_EXTENSIONS = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".csv": "text/csv",
    ".txt": "text/plain",
    ".mp4": "video/mp4",
    ".mp3": "audio/mpeg",
}
ALLOWED_SCENES = {
    "feedback", "avatar", "content", "place", "banner", "other", "animation",
    "cover", "video", "audio", "attachment", "courseware",
}


def _file_dict(row: FileRecord, include_uploader: bool = False) -> dict:
    data = {
        "id": row.id,
        "url": row.url,
        "filename": row.original_name,
        "mime_type": row.mime_type,
        "size": row.size,
        "sha256": row.sha256,
        "scene": row.scene,
        "uploader_id": row.uploader_id,
        "status": row.status,
        "created_at": row.created_at,
    }
    if include_uploader:
        data["stored_name"] = row.stored_name
        data["relative_path"] = row.relative_path
    return data


@router.get("")
def list_files(
    request: Request,
    scene: Optional[str] = None,
    mime_type: Optional[str] = None,
    keyword: Optional[str] = None,
    status: Optional[str] = "ready",
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(FILE_MANAGE),
    db: Session = Depends(get_db),
):
    """媒体资源库分页列表，支持按场景、MIME、关键词与状态筛选。"""
    from sqlalchemy import or_

    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    query = db.query(FileRecord)
    if status:
        query = query.filter(FileRecord.status == status)
    if scene:
        query = query.filter(FileRecord.scene == scene)
    if mime_type:
        query = query.filter(FileRecord.mime_type.like(f"{mime_type}%"))
    if keyword:
        query = query.filter(
            or_(
                FileRecord.original_name.ilike(f"%{keyword.strip()}%"),
                FileRecord.id.ilike(f"%{keyword.strip()}%"),
            )
        )
    total = query.count()
    rows = query.order_by(FileRecord.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return ok(
        request,
        {
            "items": [_file_dict(row, include_uploader=True) for row in rows],
            "total": total,
            "page": page,
            "page_size": page_size,
        },
    )


@router.post("")
async def upload_file(
    request: Request,
    file: UploadFile = File(...),
    scene: str = Form(default="other"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if scene not in ALLOWED_SCENES:
        raise BadRequestError("文件场景不正确", "VALIDATION_ERROR")
    filename = (file.filename or "").strip()
    if not filename:
        raise BadRequestError("缺少文件名", "VALIDATION_ERROR")
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise AppError("UNSUPPORTED_MEDIA_TYPE", "不支持的文件类型", 415)
    content = await file.read()
    if not content:
        raise BadRequestError("文件内容为空", "VALIDATION_ERROR")
    if len(content) > MAX_FILE_SIZE:
        raise AppError("PAYLOAD_TOO_LARGE", "文件大小超过 20MB 限制", 413)
    detected = ALLOWED_EXTENSIONS[suffix]
    declared = (file.content_type or "").lower()
    if suffix not in (".csv", ".txt") and declared and declared not in (
        detected,
        "application/octet-stream",
    ):
        if not (detected.startswith("image/") and declared.startswith("image/")):
            raise AppError("UNSUPPORTED_MEDIA_TYPE", "文件 MIME 类型与扩展名不匹配", 415)
    file_id = str(uuid4())
    stored_name = f"{file_id}{suffix}"
    relative_dir = Path("civic") / scene
    relative_path = str(relative_dir / stored_name)
    abs_dir = settings.data_dir / relative_dir
    abs_dir.mkdir(parents=True, exist_ok=True)
    abs_path = abs_dir / stored_name
    abs_path.write_bytes(content)
    record = FileRecord(
        id=file_id,
        uploader_id=user.id,
        scene=scene,
        original_name=filename[:255],
        stored_name=stored_name,
        relative_path=relative_path,
        url=f"/files/{relative_path}",
        mime_type=detected,
        size=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        status="ready",
    )
    db.add(record)
    log_operation(db, request, user, "file.upload", "file", file_id, detail={"size": len(content), "scene": scene})
    db.commit()
    db.refresh(record)
    return ok(request, _file_dict(record), status_code=201)


@router.get("/{file_id}/associations")
def get_file_associations(
    request: Request,
    file_id: str,
    user: User = Depends(FILE_MANAGE),
    db: Session = Depends(get_db),
):
    """返回文件被内容、轮播、场所等业务记录引用的清单。"""
    from app.models.civic import Activity, Banner, News, Place, PromoColumn

    row = db.get(FileRecord, file_id)
    if row is None or row.status == "deleted":
        raise NotFoundError("文件不存在")
    refs = []
    for content in db.query(Content).all():
        attachments = content.attachments or []
        hay = repr(attachments)
        if file_id in hay or (content.cover_url and file_id in content.cover_url):
            refs.append({"type": "content", "id": content.id, "title": content.title})
    for banner in db.query(Banner).filter(Banner.image_url.isnot(None)).all():
        if banner.image_url and file_id in banner.image_url:
            refs.append({"type": "banner", "id": banner.id, "title": banner.title})
    for activity in db.query(Activity).filter(Activity.cover_url.isnot(None)).all():
        if activity.cover_url and file_id in activity.cover_url:
            refs.append({"type": "activity", "id": activity.id, "title": activity.title})
    for place in db.query(Place).all():
        if file_id in repr(place.images or []):
            refs.append({"type": "place", "id": place.id, "title": place.name})
    for news in db.query(News).filter(News.cover_url.isnot(None)).all():
        if news.cover_url and file_id in news.cover_url:
            refs.append({"type": "news", "id": news.id, "title": news.title})
    for col in db.query(PromoColumn).filter(PromoColumn.cover_url.isnot(None)).all():
        if col.cover_url and file_id in col.cover_url:
            refs.append({"type": "promo_column", "id": col.id, "title": col.name})
    return ok(request, {"file_id": file_id, "references": refs, "usage_count": len(refs)})


@router.get("/{file_id}")
def get_file(
    request: Request,
    file_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(FileRecord, file_id)
    if row is None or row.status == "deleted":
        raise NotFoundError("文件不存在")
    is_owner = row.uploader_id == user.id
    is_admin = user.user_type == "admin" and user.has_permission("file:manage")
    if not (is_owner or is_admin):
        raise ForbiddenError("无权访问该文件")
    return ok(request, _file_dict(row, include_uploader=True))


@router.delete("/{file_id}")
def delete_file(
    request: Request,
    file_id: str,
    user: User = Depends(FILE_MANAGE),
    db: Session = Depends(get_db),
):
    row = db.get(FileRecord, file_id)
    if row is None or row.status == "deleted":
        raise NotFoundError("文件不存在")
    referenced = False
    for feedback in db.query(Feedback).all():
        if file_id in (feedback.attachment_ids or []):
            referenced = True
            break
    if not referenced:
        for content in db.query(Content).all():
            attachments = content.attachments or []
            for item in attachments:
                if isinstance(item, dict) and (item.get("id") == file_id or item.get("file_id") == file_id):
                    referenced = True
                    break
                if isinstance(item, str) and file_id in item:
                    referenced = True
                    break
            if referenced:
                break
    if referenced:
        raise ConflictError("文件已被引用，不能删除")
    row.status = "deleted"
    row.deleted_at = utcnow()
    log_operation(db, request, user, "file.delete", "file", file_id)
    db.commit()
    return Response(status_code=204)
