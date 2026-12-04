"""점검 체크리스트 엑셀 시트 (12/1 결정 A+B, ② AI·배포)

A: 6단계 보고서 안에 '점검 체크리스트' 시트 (4단계에서 고른 결과·메모까지)
B: 3·4단계에서 내려받는 점검표 파일 (인쇄해서 현장에 들고 가 표시하는 용도)
보고서 양식(④ 담당)은 바꾸지 않고, 이 코드가 시트를 새로 만든다.
"""

from datetime import date
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

SHEET_NAME = "점검 체크리스트"
RESULTS = ["적합", "부적합", "해당없음"]
FONT = "맑은 고딕"
HEAD_FILL = PatternFill("solid", fgColor="DCE6F1")   # 보고서 양식 머리글 색과 같게
HAND_FILL = PatternFill("solid", fgColor="FFF2CC")   # 노란색 = 출력 후 손으로 적는 칸 (보고서와 같은 약속)
THIN = Side(style="thin", color="808080")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
COLUMNS = [("번호", 6), ("점검 항목", 52), ("근거", 30), ("결과 (적합·부적합·해당없음)", 28), ("메모", 30)]  # 12/4: 머리글 한 줄
TABLE_ROW = 6  # 표 머리글 줄


def write_checklist(ws, checklist: list[dict], site: dict | None, today: date | None, blank: bool) -> None:
    """ws에 점검표를 그린다. blank=True면 결과·메모를 비워 둔다(인쇄용)."""
    site = site or {}
    ws["A1"] = "점검 체크리스트"
    ws["A1"].font = Font(name=FONT, size=14, bold=True)
    ws["A2"] = (
        "현장에서 항목별로 적합·부적합·해당없음 중 하나에 표시하고, 부적합인 경우 문제 내용을 메모란에 기재합니다."
        if blank else "현장 점검(4단계)에서 선택한 결과입니다. 결과가 비어 있는 항목은 아직 점검하지 않은 항목입니다."
    )
    ws["A2"].font = Font(name=FONT, size=9, color="595959")
    info = [
        ("업종", site.get("업종", "")),
        ("주요 작업", ", ".join(site.get("주요작업", []))),
        ("점검일", "" if blank or today is None else today.isoformat()),
        ("점검자", ""),
    ]
    for i, (label, value) in enumerate(info):
        row = 3 + i // 2
        col = 1 + (i % 2) * 3
        head = ws.cell(row=row, column=col, value=label)
        head.font, head.fill, head.border = Font(name=FONT, size=10, bold=True), HEAD_FILL, BOX
        cell = ws.cell(row=row, column=col + 1, value=value)
        cell.font, cell.border = Font(name=FONT, size=10), BOX
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        units = sum(1.8 if ord(ch) > 0x2E80 else 1.0 for ch in str(value))
        width = COLUMNS[col][1] - 1  # 값 칸(col+1)의 너비
        ws.row_dimensions[row].height = max(ws.row_dimensions[row].height or 18, -(-units // width) * 14 + 6)
        if not value:
            cell.fill = HAND_FILL
    for col, (name, width) in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=TABLE_ROW, column=col, value=name)
        cell.font = Font(name=FONT, size=10, bold=True)
        cell.fill, cell.border = HEAD_FILL, BOX
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[cell.column_letter].width = width
    ws.row_dimensions[TABLE_ROW].height = 24

    rows = checklist or []
    for i, item in enumerate(rows, start=1):
        r = TABLE_ROW + i
        result = "" if blank else (item.get("결과") or "")
        memo = "" if blank else (item.get("메모") or "")
        values = [item.get("번호", i), item.get("항목", ""), item.get("근거") or "앱 목록에 없음", result, memo]
        for col, value in enumerate(values, start=1):
            cell = ws.cell(row=r, column=col, value=value)
            cell.font, cell.border = Font(name=FONT, size=10), BOX
            cell.alignment = Alignment(vertical="center", wrap_text=True, horizontal="center" if col in (1, 4) else "left")
            if col in (4, 5) and not value:
                cell.fill = HAND_FILL
        if result == "부적합":
            ws.cell(row=r, column=4).font = Font(name=FONT, size=10, bold=True, color="C00000")
        units = max(sum(1.8 if ord(ch) > 0x2E80 else 1.0 for ch in str(v)) / (COLUMNS[c - 1][1] - 1)
                    for c, v in enumerate(values, start=1))
        ws.row_dimensions[r].height = max(36, -(-units // 1) * 14 + 8)  # 긴 항목·근거도 다 보이게 (12/4)
    if rows:
        last = TABLE_ROW + len(rows)
        check = DataValidation(type="list", formula1='"' + ",".join(RESULTS) + '"', allow_blank=True)
        check.error, check.prompt = "적합, 부적합, 해당없음 중에서 선택합니다.", "적합·부적합·해당없음"
        ws.add_data_validation(check)
        check.add(f"D{TABLE_ROW + 1}:D{last}")
        # 근거가 빈 항목이 있을 때만 안내 (다 붙어 있으면 필요 없는 말이라 뺌)
        if any(not item.get("근거") for item in rows):
            note = ws.cell(row=last + 2, column=1, value="※ 근거가 '앱 목록에 없음'인 항목도 관련 법령이 없다는 뜻은 아닙니다. 국가법령정보센터에서 확인하십시오.")
            note.font = Font(name=FONT, size=9, color="595959")
    # 인쇄: A4 세로, 가로 한 장에 맞춤, 표 머리글 매 쪽 반복
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = f"{TABLE_ROW}:{TABLE_ROW}"
    ws.freeze_panes = ws.cell(row=TABLE_ROW + 1, column=1)


def add_to_report(wb, checklist: list[dict] | None, site: dict | None, today: date, before: str = "위험성평가표") -> None:
    """보고서 파일에 '점검 체크리스트' 시트를 넣는다 (위험성평가표 앞). 체크리스트가 없으면 넣지 않는다."""
    if not checklist:
        return
    index = wb.sheetnames.index(before) if before in wb.sheetnames else len(wb.sheetnames)
    ws = wb.create_sheet(SHEET_NAME, index)
    write_checklist(ws, checklist, site, today, blank=False)


def build_checklist_file(checklist: list[dict], site: dict | None, today: date | None = None, blank: bool = True) -> bytes:
    """3·4단계에서 내려받는 점검표 엑셀 파일"""
    wb = Workbook()
    ws = wb.active
    ws.title = SHEET_NAME
    write_checklist(ws, checklist, site, today, blank)
    out = BytesIO()
    wb.save(out)
    return out.getvalue()
