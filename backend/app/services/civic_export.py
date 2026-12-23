"""CSV/XLSX 导出与解析辅助。"""
import csv
import io
import re
import zipfile
from typing import Dict, List, Sequence

from defusedxml import ElementTree as ET
from fastapi import Response

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
CSV_MIME = "text/csv; charset=utf-8"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def _xml_escape(value) -> str:
    text = "" if value is None else str(value)
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _col_name(index: int) -> str:
    name = ""
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        name = chr(65 + rem) + name
    return name


def build_xlsx(sheets: Sequence[tuple]) -> bytes:
    """sheets: [(sheet_name, rows)]，rows 为二维值列表。"""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        content_types = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                         '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
                         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
                         '<Default Extension="xml" ContentType="application/xml"/>']
        for idx, _ in enumerate(sheets, start=1):
            content_types.append(
                f'<Override PartName="/xl/worksheets/sheet{idx}.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            )
        content_types.append(
            '<Override PartName="/xl/workbook.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        )
        content_types.append("</Types>")
        zf.writestr("[Content_Types].xml", "".join(content_types))
        zf.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="xl/workbook.xml"/></Relationships>',
        )
        workbook_sheets = []
        workbook_rels = []
        for idx, (name, _rows) in enumerate(sheets, start=1):
            workbook_sheets.append(
                f'<sheet name="{_xml_escape(name[:31])}" sheetId="{idx}" r:id="rId{idx}"/>'
            )
            workbook_rels.append(
                f'<Relationship Id="rId{idx}" '
                'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                f'Target="worksheets/sheet{idx}.xml"/>'
            )
        zf.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets>{"".join(workbook_sheets)}</sheets></workbook>',
        )
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'{"".join(workbook_rels)}</Relationships>',
        )
        for idx, (_name, rows) in enumerate(sheets, start=1):
            parts = [
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>',
            ]
            for r_idx, row in enumerate(rows, start=1):
                parts.append(f'<row r="{r_idx}">')
                for c_idx, value in enumerate(row):
                    ref = f"{_col_name(c_idx)}{r_idx}"
                    if value is None:
                        continue
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        parts.append(f'<c r="{ref}"><v>{value}</v></c>')
                    else:
                        parts.append(
                            f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{_xml_escape(value)}</t></is></c>'
                        )
                parts.append("</row>")
            parts.append("</sheetData></worksheet>")
            zf.writestr(f"xl/worksheets/sheet{idx}.xml", "".join(parts))
    return buffer.getvalue()


def build_table_response(headers: Sequence[str], rows: Sequence[Sequence], fmt: str, basename: str) -> Response:
    fmt = (fmt or "csv").lower()
    if fmt == "xlsx":
        content = build_xlsx([(basename or "export", [list(headers), *[list(row) for row in rows]])])
        return Response(
            content=content,
            media_type=XLSX_MIME,
            headers={"Content-Disposition": f'attachment; filename="{basename}.xlsx"'},
        )
    if fmt != "csv":
        from app.core.errors import BadRequestError

        raise BadRequestError("导出格式仅支持 csv 或 xlsx", "VALIDATION_ERROR")
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["" if h is None else h for h in headers])
    for row in rows:
        writer.writerow(["" if v is None else v for v in row])
    return Response(
        content=buffer.getvalue().encode("utf-8-sig"),
        media_type=CSV_MIME,
        headers={"Content-Disposition": f'attachment; filename="{basename}.csv"'},
    )


def parse_table(content: bytes, filename: str) -> List[Dict[str, str]]:
    """解析 CSV/XLSX 首个工作表，返回按表头映射的行字典列表（空行跳过）。"""
    lower = (filename or "").lower()
    if lower.endswith(".xlsx"):
        rows = _parse_xlsx(content)
    else:
        text = content.decode("utf-8-sig", errors="replace")
        rows = [row for row in csv.reader(io.StringIO(text))]
    if not rows:
        return []
    headers = [str(cell).strip() for cell in rows[0]]
    result: List[Dict[str, str]] = []
    for row in rows[1:]:
        if not any(str(cell).strip() for cell in row):
            continue
        item = {}
        for idx, header in enumerate(headers):
            if not header:
                continue
            item[header] = str(row[idx]).strip() if idx < len(row) and row[idx] is not None else ""
        result.append(item)
    return result


def _parse_xlsx(content: bytes) -> List[List[str]]:
    from app.core.errors import BadRequestError

    try:
        zf = zipfile.ZipFile(io.BytesIO(content))
    except zipfile.BadZipFile:
        raise BadRequestError("XLSX 文件格式不正确", "VALIDATION_ERROR")
    with zf:
        shared: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", NS):
                texts = [node.text or "" for node in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")]
                shared.append("".join(texts))
        sheet_name = None
        for name in sorted(zf.namelist()):
            if name.startswith("xl/worksheets/sheet") and name.endswith(".xml"):
                sheet_name = name
                break
        if sheet_name is None:
            raise BadRequestError("XLSX 缺少工作表", "VALIDATION_ERROR")
        root = ET.fromstring(zf.read(sheet_name))
        rows: List[List[str]] = []
        for row_el in root.findall(".//m:sheetData/m:row", NS):
            cells: Dict[int, str] = {}
            for c in row_el.findall("m:c", NS):
                ref = c.get("r", "")
                match = re.match(r"([A-Z]+)", ref)
                col_idx = 0
                if match:
                    for ch in match.group(1):
                        col_idx = col_idx * 26 + (ord(ch) - 64)
                    col_idx -= 1
                ctype = c.get("t", "")
                value = ""
                if ctype == "inlineStr":
                    value = "".join(t.text or "" for t in c.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"))
                else:
                    v = c.find("m:v", NS)
                    raw = v.text if v is not None and v.text is not None else ""
                    if ctype == "s":
                        try:
                            value = shared[int(raw)]
                        except (ValueError, IndexError):
                            value = ""
                    elif ctype == "b":
                        value = "TRUE" if raw == "1" else "FALSE"
                    else:
                        value = raw
                cells[col_idx] = value
            if cells:
                width = max(cells) + 1
                rows.append([cells.get(i, "") for i in range(width)])
        return rows
