from datetime import datetime


def utcnow() -> datetime:
    """统一时间来源，后续换带时区时间只改这里。"""
    return datetime.utcnow()
