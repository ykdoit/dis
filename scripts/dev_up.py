"""后台拉起前后端（本机验证用）。

用法：python3 scripts/dev_up.py [backend_port] [frontend_port]
日志写到 .maclaw-tmp 下，pid 写到 parse。
"""
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import List, Optional

ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = Path("/Users/yangkang/lizong/.maclaw-tmp")
LOG_DIR.mkdir(parents=True, exist_ok=True)

backend_port = sys.argv[1] if len(sys.argv) > 1 else "8000"
frontend_port = sys.argv[2] if len(sys.argv) > 2 else "5173"


def launch(name: str, cmd: List[str], cwd: Path, env: Optional[dict] = None) -> None:
    log = open(LOG_DIR / f"{name}.log", "a")
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        stdout=log,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
        env=env,
    )
    (LOG_DIR / f"{name}.pid").write_text(str(proc.pid))
    print(f"{name} started pid={proc.pid}")


if __name__ == "__main__":
    launch(
        "uvicorn",
        [str(ROOT / "backend/.venv/bin/uvicorn"), "app.main:app", "--port", backend_port, "--log-level", "warning"],
        ROOT / "backend",
    )

    env = dict(os.environ)
    env["PATH"] = "/opt/homebrew/bin:" + env.get("PATH", "")
    launch(
        "vite",
        ["/opt/homebrew/bin/npm", "run", "dev", "--", "--port", frontend_port, "--strictPort"],
        ROOT / "frontend",
        env,
    )
    time.sleep(4)
