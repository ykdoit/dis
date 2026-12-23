"""科普系统健康检查与依赖状态。"""
from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.responses import ok
from app.core.utils import utcnow

router = APIRouter(tags=["健康检查"])


@router.get("/health")
def health(request: Request, db: Session = Depends(get_db)):
    database = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        database = "error"
    data = {
        "status": "ok" if database == "ok" else "degraded",
        "app": settings.app_name,
        "database": database,
        "timestamp": utcnow().isoformat() + "Z",
    }
    return ok(request, data, status_code=200 if database == "ok" else 503)
