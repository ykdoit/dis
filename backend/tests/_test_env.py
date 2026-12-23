"""测试环境隔离：将 SQLite 数据库与文件存储指向临时目录，避免污染 backend/data/natdis.db。"""
import atexit
import os
import secrets
import shutil
import tempfile
from pathlib import Path
from typing import Optional

_ROOT: Optional[Path] = None


def make_test_password(prefix: str = "Test") -> str:
    """生成满足复杂度要求的临时测试密码，避免在源码中硬编码凭据。"""
    return f"{prefix}{secrets.token_hex(6)}9"


def prepare_test_env() -> Path:
    """在导入 app 之前调用，设置独立的 DATA_DIR 与 DATABASE_URL。"""
    global _ROOT
    if _ROOT is not None:
        return _ROOT
    existing = os.environ.get("NATDIS_TEST_TMPDIR")
    if existing and os.environ.get("NATDIS_TEST_ENV") == "1":
        _ROOT = Path(existing)
        return _ROOT
    root = Path(tempfile.mkdtemp(prefix="natdis-test-"))
    data_dir = root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    os.environ["DATA_DIR"] = str(data_dir)
    os.environ["DATABASE_URL"] = f"sqlite:///{data_dir / 'natdis-test.db'}"
    os.environ["NATDIS_TEST_TMPDIR"] = str(root)
    os.environ["NATDIS_TEST_ENV"] = "1"
    _ROOT = root
    atexit.register(shutil.rmtree, root, ignore_errors=True)
    return root
