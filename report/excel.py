"""5단계 위험성평가 결과를 엑셀 보고서로 만든다. (② AI·배포, 이슈 #17)

틀: report/양식/보고서양식_v3.xlsx
    = ① PM의 보고서 양식 예시 v3 (docs/01_기획및회의/기획/2026-11-19_보고서양식_예시_v3.xlsx)를 그대로 복사한 것.
    ① PM의 수식·목록·색깔·메모를 그대로 쓰고, 예시 내용만 지운 뒤 우리 결과를 채운다.

채우는 시트: 기본정보, 근로자 청취(1단계 청취 칸, #53), 위험성평가표, 감소대책 실행계획, 판정기준
그대로 두는 시트: 면담 기록지, 참여 명단 (빈 인쇄용, 앱에서 이름·서명을 받지 않음)

위험성·허용 여부·수정 여부·조치 기한은 엑셀 수식이 계산한다 (엑셀에서 목록을 바꾸면 바로 바뀌게).
"""

import re
import zipfile
from copy import copy
from datetime import date
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
from openpyxl.drawing.xdr import XDRPositiveSize2D
from openpyxl.utils import get_column_letter
from openpyxl.utils.units import pixels_to_EMU
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from ai import interview as IV
from ai import tasks as TK
from ai import judgment as J
from ai.common import PROJECT_ROOT
from report import checklist_sheet as CS

TEMPLATE_PATH = PROJECT_ROOT / "report" / "양식" / "보고서양식_v3.xlsx"
EXTRA_ROWS = 0  # 손으로 더 적는 빈 줄 (12/4: 보고서에 빈 줄이 남아 보기 안 좋아서 0으로. 엑셀에서 줄을 더하면 됨)
MAX_ROWS = 50   # 양식의 목록·수식 범위(60행) 안에 들어가게
HAND = PatternFill("solid", fgColor="FFF2CC")  # 노란색 = 출력 후 직접 기재

# ---------------- 보고서 문구 (12/4: 보고서답게, 내부 이슈 번호·'우리' 같은 말 빼기) ----------------
# 양식 파일(① PM 예시 복사본)은 그대로 두고, 만들 때 이 문구로 바꾼다.
LEGEND = {
    "AI가 채움 (사용자가 고칠 수 있음)": "앱 자동 입력 (수정 가능)",
    "프로그램이 자동 계산": "자동 계산",
    "출력 후 손으로 적음": "출력 후 직접 기재",
}
WORDING = {
    "기본정보": {
        "A2": "본 보고서는 AHCHA!(AI 사업장 위험성평가 도우미)로 작성한 초안이며, 최종 판단은 사업주와 안전 전문가가 확인하여 확정합니다.\n"
              "근거: 산업안전보건법 제36조, 같은 법 시행규칙 제37조~제37조의4, 「사업장 위험성평가에 관한 지침」(고용노동부고시 제2026-73호)",
        "A17": "※ 위험성평가표에서 AI 판정을 수정한 내용은 위 서명으로 함께 확인합니다 (항목별 서명 생략).",
    },
    "위험성평가표": {
        "A2": "안전조치 상태와 피해 정도를 목록에서 선택하면 위험성과 허용 여부가 자동으로 계산됩니다. "
              "AI 원안과 다르면 '수정 여부'에 표시되며, 기본정보 시트의 확인 서명으로 함께 확인합니다.",
        "I4": "피해 정도",
    },
    "판정기준": {
        "A1": "위험성 판단 기준 (평가 전 확정)",
        "A2": "「사업장 위험성평가에 관한 지침」 제11조에 따라 평가 전에 정한 기준으로 위험성을 판단합니다. "
              "판단 방법: 위험성 수준 3단계 판단법(지침 제9조제3호). 기준표: 고용노동부 「새로운 위험성평가 안내서」(2023) 157~158쪽을 바탕으로 사업장이 정함",
        "A4": "안전조치 상태 / 피해 정도",  # 12/6: 역슬래시는 한글 글꼴에서 ₩로 보임
        "B12": "휴업이 필요 없는 가벼운 부상이거나, 필요한 안전조치가 잘 되어 있음 (사망·장애 위험 포함)",
        "A15": "※ 사망·중상 위험이지만 점검 결과·사진·설명으로 안전조치를 확인할 수 없는 경우 '상'으로 판정하고 "
               "'확인 필요'로 표시하여 현장 확인을 거칩니다.",
    },
}


def _apply_wording(wb) -> None:
    for name, cells in WORDING.items():
        for ref, text in cells.items():
            wb[name][ref] = text
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value in LEGEND:
                    cell.value = LEGEND[cell.value]


def _text_units(text: str) -> float:
    """글자 폭 (엑셀 열 너비 단위). 한글·한자는 숫자 두 개쯤 넓다."""
    return sum(1.8 if ord(ch) > 0x2E80 else 1.0 for ch in text)


def fit_rows(ws, rows, min_height: float = 0, line: float = 14.0) -> None:
    """긴 글이 칸에 다 보이도록 줄바꿈을 켜고 줄 높이를 늘린다 (엑셀은 파일을 열 때 높이를 스스로 맞추지 않음)."""
    for r in rows:
        lines_needed = 1
        for cell in ws[r]:
            if not isinstance(cell.value, str) or cell.value.startswith("="):
                continue
            width = (ws.column_dimensions[cell.column_letter].width or 8.43) - 1
            count = sum(max(1, -(-_text_units(part) // max(width, 1))) for part in cell.value.split("\n"))
            lines_needed = max(lines_needed, int(count))
            if count > 1 and not cell.alignment.wrap_text:
                a = copy(cell.alignment)
                a.wrap_text = True
                cell.alignment = a
        current = ws.row_dimensions[r].height or 15
        ws.row_dimensions[r].height = max(current, min_height, lines_needed * line + 6)


HEADER_ROWS = {  # 시트별 표 머리글 줄 (12/4: 머리글은 한 줄로, 칸 너비를 글자에 맞춤)
    "근로자 청취": [4], "점검 체크리스트": [6], "위험성평가표": [4], "감소대책 실행계획": [4], "판정기준": [4, 9], "참여 명단": [4],
}


def _tidy(ws) -> None:
    """표를 깔끔하게: 머리글은 한 줄(줄바꿈 없이, 칸을 넓힘), 모든 칸 글은 위아래 가운데 (12/4)."""
    for r in HEADER_ROWS.get(ws.title, []):
        for cell in ws[r]:
            if not isinstance(cell.value, str):
                continue
            cell.value = cell.value.replace("\n", " ")
            need = _text_units(cell.value) + 3
            letter = cell.column_letter
            if (ws.column_dimensions[letter].width or 8.43) < need:
                ws.column_dimensions[letter].width = need
            a = copy(cell.alignment)
            a.wrap_text, a.vertical = False, "center"
            cell.alignment = a
        ws.row_dimensions[r].height = 24
    a2 = ws["A2"]
    if isinstance(a2.value, str):  # 제목 아래 설명 줄도 위아래 가운데, 줄 수에 맞는 높이 (12/4)
        al = copy(a2.alignment)
        al.vertical = "center"
        a2.alignment = al
        ws.row_dimensions[2].height = max(ws.row_dimensions[2].height or 0, (a2.value.count("\n") + 1) * 14 + 8)
    for row in ws.iter_rows(min_row=3):
        for cell in row:
            if cell.value is None and not cell.border.left.style:
                continue
            if cell.row in HEADER_ROWS.get(ws.title, []):
                continue
            a = copy(cell.alignment)
            a.vertical = "center"
            if isinstance(cell.value, str) and cell.value.startswith("※"):
                a.wrap_text = False  # 표 아래 안내 문장은 한 줄로 길게 (좁은 A칸에서 세로로 늘어지지 않게)
            cell.alignment = a


LEGEND_STYLE = [  # (글, 칸 색) 범례: 칸 색 상자 안에 설명을 넣고 사이를 띄우지 않는다 (12/4)
    ("앱 자동 입력 (수정 가능)", "FFFFFF"), ("자동 계산", "EDEDED"), ("출력 후 직접 기재", "FFF2CC"),
]
LEGEND_WIDTH = 22  # 범례 상자 하나의 너비 (모두 같게)


def _legend(ws) -> None:
    """양식의 '색 상자 + 옆에 설명' 범례(사이 빈칸 있음)를 같은 너비 상자 세 개로 바꾼다."""
    first = LEGEND_STYLE[0][0]
    row = next((c.row for r in ws.iter_rows() for c in r if c.value == first), None)
    if row is None:
        return
    for m in list(ws.merged_cells.ranges):
        if m.min_row <= row <= m.max_row:
            ws.unmerge_cells(str(m))
    for cell in ws[row]:
        cell.value = None
        cell.fill, cell.border = PatternFill(), Border()
    side = Side(style="thin", color="808080")
    col = 1
    for text, color in LEGEND_STYLE:
        start, width = col, 0.0
        while width < LEGEND_WIDTH:
            width += ws.column_dimensions[get_column_letter(col)].width or 8.43
            col += 1
        end = col - 1
        for c in range(start, end + 1):
            cell = ws.cell(row, c)
            cell.fill = PatternFill("solid", fgColor=color)
            cell.border = Border(top=side, bottom=side, left=side if c == start else None, right=side if c == end else None)
        if end > start:
            ws.merge_cells(start_row=row, start_column=start, end_row=row, end_column=end)
        head = ws.cell(row, start, text)
        head.font = Font(name="맑은 고딕", size=9)
        head.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[row].height = 20


def _in_header(ws, cell) -> bool:
    """틀 고정으로 늘 보이는 머리글 줄인지"""
    frozen = ws.freeze_panes
    return bool(frozen) and cell.row < ws[frozen].row


def _note_width(ws, cell) -> int:
    """고정된 줄(머리글)의 메모는 한 줄로 넓게: 여러 줄이면 고정선 아래가 잘린다 (12/5)"""
    if _in_header(ws, cell) and cell.comment:
        return min(len(cell.comment.text) * 12 + 24, 520)
    return 260


def _note_anchor(ws, cell, width_px: int = 260, header: bool = False) -> str:
    """메모 상자 위치·크기 (VML Anchor). 칸 오른쪽, 같은 줄 위쪽부터 글 길이만큼만 (12/4: 너무 크고 틀 고정에 잘림).
    header: 고정된 머리글 메모는 한 칸 더 오른쪽·한 줄 위에 둔다 (12/6: 옆 머리글 '수정 여부'를 가림)"""
    text = cell.comment.text if cell.comment else ""
    per_line = max(int(width_px / 12), 1)  # 9pt 한글 한 글자 약 12px
    height_px = (-(-len(text) // per_line)) * 16 + 12
    col_px = lambda c: int((ws.column_dimensions[get_column_letter(c + 1)].width or 8.43) * 7 + 5)
    row_px = lambda r: int((ws.row_dimensions[r + 1].height or 15) * 96 / 72)
    left_col, left_off = cell.column + (1 if header else 0), 8  # 0부터 센 번호로 칸 바로 오른쪽
    c, remain = left_col, width_px + left_off
    while remain > col_px(c):
        remain -= col_px(c)
        c += 1
    top_row = cell.row - (2 if header and cell.row > 1 else 1)
    r, rest = top_row, height_px + 2
    while rest > row_px(r):
        rest -= row_px(r)
        r += 1
    return f"{left_col}, {left_off}, {top_row}, 2, {c}, {remain}, {r}, {rest}"


def _task_name(task: str) -> str:
    """'[A구역 생산라인] 지게차 운반' → '지게차 운반' (기본정보 평가 대상 작업에 구역 이름이 반복되지 않게)"""
    return re.sub(r"^\[[^\]]*\]\s*", "", task or "").strip()


# ---------------- 표 줄 늘리기·줄이기 ----------------

def _capture_rows(ws, start: int, end: int) -> dict:
    """start~end 줄의 글자·모양·높이·병합·메모를 기억한다."""
    cells = {}
    for r in range(start, end + 1):
        for c in range(1, ws.max_column + 1):
            cell = ws.cell(r, c)
            cells[(r - start, c)] = (cell.value, copy(cell._style), cell.comment)
    heights = {r - start: ws.row_dimensions[r].height for r in range(start, end + 1)}
    merges = [
        (m.min_row - start, m.min_col, m.max_row - start, m.max_col)
        for m in ws.merged_cells.ranges
        if m.min_row >= start and m.max_row <= end
    ]
    return {"cells": cells, "heights": heights, "merges": merges, "size": end - start + 1}


def _clear_from(ws, start: int) -> None:
    """start 줄부터 끝까지 지운다 (병합도 푼다)."""
    for m in list(ws.merged_cells.ranges):
        if m.max_row >= start:
            ws.unmerge_cells(str(m))
    if ws.max_row >= start:
        ws.delete_rows(start, ws.max_row - start + 1)


def _paste_rows(ws, block: dict, at: int) -> None:
    """기억해 둔 줄들을 at 줄부터 다시 붙인다."""
    for (dr, c), (value, style, comment) in block["cells"].items():
        cell = ws.cell(at + dr, c)
        cell.value = value
        cell._style = copy(style)
        if comment:
            cell.comment = Comment(comment.text, comment.author)
    for dr, h in block["heights"].items():
        ws.row_dimensions[at + dr].height = h
    for r1, c1, r2, c2 in block["merges"]:
        ws.merge_cells(start_row=at + r1, start_column=c1, end_row=at + r2, end_column=c2)


def _fill_table(ws, first_row: int, last_example_row: int, rows: list[list]) -> int:
    """예시 줄(first_row~last_example_row)을 우리 줄로 바꾸고, 아래 안내 부분을 그만큼 옮긴다.
    rows: 줄마다 칸 값 목록 (A칸부터). 값이 callable이면 줄 번호를 받아 수식을 만든다.
    돌려주는 값: 마지막 데이터 줄 번호"""
    row_style = _capture_rows(ws, first_row, first_row)  # 첫 예시 줄 모양을 모든 줄에 쓴다
    footer = _capture_rows(ws, last_example_row + 1, ws.max_row)
    _clear_from(ws, first_row)

    for i, values in enumerate(rows):
        r = first_row + i
        _paste_rows(ws, {**row_style, "cells": {k: (None, s, None) for k, (v, s, cm) in row_style["cells"].items()}, "merges": []}, r)
        for c, value in enumerate(values, start=1):
            ws.cell(r, c).value = value(r) if callable(value) else value
    last = first_row + len(rows) - 1
    _paste_rows(ws, footer, last + 1)
    return last


# ---------------- 시트별 채우기 ----------------

def _basic_info(ws, site: dict | None, rows: list[dict], today: date, interviews: list | None = None,
                kind: str = "") -> None:
    site = site or {}
    tasks = [_task_name(r["작업"]) for r in rows if r.get("작업")]
    ws["B4"] = ""  # 사업장명: 앱이 받지 않음 (출력 후 직접 기재)
    ws["D4"] = TK.industry_label(site)  # 12/10: '제조업 (식품 제조)', 세부 업종이 없으면 업종만
    ws["B5"] = site.get("근로자수", "")
    ws["D5"] = kind or ""  # 평가 구분: 앱에서 고른 최초·수시·정기 (12/4)
    ws["B6"] = today
    # 평가 대상 작업 = 1단계 주요 작업 + 5단계 작업 이름 (구역 이름은 빼고, 같은 이름은 한 번, #59)
    all_tasks = list(dict.fromkeys([t for t in [*site.get("주요작업", []), *tasks] if t]))
    ws["B7"] = ", ".join(all_tasks)
    # 그 밖의 참여 방법: 1단계 근로자 청취가 있으면 건수 (#53)
    ws["B9"] = f"면담 {len(interviews)}건 ('근로자 청취' 시트)" if interviews else ""
    ws["B10"] = ""
    ws["B11"] = ""  # 결과 공유 방법은 사용자가 고름
    # 앱에서 받지 않는 칸은 노란색(출력 후 직접 기재)으로 (12/4)
    for ref in ("B4", "D5", "B8", "B9", "B10", "B11", "D11", "B12"):
        if ws[ref].value in (None, ""):
            ws[ref].fill = HAND
    fit_rows(ws, range(4, 13))


FOUND_PHOTO_MAX_H = 110  # 위험성평가표 '찾은 경로' 칸 사진 최대 높이 (픽셀). 너비는 칸에 꽉 차게 (12/4)


def _found_photos(ws, rows: list[dict], photos: list | None) -> None:
    """사진에서 찾은 위험은 '찾은 경로' 칸에 그 사진을 작게 넣고 아래에 '사진 n'을 적는다 (12/4)."""
    if not photos:
        return
    ws.column_dimensions["C"].width = max(ws.column_dimensions["C"].width or 0, 20)
    for i, r in enumerate(rows):
        n, number = 5 + i, int(r.get("사진번호") or 0)
        if not 1 <= number <= len(photos):
            continue
        col_px = ws.column_dimensions["C"].width * 7 + 5
        try:
            picture = _small_photo(photos[number - 1], (int(col_px) - 10, FOUND_PHOTO_MAX_H))
        except Exception:
            continue
        cell = ws[f"C{n}"]
        cell.value = f"사진 {number}"
        cell.alignment = Alignment(horizontal="center", vertical="bottom", wrap_text=True)
        ws.row_dimensions[n].height = max(ws.row_dimensions[n].height or 0, (picture.height + 26) * 72 / 96)
        picture.anchor = OneCellAnchor(
            _from=AnchorMarker(col=2, colOff=pixels_to_EMU(int(max((col_px - picture.width) / 2, 0))),
                               row=n - 1, rowOff=pixels_to_EMU(5)),
            ext=XDRPositiveSize2D(pixels_to_EMU(picture.width), pixels_to_EMU(picture.height)),
        )
        ws.add_image(picture)


def _risk_table(ws, rows: list[dict], cached: dict) -> None:
    # 양식 설명에서 "예시" 문장만 뺀다 (실제 결과이므로)
    if isinstance(ws["A2"].value, str):
        ws["A2"] = ws["A2"].value.replace(" 아래는 이해를 돕기 위한 예시입니다.", "")
    lines = []
    for r in rows:
        lines.append([
            r["번호"], r["작업"], r["찾은 경로"], r["재해유형"], r["내용"], r["근거"], r["현재 안전조치"],
            r["안전조치 상태"], r["다치면"],
            lambda n: f'=IFERROR(INDEX(판정기준!$B$5:$D$7,MATCH(H{n},판정기준!$A$5:$A$7,0),MATCH(I{n},판정기준!$B$4:$D$4,0)),"")',
            r["판단 이유"],
            lambda n: f'=IF(J{n}="","",IF(J{n}="하","허용 가능","허용 불가"))',
            r["AI 원안 위험성"],
            lambda n: f'=IF(OR(J{n}="",M{n}=""),"",IF(J{n}=M{n},"","수정함"))',
        ])
    for _ in range(EXTRA_ROWS):  # 손으로 더 적는 줄: 목록에서 고르면 계산되게 수식만
        lines.append([None] * 9 + [lines[0][9] if lines else None, None, lines[0][11] if lines else None, None,
                                   lines[0][13] if lines else None])
    comment = ws["M5"].comment
    last = _fill_table(ws, 5, 7, lines)
    fit_rows(ws, range(5, last + 1), min_height=30)
    # 엑셀 "제한된 보기"에서도 보이게, 수식 결과를 미리 계산해 둔다 (편집 사용을 누르면 엑셀이 다시 계산)
    for i, r in enumerate(rows):
        n = 5 + i
        cached[f"J{n}"] = r["판정"]
        cached[f"L{n}"] = J.allowance_for(r["판정"])
        cached[f"N{n}"] = "" if r["판정"] == r["AI 원안 위험성"] else "수정함"
    for k in range(EXTRA_ROWS):
        n = 5 + len(rows) + k
        cached.update({f"J{n}": "", f"L{n}": "", f"N{n}": ""})
    if comment:  # 머리글(고정된 줄)에 달아야 아래로 내려도 메모가 보인다 (12/5)
        ws["M5"].comment = None
        ws["M4"].comment = Comment(comment.text, comment.author)


PHOTO_COLS = ("O", "P")  # 개선 전 사진, 개선 후 사진 (12/1, 양식 파일은 그대로 두고 코드가 칸을 더함)
PHOTO_BOX = (150, 105)   # 칸 안에 넣는 사진 최대 크기 (픽셀)
AFTER_PHOTO_HINT = "개선 후 사진 첨부\n(삽입 → 그림 → 셀에 배치)"
PHOTO_ROW_HEIGHT = 84  # 사진이 들어가는 줄 높이 (포인트)


def _small_photo(data: bytes, box: tuple = PHOTO_BOX):
    """보고서에 넣을 작은 사진 (파일이 너무 커지지 않게 줄인다). 칸 가운데 놓는 건 _center_in_cell"""
    from openpyxl.drawing.image import Image as XLImage
    from PIL import Image

    img = Image.open(BytesIO(data)).convert("RGB")
    img.thumbnail((box[0] * 2, box[1] * 2))
    buf = BytesIO()
    img.save(buf, "JPEG", quality=80)
    picture = XLImage(BytesIO(buf.getvalue()))
    ratio = min(box[0] / img.width, box[1] / img.height)
    picture.width, picture.height = int(img.width * ratio), int(img.height * ratio)
    return picture


def _center_in_cell(ws, picture, col: str, row: int) -> None:
    """사진을 칸 가운데에 놓는다 (12/4: 왼쪽 위에 붙어 있던 것)."""
    col_px = (ws.column_dimensions[col].width or 8.43) * 7 + 5
    row_px = (ws.row_dimensions[row].height or 15) * 96 / 72
    dx, dy = max((col_px - picture.width) / 2, 0), max((row_px - picture.height) / 2, 0)
    col_idx = ws[f"{col}{row}"].column - 1
    picture.anchor = OneCellAnchor(
        _from=AnchorMarker(col=col_idx, colOff=pixels_to_EMU(int(dx)), row=row - 1, rowOff=pixels_to_EMU(int(dy))),
        ext=XDRPositiveSize2D(pixels_to_EMU(picture.width), pixels_to_EMU(picture.height)),
    )
    ws.add_image(picture)


def _photo_columns(ws, targets: list[dict], photos: list | None, extra: int = 0) -> None:
    """감소대책 실행계획 오른쪽에 개선 전 사진(5단계 사진 자동)·개선 후 사진(빈칸 + 붙이는 방법) 칸을 더한다.
    extra: 손으로 더 적는 빈 줄 수. 그 줄에도 같은 모양을 넣어 표가 들쭉날쭉하지 않게 한다 (12/4)."""
    head, body = ws["N4"], ws["N5"]
    for col, title in zip(PHOTO_COLS, ("개선 전 사진", "개선 후 사진")):
        cell = ws[f"{col}4"]
        cell.value = title
        cell._style = copy(head._style)
        ws.column_dimensions[col].width = 24
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for i in range(len(targets) + extra):
        n = 5 + i
        before, after = ws[f"{PHOTO_COLS[0]}{n}"], ws[f"{PHOTO_COLS[1]}{n}"]
        before._style, after._style = copy(body._style), copy(body._style)
        before.alignment, after.alignment = center, center
        after.fill = HAND
        if i >= len(targets):  # 빈 줄: 직접 기재
            before.fill = HAND
            continue
        r = targets[i]
        after.value = AFTER_PHOTO_HINT
        after.font = Font(name=body.font.name, size=8, color="7F7F7F")
        number = int(r.get("사진번호") or 0)
        if photos and 1 <= number <= len(photos):
            try:
                ws.row_dimensions[n].height = max(ws.row_dimensions[n].height or 0, PHOTO_ROW_HEIGHT)
                col_px = ws.column_dimensions[PHOTO_COLS[0]].width * 7 + 5
                row_px = ws.row_dimensions[n].height * 96 / 72
                picture = _small_photo(photos[number - 1], (int(col_px) - 8, int(row_px) - 8))  # 칸에 맞게 (12/4)
                _center_in_cell(ws, picture, PHOTO_COLS[0], n)
            except Exception:  # 사진을 못 읽으면 글로만 안내
                before.value = f"5단계 사진 {number}"
        else:
            before.value = "사진 없음"
            before.font = Font(name=body.font.name, size=9, color="7F7F7F")


def _action_plan(ws, rows: list[dict], today: date, cached: dict, photos: list | None = None,
                 strict: bool = False) -> None:
    targets = [r for r in rows if r["판정"] in ("상", "중")]  # 허용 불가만
    b = lambda n: f'=IFERROR(INDEX(위험성평가표!$E$5:$E$60,MATCH(A{n},위험성평가표!$A$5:$A$60,0)),"")'
    c = lambda n: f'=IFERROR(INDEX(위험성평가표!$J$5:$J$60,MATCH(A{n},위험성평가표!$A$5:$A$60,0)),"")'
    h = lambda n: (f'=IFERROR(INDEX(판정기준!$B$5:$D$7,MATCH(G{n},판정기준!$A$5:$A$7,0),'
                   f'MATCH(INDEX(위험성평가표!$I$5:$I$60,MATCH(A{n},위험성평가표!$A$5:$A$60,0)),판정기준!$B$4:$D$4,0)),"")')
    i = lambda n: f'=IF(C{n}="상",기본정보!$B$6,IF(C{n}="중",기본정보!$B$6+7,""))'
    lines = [[r["번호"], b, c, r["개선가이드"], r["대책 유형"], r["잠정 조치"], r["개선 후 안전조치 상태"], h, i]
             for r in targets]
    for _ in range(EXTRA_ROWS):
        lines.append([None, b, c, None, None, None, None, h, i])
    last = _fill_table(ws, 5, 6, lines)
    for i, r in enumerate(targets):  # 높이 계산용 (수식 칸 B의 글은 엑셀이 채우므로 미리 넣어 재기)
        ws[f"B{5 + i}"].value, formula = r["내용"], ws[f"B{5 + i}"].value
        fit_rows(ws, [5 + i], min_height=30)
        ws[f"B{5 + i}"].value = formula
    _photo_columns(ws, targets, photos, extra=EXTRA_ROWS)
    for i, r in enumerate(targets):  # 미리 계산한 값 (제한된 보기용)
        n = 5 + i
        cached[f"B{n}"] = r["내용"]
        cached[f"C{n}"] = r["판정"]
        cached[f"H{n}"] = J.judge(r["개선 후 안전조치 상태"], r["다치면"], strict)
        due = today if r["판정"] == "상" else date.fromordinal(today.toordinal() + 7)
        cached[f"I{n}"] = (due - date(1899, 12, 30)).days  # 엑셀 날짜 숫자
    for k in range(EXTRA_ROWS):
        n = 5 + len(targets) + k
        cached.update({f"B{n}": "", f"C{n}": "", f"H{n}": "", f"I{n}": ""})


def _interview(ws, interviews: list | None, rows: list[dict]) -> None:
    """근로자 청취: 1단계 청취 칸 내용 (#53). 없으면 예시 줄만 비운 빈 표 3줄.
    '평가표 반영 번호'는 5단계에서 이 기록과 연결된 위험요인 번호 (없으면 빈칸 → 손으로)."""
    if not interviews:
        last = _fill_table(ws, 5, 5, [[None] * 8 for _ in range(3)])
        for r in range(5, last + 1):  # 앱에 면담 기록이 없으면 출력 후 직접 기재하는 빈 표
            for c in range(1, 9):
                ws.cell(r, c).fill = HAND
        return
    lines = []
    for r in interviews:
        try:
            day = date.fromisoformat(r.get("면담일") or "")
        except ValueError:
            day = None
        lines.append([
            r.get("기록번호", ""), r.get("직군", ""), day, r.get("경험담", ""),
            r.get("근로자 의견", ""), r.get("평가자 의견", ""), r.get("아차사고", ""),
            IV.linked_numbers(rows, r.get("기록번호", "")) or None,
        ])
    last = _fill_table(ws, 5, 5, lines)
    fit_rows(ws, range(5, last + 1), min_height=30)


def _criteria(ws, strict: bool = False) -> None:
    """판정기준 3×3 표를 앱의 표(ai/judgment.py)와 똑같이 쓴다 (#51로 한 칸이 바뀌어도 맞게).
    엄격 기준이면 엄격 표를 쓰고, 표 위(A3)에 엄격 기준을 썼다고 적는다 (12/4)."""
    matrix = J.table(strict)
    for i, state in enumerate(J.SAFETY_STATES):
        ws.cell(5 + i, 1).value = state
        for k, sev in enumerate(J.SEVERITIES):
            ws.cell(4, 2 + k).value = sev
            ws.cell(5 + i, 2 + k).value = matrix[state][sev]
    if strict:
        ws["A3"] = ("※ 이 평가는 '엄격 판정' 기준을 적용했습니다. 독성·화학물질, 고압가스, 위험 기계 등 중대재해 가능성이 높은 "
                    "사업장을 위해 고용노동부 3단계 판단법 기본표보다 네 칸을 한 단계 높게 판단합니다 (고용노동부 기본 기준과 다름).")
        ws["B12"] = "필요한 안전조치가 잘 되어 있고 사망·장애 위험이 아님 (엄격 판정)"


def _color_levels(ws, ranges: list[str]) -> None:
    """위험성 칸에 색: 상 빨강, 중 주황, 하 초록 (화면과 같은 색, #22).
    엑셀 '조건부 서식'이라 엑셀에서 값을 바꿔도 색이 따라 바뀐다."""
    for level in J.LEVELS:
        color = J.COLORS[level].lstrip("#").upper()
        rule = CellIsRule(
            operator="equal",
            formula=[f'"{level}"'],
            fill=PatternFill(start_color=color, end_color=color, fill_type="solid"),
            font=Font(color="FFFFFF", bold=True),
        )
        for cell_range in ranges:
            ws.conditional_formatting.add(cell_range, rule)


_FORMULA_CELL = re.compile(r'<c r="([A-Z]+[0-9]+)"([^>]*)><f>(.*?)</f>(?:<v>.*?</v>|<v\s*/>)?</c>', re.S)


def _add_cached_values(sheet_xml: str, values: dict) -> str:
    """수식 칸에 계산된 값을 같이 적는다. 엑셀 '제한된 보기'·휴대폰 미리보기에서도 결과가 보이게."""
    def put(m):
        ref, attrs, formula = m.group(1), m.group(2), m.group(3)
        if ref not in values:
            return m.group(0)
        value = values[ref]
        attrs = re.sub(r'\s+t="[^"]*"', "", attrs)
        if isinstance(value, (int, float)):
            return f'<c r="{ref}"{attrs}><f>{formula}</f><v>{value}</v></c>'
        return f'<c r="{ref}"{attrs} t="str"><f>{formula}</f><v>{escape(str(value))}</v></c>'
    return _FORMULA_CELL.sub(put, sheet_xml)


def _place_note(vml: str, anchors: dict) -> str:
    """메모 상자를 칸 오른쪽에 글 길이에 맞는 크기로 뜨게 한다 (원래는 시트 맨 왼쪽에 떠서 긴 선이 생겼음).
    anchors: {(줄, 칸) 0부터: "Anchor 값"} — build_report가 칸 너비·줄 높이로 계산해 둔다."""
    # 엑셀은 Anchor(상자 위치)를 정해진 순서(SizeWithCells 바로 뒤)에 있을 때만 읽는다
    def anchor(m):
        block = re.sub(r"<ns2:Anchor>.*?</ns2:Anchor>", "", m.group(0))
        pos = re.search(r"<ns2:Row>(\d+)</ns2:Row><ns2:Column>(\d+)</ns2:Column>", block)
        if not pos:
            return m.group(0)
        row, col = int(pos.group(1)), int(pos.group(2))
        a = anchors.get((row, col)) or f"{col + 1}, 15, {row}, 2, {col + 4}, 15, {row + 3}, 4"
        return re.sub(r"(<ns2:SizeWithCells\s*/>)", r"\1" + f"<ns2:Anchor>{a}</ns2:Anchor>", block, count=1)
    return re.sub(r"<ns2:ClientData[^>]*>.*?</ns2:ClientData>", anchor, vml, flags=re.S)


def _finish_file(data: bytes, sheet_names: list[str], cached: dict, anchors: dict | None = None) -> bytes:
    """저장한 엑셀 파일 안을 조금 손본다: 수식 결과 미리 넣기, 메모 위치."""
    src = zipfile.ZipFile(BytesIO(data))
    out = BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            content = src.read(item.filename)
            m = re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", item.filename)
            if m:
                name = sheet_names[int(m.group(1)) - 1]
                if cached.get(name):
                    content = _add_cached_values(content.decode("utf-8"), cached[name]).encode("utf-8")
            elif item.filename.startswith("xl/drawings/") and item.filename.endswith(".vml"):
                content = _place_note(content.decode("utf-8"), anchors or {}).encode("utf-8")
            dst.writestr(item, content)
    return out.getvalue()


def build_report(result: dict, site: dict | None = None, today: date | None = None,
                 template: Path = TEMPLATE_PATH, interviews: list | None = None,
                 checklist: list | None = None, photos: list | None = None, strict: bool | None = None,
                 kind: str = "") -> bytes:
    """5단계 결과(st.session_state["위험평가"])로 엑셀 보고서 파일 내용(bytes)을 만든다.
    checklist가 있으면 '점검 체크리스트' 시트(4단계 결과 포함)를 위험성평가표 앞에 넣는다 (12/1).
    photos(5단계에 올린 사진들)가 있으면 감소대책 실행계획의 '개선 전 사진' 칸에 위험요인별 사진을 넣는다 (12/1)."""
    rows = list(result.get("위험요인", []))[:MAX_ROWS]
    if not rows:
        raise ValueError("위험요인이 없어서 보고서를 만들 수 없어요.")
    today = today or date.today()
    wb = load_workbook(template)
    _apply_wording(wb)
    cached = {"위험성평가표": {}, "감소대책 실행계획": {}, "기본정보": {"D12": ""}}
    _basic_info(wb["기본정보"], site, rows, today, interviews, kind)
    _interview(wb["근로자 청취"], interviews, rows)
    _risk_table(wb["위험성평가표"], rows, cached["위험성평가표"])
    for ws in wb.worksheets:
        _tidy(ws)  # 머리글 한 줄·칸 너비를 먼저 정해야 사진을 가운데 놓을 수 있다
    fit_rows(wb["기본정보"], range(4, 13))  # 표 안 줄만 (아래 안내 문장은 한 줄로 길게 두기)
    fit_rows(wb["위험성평가표"], range(5, 5 + len(rows)))
    fit_rows(wb["근로자 청취"], range(5, 5 + (len(interviews) if interviews else 3)))
    for r in range(5, 8):  # 판정기준 3×3 표 줄 높이
        wb["판정기준"].row_dimensions[r].height = 22
    _found_photos(wb["위험성평가표"], rows, photos)
    strict = J.is_strict(site) if strict is None else strict  # 설정 · 백업의 엄격 기준 (12/4)
    _action_plan(wb["감소대책 실행계획"], rows, today, cached["감소대책 실행계획"], photos, strict)
    _criteria(wb["판정기준"], strict)
    _color_levels(wb["위험성평가표"], ["J5:J60", "M5:M60"])
    _color_levels(wb["감소대책 실행계획"], ["C5:C60", "H5:H60"])
    _color_levels(wb["판정기준"], ["B5:D7"])
    CS.add_to_report(wb, checklist, site, today)
    anchors = {}
    for ws in wb.worksheets:
        _tidy(ws)  # 마지막에 한 번 더: 나중에 채운 칸도 위아래 가운데
        _legend(ws)
        for row in ws.iter_rows():
            for cell in row:
                if cell.comment:
                    anchors[(cell.row - 1, cell.column - 1)] = _note_anchor(ws, cell, _note_width(ws, cell), header=_in_header(ws, cell))
    wb.calculation.fullCalcOnLoad = True  # 엑셀이 열 때 수식을 다시 계산
    out = BytesIO()
    wb.save(out)
    return _finish_file(out.getvalue(), wb.sheetnames, cached, anchors)
