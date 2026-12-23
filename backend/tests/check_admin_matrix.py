"""管理后台功能矩阵检查：.venv/bin/python tests/check_admin_matrix.py"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "管理后台功能实现对照.md"


def main() -> None:
    assert DOC.exists(), f"缺少功能矩阵文档: {DOC}"
    text = DOC.read_text(encoding="utf-8")
    rows = {}
    for line in text.splitlines():
        match = re.match(r"^\|\s*(ADM-\d{3})\s*\|(.+)\|$", line)
        if not match:
            continue
        code = match.group(1)
        cells = [cell.strip() for cell in match.group(2).split("|")]
        assert len(cells) >= 5, f"{code} 列数不足: {line}"
        rows[code] = cells

    expected = {f"ADM-{index:03d}" for index in range(1, 49)}
    missing = sorted(expected - set(rows))
    extra = sorted(set(rows) - expected)
    assert not missing, f"矩阵缺少编号: {missing}"
    assert not extra, f"矩阵存在未知编号: {extra}"

    for code in sorted(expected):
        cells = rows[code]
        backend, frontend, status = cells[2], cells[3], cells[4]
        assert status == "已实现", f"{code} 状态不是已实现: {status}"
        assert "/admin" in backend or "/files" in backend, f"{code} 缺少后端接口: {backend}"
        assert frontend and frontend != "-", f"{code} 缺少前端入口"

    for rel in (
        "backend/app/api/v1/admin_ext.py",
        "backend/app/api/v1/admin_system.py",
        "backend/app/api/v1/admin_places_quiz.py",
        "frontend/src/views/AdminConsole.vue",
        "frontend/src/components/AdminContentPanel.vue",
        "frontend/src/components/AdminStatsPanel.vue",
    ):
        assert (ROOT / rel).exists(), f"缺少实现文件: {rel}"

    print(f"ADMIN_MATRIX_OK ({len(rows)})")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as exc:
        print(f"ADMIN_MATRIX_FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
