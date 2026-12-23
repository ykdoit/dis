"""本地文件存储。业务代码只通过 FileStore 接口读写文件，数据库里只存相对路径。"""
import json
from pathlib import Path

from app.core.config import settings


class LocalFileStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        for sub in ("basemap", "raw", "layers", "runs", "reports", "videos", "model_configs"):
            (self.root / sub).mkdir(parents=True, exist_ok=True)

    def run_dir(self, run_id: str) -> str:
        rel = f"runs/{run_id}"
        (self.root / rel).mkdir(parents=True, exist_ok=True)
        return rel

    def save_json(self, rel: str, data: dict) -> str:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return rel

    def abs_path(self, rel: str) -> Path:
        return self.root / rel

    def url(self, rel: str) -> str:
        return f"/files/{rel}"


file_store = LocalFileStore(settings.data_dir)
