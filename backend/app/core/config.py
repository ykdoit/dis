"""配置。所有可调项都从环境变量 / .env 读取，默认值指向 backend/data 本地目录。"""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    app_name: str = "自然灾害推演模拟系统"
    api_prefix: str = "/api/v1"
    data_dir: Path = BASE_DIR / "data"
    database_url: str = ""
    # 一期不使用队列，用进程内信号量限流
    max_concurrent_runs: int = 1
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:5180", "http://127.0.0.1:5180"]
    # 认证与安全：生产环境必须通过环境变量覆盖 JWT_SECRET 与种子管理员密码
    jwt_secret: str = "natdis-dev-secret-change-me-please-32bytes"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 120
    refresh_token_expire_days: int = 7
    refresh_cookie_name: str = "nd_refresh"
    refresh_cookie_path: str = "/api/v1/auth"
    cookie_secure: bool = False
    seed_admin_username: str = "admin"
    seed_admin_password: str = "Admin@123456"
    seed_admin_nickname: str = "系统管理员"
    seed_admin_phone: str = "13800000000"
    sms_verification_enabled: bool = False
    # 本地模拟短信：开发/联调时在发送接口返回 debug_code，生产环境应关闭
    sms_mock_enabled: bool = True
    sms_code_ttl_seconds: int = 300
    sms_code_resend_seconds: int = 60
    sms_code_max_attempts: int = 5

    def model_post_init(self, __context) -> None:
        if not self.database_url:
            self.database_url = f"sqlite:///{self.data_dir / 'natdis.db'}"
        self.data_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
