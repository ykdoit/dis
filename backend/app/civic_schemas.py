"""科普系统 Pydantic 输入输出模型。

与既有推演系统 schemas.py 分离，避免影响既有接口契约。
"""
from datetime import datetime
from typing import Any, Dict, Generic, List, Literal, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PageData(BaseModel, Generic[T]):
    items: List[T]
    page: int
    page_size: int
    total: int
    total_pages: int


# ---------- 认证与权限 ----------
def normalize_phone_value(value: str) -> str:
    cleaned = value.strip().replace(" ", "").replace("-", "")
    if not cleaned.isdigit() or not 6 <= len(cleaned) <= 20:
        raise ValueError("手机号格式不正确")
    return cleaned


class RegisterIn(BaseModel):
    username: Optional[str] = Field(default=None, min_length=3, max_length=32)
    phone: str = Field(min_length=6, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    nickname: str = Field(default="", max_length=64)
    sms_code: Optional[str] = Field(default=None, max_length=8)

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        return normalize_phone_value(value)

    @field_validator("username")
    @classmethod
    def check_username(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        if not value:
            return None
        if not all(ch.isalnum() or ch == "_" for ch in value):
            raise ValueError("用户名仅支持字母、数字和下划线")
        return value

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
            raise ValueError("密码至少包含字母和数字")
        return value


class LoginIn(BaseModel):
    account: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)
    client: Literal["public", "admin"] = "public"


class SmsCodeIn(BaseModel):
    phone: str = Field(min_length=6, max_length=20)
    scene: Literal["login"] = "login"
    client: Literal["admin"] = "admin"

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        return normalize_phone_value(value)


class SmsLoginIn(BaseModel):
    phone: str = Field(min_length=6, max_length=20)
    code: str = Field(min_length=6, max_length=6)
    client: Literal["admin"] = "admin"

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        return normalize_phone_value(value)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.isdigit() or len(cleaned) != 6:
            raise ValueError("验证码格式不正确")
        return cleaned


class UserOut(BaseModel):
    id: int
    username: str
    phone: Optional[str] = None
    nickname: str = ""
    avatar_url: Optional[str] = None
    user_type: str
    status: str
    roles: List[str] = Field(default_factory=list)
    permissions: List[str] = Field(default_factory=list)
    last_login_at: Optional[datetime] = None
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class PermissionOut(ORMModel):
    id: int
    code: str
    name: str
    module: str = ""
    description: str = ""


class RoleIn(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=255)
    permission_codes: List[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=64)
    description: Optional[str] = Field(default=None, max_length=255)
    permission_codes: Optional[List[str]] = None


class RoleOut(ORMModel):
    id: int
    code: str
    name: str
    description: str = ""
    is_system: bool = False
    permission_codes: List[str] = Field(default_factory=list)


class UserStatusUpdate(BaseModel):
    status: Literal["active", "disabled"]


class UserRoleUpdate(BaseModel):
    role_codes: List[str] = Field(default_factory=list)


# ---------- 内容分类 ----------
class DisasterIn(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    icon_url: Optional[str] = Field(default=None, max_length=255)
    summary: str = Field(default="", max_length=255)
    description: str = ""
    sort_order: int = 0
    enabled: bool = True


class DisasterUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=64)
    icon_url: Optional[str] = Field(default=None, max_length=255)
    summary: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = None
    sort_order: Optional[int] = None
    enabled: Optional[bool] = None


class DisasterOut(ORMModel):
    id: int
    code: str
    name: str
    icon_url: Optional[str] = None
    summary: str = ""
    description: str = ""
    sort_order: int = 0
    enabled: bool = True
    created_at: datetime
    updated_at: datetime


class CategoryIn(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    disaster_id: Optional[int] = None
    sort_order: int = 0
    enabled: bool = True


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=64)
    disaster_id: Optional[int] = None
    sort_order: Optional[int] = None
    enabled: Optional[bool] = None


class CategoryOut(ORMModel):
    id: int
    code: str
    name: str
    disaster_id: Optional[int] = None
    sort_order: int = 0
    enabled: bool = True
    created_at: datetime
    updated_at: datetime


class ContentIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(default="", max_length=500)
    body: str = ""
    cover_url: Optional[str] = Field(default=None, max_length=255)
    content_type: Literal["article", "case", "guide", "video"] = "article"
    disaster_id: Optional[int] = None
    category_id: Optional[int] = None
    tags: List[str] = Field(default_factory=list)
    attachments: List[Any] = Field(default_factory=list)
    learning_minutes: int = Field(default=0, ge=0)


class ContentUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    summary: Optional[str] = Field(default=None, max_length=500)
    body: Optional[str] = None
    cover_url: Optional[str] = Field(default=None, max_length=255)
    content_type: Optional[Literal["article", "case", "guide", "video"]] = None
    disaster_id: Optional[int] = None
    category_id: Optional[int] = None
    tags: Optional[List[str]] = None
    attachments: Optional[List[Any]] = None
    learning_minutes: Optional[int] = Field(default=None, ge=0)


class ContentReviewIn(BaseModel):
    decision: Literal["approve", "reject"]
    comment: str = Field(default="", max_length=1000)

    @model_validator(mode="before")
    @classmethod
    def accept_action_alias(cls, data):
        if isinstance(data, dict) and "decision" not in data and "action" in data:
            action = data.get("action")
            if action == "approve":
                data = {**data, "decision": "approve"}
            elif action == "reject":
                data = {**data, "decision": "reject"}
        return data


class ContentOut(ORMModel):
    id: int
    title: str
    summary: str = ""
    body: str = ""
    cover_url: Optional[str] = None
    content_type: str = "article"
    disaster_id: Optional[int] = None
    category_id: Optional[int] = None
    status: str
    author_id: Optional[int] = None
    reviewer_id: Optional[int] = None
    review_comment: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    attachments: List[Any] = Field(default_factory=list)
    view_count: int = 0
    learning_minutes: int = 0
    published_at: Optional[datetime] = None
    offline_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class GuideIn(BaseModel):
    disaster_id: Optional[int] = None
    title: str = Field(min_length=1, max_length=200)
    stage: Literal["pre", "during", "after"] = "pre"
    summary: str = Field(default="", max_length=500)
    content: str = ""
    sort_order: int = 0


class GuideUpdate(BaseModel):
    disaster_id: Optional[int] = None
    title: Optional[str] = Field(default=None, max_length=200)
    stage: Optional[Literal["pre", "during", "after"]] = None
    summary: Optional[str] = Field(default=None, max_length=500)
    content: Optional[str] = None
    sort_order: Optional[int] = None


class GuideOut(ORMModel):
    id: int
    disaster_id: Optional[int] = None
    title: str
    stage: str
    summary: str = ""
    content: str = ""
    status: str
    sort_order: int = 0
    created_at: datetime
    updated_at: datetime


class SupplyIn(BaseModel):
    disaster_id: Optional[int] = None
    name: str = Field(min_length=1, max_length=128)
    quantity: str = Field(default="1", max_length=32)
    unit: str = Field(default="件", max_length=32)
    note: str = Field(default="", max_length=500)
    required: bool = True
    sort_order: int = 0


class SupplyUpdate(BaseModel):
    disaster_id: Optional[int] = None
    name: Optional[str] = Field(default=None, max_length=128)
    quantity: Optional[str] = Field(default=None, max_length=32)
    unit: Optional[str] = Field(default=None, max_length=32)
    note: Optional[str] = Field(default=None, max_length=500)
    required: Optional[bool] = None
    sort_order: Optional[int] = None


class SupplyOut(ORMModel):
    id: int
    disaster_id: Optional[int] = None
    name: str
    quantity: str
    unit: str
    note: str = ""
    required: bool = True
    sort_order: int = 0
    created_at: datetime
    updated_at: datetime


class BannerIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    image_url: str = Field(default="", max_length=255)
    link_url: Optional[str] = Field(default=None, max_length=255)
    position: str = Field(default="home", max_length=32)
    sort_order: int = 0
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    status: Literal["draft", "published", "offline"] = "draft"


class BannerUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    image_url: Optional[str] = Field(default=None, max_length=255)
    link_url: Optional[str] = Field(default=None, max_length=255)
    position: Optional[str] = Field(default=None, max_length=32)
    sort_order: Optional[int] = None
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    status: Optional[Literal["draft", "published", "offline"]] = None


class BannerOut(ORMModel):
    id: int
    title: str
    image_url: str
    link_url: Optional[str] = None
    position: str
    sort_order: int = 0
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    status: str
    created_at: datetime
    updated_at: datetime


class ActivityIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(default="", max_length=500)
    content: str = ""
    cover_url: Optional[str] = Field(default=None, max_length=255)
    location: str = Field(default="", max_length=255)
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    status: Literal["draft", "published", "offline"] = "draft"


class ActivityUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    summary: Optional[str] = Field(default=None, max_length=500)
    content: Optional[str] = None
    cover_url: Optional[str] = Field(default=None, max_length=255)
    location: Optional[str] = Field(default=None, max_length=255)
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    status: Optional[Literal["draft", "published", "offline"]] = None


class ActivityOut(ORMModel):
    id: int
    title: str
    summary: str = ""
    content: str = ""
    cover_url: Optional[str] = None
    location: str = ""
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    status: str
    created_at: datetime
    updated_at: datetime


class ContentStatusUpdate(BaseModel):
    status: Literal["draft", "pending_review", "published", "rejected", "offline"]


# ---------- 避难场所 ----------
class PlaceCategoryIn(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    capacity: int = Field(default=0, ge=0)
    level: str = Field(default="", max_length=32)
    sort_order: int = 0


class PlaceCategoryOut(ORMModel):
    id: int
    code: str
    name: str
    capacity: int = 0
    level: str = ""
    sort_order: int = 0


class PlaceIn(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    address: str = Field(min_length=1, max_length=255)
    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-90, le=90)
    category_id: Optional[int] = None
    disaster_id: Optional[int] = None
    capacity: int = Field(default=0, ge=0)
    level: str = Field(default="", max_length=32)
    contact_phone: str = Field(default="", max_length=32)
    open_hours: str = Field(default="", max_length=128)
    description: str = ""
    facilities: List[str] = Field(default_factory=list)
    images: List[str] = Field(default_factory=list)


class PlaceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=128)
    address: Optional[str] = Field(default=None, max_length=255)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    category_id: Optional[int] = None
    disaster_id: Optional[int] = None
    capacity: Optional[int] = Field(default=None, ge=0)
    level: Optional[str] = Field(default=None, max_length=32)
    contact_phone: Optional[str] = Field(default=None, max_length=32)
    open_hours: Optional[str] = Field(default=None, max_length=128)
    description: Optional[str] = None
    facilities: Optional[List[str]] = None
    images: Optional[List[str]] = None


class PlaceOut(ORMModel):
    id: int
    name: str
    address: str
    longitude: float
    latitude: float
    category_id: Optional[int] = None
    disaster_id: Optional[int] = None
    capacity: int = 0
    level: str = ""
    contact_phone: str = ""
    open_hours: str = ""
    description: str = ""
    facilities: List[str] = Field(default_factory=list)
    images: List[str] = Field(default_factory=list)
    status: str
    operation_status: str = "open"
    created_by: Optional[int] = None
    created_at: datetime
    updated_at: datetime


# ---------- 题库与考试 ----------
class QuestionIn(BaseModel):
    disaster_id: Optional[int] = None
    question_type: Literal["single", "multiple", "judge"] = "single"
    stem: str = Field(min_length=1)
    options: List[Dict[str, Any]] = Field(default_factory=list)
    answer: List[int] = Field(default_factory=list)
    analysis: str = ""
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    score: int = Field(default=10, ge=1, le=100)
    enabled: bool = True


class QuestionUpdate(BaseModel):
    disaster_id: Optional[int] = None
    question_type: Optional[Literal["single", "multiple", "judge"]] = None
    stem: Optional[str] = None
    options: Optional[List[Dict[str, Any]]] = None
    answer: Optional[List[int]] = None
    analysis: Optional[str] = None
    difficulty: Optional[Literal["easy", "medium", "hard"]] = None
    score: Optional[int] = Field(default=None, ge=1, le=100)
    enabled: Optional[bool] = None


class QuestionOut(ORMModel):
    id: int
    disaster_id: Optional[int] = None
    question_type: str
    stem: str
    options: List[Dict[str, Any]] = Field(default_factory=list)
    answer: List[int] = Field(default_factory=list)
    analysis: str = ""
    difficulty: str = "medium"
    score: int = 10
    enabled: bool = True
    created_at: datetime
    updated_at: datetime


class QuestionPublicOut(ORMModel):
    id: int
    disaster_id: Optional[int] = None
    question_type: str
    stem: str
    options: List[Dict[str, Any]] = Field(default_factory=list)
    difficulty: str = "medium"
    score: int = 10


class ExamIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=500)
    question_ids: List[int] = Field(default_factory=list)
    pass_score: int = Field(default=60, ge=0, le=1000)
    duration_minutes: int = Field(default=10, ge=1, le=600)


class ExamUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    description: Optional[str] = Field(default=None, max_length=500)
    question_ids: Optional[List[int]] = None
    pass_score: Optional[int] = Field(default=None, ge=0, le=1000)
    duration_minutes: Optional[int] = Field(default=None, ge=1, le=600)


class ExamOut(ORMModel):
    id: int
    title: str
    description: str = ""
    question_ids: List[int] = Field(default_factory=list)
    pass_score: int = 60
    duration_minutes: int = 10
    created_at: datetime
    updated_at: datetime


class QuizActivityIn(BaseModel):
    exam_id: int
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=500)
    cover_url: Optional[str] = Field(default=None, max_length=255)
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    max_attempts: int = Field(default=1, ge=1, le=100)
    pass_score: int = Field(default=60, ge=0, le=1000)


class QuizActivityUpdate(BaseModel):
    exam_id: Optional[int] = None
    title: Optional[str] = Field(default=None, max_length=200)
    description: Optional[str] = Field(default=None, max_length=500)
    cover_url: Optional[str] = Field(default=None, max_length=255)
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    max_attempts: Optional[int] = Field(default=None, ge=1, le=100)
    pass_score: Optional[int] = Field(default=None, ge=0, le=1000)
    status: Optional[Literal["draft", "published", "ended", "offline"]] = None


class QuizActivityOut(ORMModel):
    id: int
    exam_id: int
    title: str
    description: str = ""
    cover_url: Optional[str] = None
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    max_attempts: int = 1
    pass_score: int = 60
    status: str
    created_at: datetime
    updated_at: datetime


class QuizAnswerItem(BaseModel):
    question_id: int
    option_ids: List[int] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def accept_answers_alias(cls, data):
        if isinstance(data, dict) and "option_ids" not in data and "answers" in data:
            data = {**data, "option_ids": data.get("answers") or []}
        return data


class QuizSubmitIn(BaseModel):
    activity_id: Optional[int] = None
    answers: List[QuizAnswerItem] = Field(default_factory=list)
    duration_seconds: int = Field(default=0, ge=0, le=86400)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class ProfileUpdateIn(BaseModel):
    nickname: Optional[str] = Field(default=None, max_length=64)
    avatar_url: Optional[str] = Field(default=None, max_length=255)


class LearningRecordIn(BaseModel):
    content_id: int
    duration_seconds: int = Field(default=0, ge=0, le=86400)
    progress: int = Field(default=0, ge=0, le=100)


class QuizAttemptOut(ORMModel):
    id: str
    activity_id: int
    exam_id: Optional[int] = None
    user_id: int
    status: str
    score: int
    passed: bool
    correct_count: int
    total_count: int
    answers: List[Dict[str, Any]] = Field(default_factory=list)
    started_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    duration_seconds: int = 0
    created_at: datetime


class LearningRecordOut(ORMModel):
    id: int
    user_id: int
    content_id: int
    duration_seconds: int = 0
    progress: int = 0
    created_at: datetime
    updated_at: datetime


# ---------- 反馈与日志 ----------
class FeedbackIn(BaseModel):
    type: str = Field(default="other", min_length=1, max_length=32)
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    contact: Optional[str] = Field(default=None, max_length=64)
    attachment_ids: List[str] = Field(default_factory=list)


class FeedbackHandleIn(BaseModel):
    status: Optional[Literal["pending", "processing", "resolved", "closed"]] = None
    reply: Optional[str] = Field(default=None, max_length=4000)


class FeedbackOut(ORMModel):
    id: int
    user_id: int
    type: str
    title: str
    content: str
    contact: Optional[str] = None
    attachment_ids: List[str] = Field(default_factory=list)
    status: str
    reply: Optional[str] = None
    handled_by: Optional[int] = None
    handled_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class OperationLogOut(ORMModel):
    id: int
    operator_id: Optional[int] = None
    operator_name: str = ""
    action: str
    resource_type: str = ""
    resource_id: Optional[str] = None
    method: str = ""
    path: str = ""
    request_id: str = ""
    ip: str = ""
    result: str
    detail: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class LoginLogOut(ORMModel):
    id: int
    user_id: Optional[int] = None
    account: str
    success: bool
    failure_reason: Optional[str] = None
    ip: str = ""
    user_agent: str = ""
    created_at: datetime


# ---------- 文件与系统配置 ----------
class FileOut(ORMModel):
    id: str
    uploader_id: Optional[int] = None
    scene: str
    original_name: str
    stored_name: str
    relative_path: str
    url: str
    mime_type: str
    size: int
    sha256: str
    status: str
    created_at: datetime


class SystemConfigIn(BaseModel):
    key: str = Field(min_length=1, max_length=128)
    value: Any
    description: str = Field(default="", max_length=255)


class SystemConfigUpdate(BaseModel):
    value: Any
    description: Optional[str] = Field(default=None, max_length=255)


class SystemConfigOut(ORMModel):
    id: int
    key: str
    value: Any
    description: str = ""
    updated_by: Optional[int] = None
    updated_at: datetime


class DictTypeIn(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=255)


class DictTypeOut(ORMModel):
    id: int
    code: str
    name: str
    description: str = ""


class DictItemIn(BaseModel):
    label: str = Field(min_length=1, max_length=64)
    value: str = Field(min_length=1, max_length=64)
    sort_order: int = 0
    enabled: bool = True


class DictItemOut(ORMModel):
    id: int
    dict_id: int
    label: str
    value: str
    sort_order: int = 0
    enabled: bool = True
