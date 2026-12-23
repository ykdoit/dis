"""后台管理 REST 路由聚合入口：/api/v1/admin/**。

按业务域拆分为 admin_content（内容生产与审核）、admin_places_quiz（场所/题库/答题活动）
与 admin_system（用户/角色/配置/字典/反馈/统计/日志），这里统一聚合。
"""
from fastapi import APIRouter

from app.api.v1 import admin_content, admin_ext, admin_places_quiz, admin_system

router = APIRouter()
router.include_router(admin_content.router, prefix="/admin")
router.include_router(admin_places_quiz.router, prefix="/admin")
router.include_router(admin_ext.router, prefix="/admin")
router.include_router(admin_system.router)
