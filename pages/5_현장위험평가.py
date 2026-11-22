import copy
import html
import io
import json
from pathlib import Path

import pandas as pd
import streamlit as st
from google.genai import types
from PIL import Image, ImageOps

# 모델·키·오류 안내·기록은 위험 평가와 체크리스트가 함께 쓰는 ai/common.py에 있다
from ai.common import (
    PROJECT_ROOT,
    MODEL_NAME,
    FriendlyError,
    call_ai_json,
    handle_ai_error,
    has_api_key,
    logger,
)
# 판정 기준(3단계 판단법)과 근거 후보(설정/법령.json)
from ai import judgment as J
from ai.laws import basis_candidates, candidates_text, pick_basis
from ai.examples import load_example
from ai.limits import remaining_for_me

# 결과 약속: 위험요인 하나마다 이 순서로 칸을 둔다 (11/18 결정 메모 4절, 11/20 보고서 양식 v3)
# 판정·AI 원안 위험성·개선 후 위험성은 상/중/하 중 하나
RESULT_FIELDS = [
    "번호", "작업", "찾은 경로", "재해유형", "내용", "근거",
    "현재 안전조치", "안전조치 상태", "다치면", "판정", "판단 이유", "허용 여부", "AI 원안 위험성",
    "관련체크리스트", "개선가이드", "대책 유형", "잠정 조치", "개선 후 안전조치 상태", "개선 후 위험성",
]
# 화면 표에 보여줄 칸과 화면 이름
DISPLAY_FIELDS = [("번호", "번호"), ("재해유형", "재해유형"), ("내용", "유해·위험요인"),
                  ("판정", "위험성"), ("판단 이유", "판단 이유"), ("개선가이드", "감소대책")]

# ---------------- 재해유형 (PM 설정 파일에서 읽기만 한다) ----------------

ACCIDENT_TYPES_PATH = PROJECT_ROOT / "설정" / "재해유형.json"
OTHER_TYPE = "기타"  # 목록에 맞는 것이 없을 때 쓰는 이름


def load_accident_types(path: Path = ACCIDENT_TYPES_PATH) -> dict:
    """설정/재해유형.json에서 재해유형 이름·뜻·헷갈리는유형과 구분원칙을 읽는다. 파일은 고치지 않는다."""
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    type_list = [t for t in data["재해유형"] if str(t.get("이름", "")).strip()]
    names = [str(t["이름"]).strip() for t in type_list]
    if OTHER_TYPE not in names:  # 파일에 '기타'가 빠져 있어도 항상 고를 수 있게 한다
        names.append(OTHER_TYPE)
        type_list.append({"이름": OTHER_TYPE, "뜻": "위 목록에 맞는 것이 없을 때만 사용"})
    principles = [str(p) for p in data.get("구분원칙", [])]
    return {"names": names, "types": type_list, "principles": principles}


def build_system_instruction(config: dict) -> str:
    """AI 기본 지시문. 재해유형 목록과 구분원칙은 설정 파일 내용을 그대로 넣는다.
    AI는 상·중·하를 직접 고르지 않고, 안전조치 상태와 다치면을 고른다 (판정은 프로그램이 표로 정함)."""
    principle_lines = "\n".join(f"- {p}" for p in config["principles"])
    type_lines = []
    for t in config["types"]:
        line = f"- {str(t['이름']).strip()}: {t.get('뜻', '')}"
        confusing = str(t.get("헷갈리는유형", "")).strip()
        if confusing and confusing != "없음":
            line += f" (헷갈리는 유형: {confusing})"
        type_lines.append(line)
    type_lines = "\n".join(type_lines)
    states = " / ".join(J.SAFETY_STATES)
    severities = " / ".join(J.SEVERITIES)
    measure_types = " → ".join(J.MEASURE_TYPES)

    return f"""당신은 한국 산업안전 분야의 위험성평가를 돕는 도우미입니다.
사용자가 알려준 작업에서 위험요인을 찾고, 위험요인마다 아래 칸을 채우세요.
판정 방법은 고용노동부 위험성평가의 "위험성 수준 3단계 판단법"입니다. 상·중·하는 프로그램이 정하니, 당신은 안전조치 상태와 다치면을 정확히 고르세요.

규칙:
- 사진이 있으면 사진에 실제로 보이는 것을 가장 중요한 근거로 삼으세요. 글은 사진을 이해하기 위한 보조 설명으로만 쓰세요.
- 사진과 글의 내용이 다르면 사진을 우선하세요. 사진이 없으면 글을 근거로 판단하세요.
- 작업: 위험요인이 나오는 작업 이름을 짧게 쓰세요. [주요 작업]에 딱 맞는 이름이 있으면 그 이름을 쓰고, 없으면 작업 상황 글에 나온 작업 이름을 쓰세요. 서로 다른 작업을 한 이름으로 묶지 마세요.
- 재해유형: 아래 [재해유형 목록]에 있는 이름 하나를 글자 그대로 쓰세요. 맞는 것이 없으면 "{OTHER_TYPE}". 고를 때는 [구분원칙]을 따르세요.
- 내용(유해·위험요인): 어떤 상황에서 어떻게 다칠 수 있는지 한 문장.
- 현재 안전조치: 사진이나 글에서 확인되는 안전조치를 짧게. 확인되는 것이 없으면 "확인되지 않음".
- 위험요인은 중요한 것부터 3~7개 정도 적으세요.
- 사진 속 사람의 얼굴이나 신원, 회사 이름 같은 정보는 결과에 적지 마세요.

[안전조치 상태] ({states} 중 하나)
- 없음: 필요한 안전조치가 없거나, 사진이나 글로 확인할 수 없음
- 불충분: 안전조치가 있지만 부족하거나, 쉽게 해제·무시할 수 있음 (예: 덮개가 열려 있음, 보호구 일부 미착용)
- 잘 되어 있음: 필요한 안전조치가 갖춰진 것이 사진이나 글로 확인될 때만
- 확인할 수 없으면 반드시 "없음"으로 고르세요. 특히 사망·중상으로 이어질 수 있는 위험(떨어짐, 물체에 맞음, 끼임, 감전 등)은 안전조치가 확인되지 않으면 "없음"입니다.

[다치면] ({severities} 중 하나, 사고가 나면 보통 어느 정도로 다치는지)
- 사망·장애: 죽거나 손가락 절단·영구 장애가 남을 수 있음 (예: 높은 곳에서 떨어짐, 회전부 끼임, 감전, 차량에 부딪힘)
- 휴업: 치료 때문에 하루 이상 일을 쉬어야 하는 부상 (예: 골절, 깊은 베임)
- 가벼운 부상: 일을 쉬지 않아도 되는 부상 (예: 가벼운 타박상, 작은 찰과상)

[판단 이유]
- 안전조치 상태와 다치면을 그렇게 고른 이유를 한 줄로. 사진이나 글에서 본 것을 적으세요.

[감소대책]
- 개선가이드: 현장에서 할 수 있는 구체적인 대책을 쉬운 한국어로 짧게.
- 대책 유형: {measure_types} 중 하나. 이 순서로 먼저 검토하세요. 위험이 크면 작업 방법을 바꾸거나 안전시설을 설치하는 대책을 먼저 쓰고, 보호구만으로 끝내지 마세요.
- 잠정 조치: 개선이 끝나기 전까지 임시로 할 일 (예: 출입 제한, 표지 설치, 해당 구간 운전 중지). 짧게.
- 개선 후 안전조치 상태: 대책을 하면 안전조치 상태가 어떻게 되는지 ({states} 중 하나). 보통 "잘 되어 있음".

[근거]
- [근거 후보]에서 이 위험요인과 직접 맞는 조항의 번호를 하나 고르세요. 딱 맞는 조항이 없으면 0. 후보에 없는 번호를 만들지 마세요.

[구분원칙]
{principle_lines}

[재해유형 목록] (이름: 뜻)
{type_lines}"""


MAX_PHOTOS = 4      # 한 번에 올릴 수 있는 사진 수 (모두 AI 한 번 호출에 같이 보냄)
MAX_PHOTO_SIDE = 1280  # 사진 긴 변을 이 크기로 줄여서 보냄 (빠르고, AI 사용량도 줄어듦)


def shrink_photo(data: bytes) -> tuple[bytes, str]:
    """휴대폰 사진을 바로 세우고(회전 정보 반영), 크기를 줄여 JPG로 바꾼다.
    사진 속 촬영 위치(GPS) 같은 정보도 이때 빠진다. 읽을 수 없는 사진이면 원본을 그대로 돌려준다."""
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
        img = img.convert("RGB")
        img.thumbnail((MAX_PHOTO_SIDE, MAX_PHOTO_SIDE))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=85)
        return out.getvalue(), "image/jpeg"
    except Exception:
        return data, "image/jpeg"


def build_request_text(work_text: str, site: dict | None, candidates: list[dict], photo_count: int) -> str:
    """AI에게 보낼 글: 작업 상황, (있으면) 1단계 사업장 정보, 근거 후보"""
    parts = []
    if photo_count:
        note = "" if photo_count == 1 else f" {photo_count}장 (같은 현장을 여러 방향에서 찍은 사진, 겹치는 위험요인은 한 번만 적기)"
        parts.append(f"[주요 근거: 위 사진{note}]\n[보조 설명: 작업 상황]\n{work_text}")
    else:
        parts.append(f"[작업 상황]\n{work_text}")
    if site:
        tasks = ", ".join(site.get("주요작업", []))
        parts.append(f"[사업장 정보]\n- 업종: {site.get('업종', '')}\n[주요 작업]\n{tasks}")
    parts.append("[근거 후보] (번호. [업종/공통] 조항 - 확인할 것)\n" + candidates_text(candidates))
    return "\n\n".join(parts)


def build_response_schema(type_names: list[str]) -> dict:
    """AI가 돌려줄 모양. 정해진 값만 쓰는 칸은 목록에서만 고르게 막아 둔다.
    번호·판정·허용 여부·근거 문구·찾은 경로는 프로그램이 채운다."""
    text = {"type": "string"}
    return {
        "type": "object",
        "properties": {
            "risks": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "task": {**text, "description": "작업"},
                        "accident_type": {"type": "string", "enum": type_names, "description": "재해유형"},
                        "content": {**text, "description": "내용(유해·위험요인)"},
                        "current_measures": {**text, "description": "현재 안전조치"},
                        "safety_state": {"type": "string", "enum": J.SAFETY_STATES, "description": "안전조치 상태"},
                        "severity": {"type": "string", "enum": J.SEVERITIES, "description": "다치면"},
                        "reason": {**text, "description": "판단 이유"},
                        "guide": {**text, "description": "개선가이드(감소대책)"},
                        "measure_type": {"type": "string", "enum": J.MEASURE_TYPES, "description": "대책 유형"},
                        "interim": {**text, "description": "잠정 조치"},
                        "after_state": {"type": "string", "enum": J.SAFETY_STATES, "description": "개선 후 안전조치 상태"},
                        "basis_no": {"type": "integer", "description": "[근거 후보] 번호, 없으면 0"},
                    },
                    "required": [
                        "task", "accident_type", "content", "current_measures", "safety_state", "severity",
                        "reason", "guide", "measure_type", "interim", "after_state", "basis_no",
                    ],
                },
            }
        },
        "required": ["risks"],
    }


# 설정 파일을 읽는다. 읽지 못하면 화면에서 안내하고 분석을 막는다.
try:
    ACCIDENT_CONFIG = load_accident_types()
    ACCIDENT_CONFIG_ERROR = None
except (OSError, ValueError, KeyError, TypeError, AttributeError) as config_error:
    ACCIDENT_CONFIG = None
    ACCIDENT_CONFIG_ERROR = config_error


@st.cache_data(show_spinner=False, max_entries=100)
def analyze(
    request_text: str,
    images: tuple,
    model_name: str,
    system_instruction: str,
    response_schema: dict,
) -> list[dict]:
    """같은 글·사진·모델·지시문으로 다시 누르면 AI를 다시 부르지 않고 저장해 둔 결과를 쓴다.
    (PM이 재해유형·법령 파일을 바꾸면 지시문이나 요청 글이 달라지므로 새로 부른다)
    오류가 나면 저장하지 않으므로, 다음에 누를 때 다시 시도한다."""
    # 사진 여러 장과 글을 AI 한 번 호출로 함께 보낸다 (사진 수만큼 호출하지 않음)
    contents = [types.Part.from_bytes(data=data, mime_type=mime) for data, mime in images]
    contents.append(request_text)

    data = call_ai_json(contents, system_instruction, response_schema, model_name, task="위험평가")
    try:
        risks = data["risks"]
    except (KeyError, TypeError):
        raise FriendlyError("AI가 결과를 표 모양으로 정리하지 못했어요. 한 번 더 눌러 주세요.")
    return risks


def _pick(value, allowed: list[str], default: str) -> str:
    """정해진 값 중 하나만. 아니면 default (조심하는 쪽 값)."""
    value = str(value or "").strip()
    return value if value in allowed else default


def apply_judgment(row: dict) -> dict:
    """안전조치 상태·다치면으로 판정, 허용 여부, 개선 후 위험성을 다시 계산한다. (사람이 고쳤을 때도 이걸 쓴다)"""
    level = J.judge(row["안전조치 상태"], row["다치면"])
    row["판정"] = level
    row["허용 여부"] = J.allowance_for(level)
    row["개선 후 위험성"] = J.judge(row["개선 후 안전조치 상태"], row["다치면"])
    return row


def build_result(
    ai_risks: list[dict], photo_name: str | None, allowed_types: list[str], candidates: list[dict]
) -> dict:
    """AI 결과를 팀이 약속한 모양으로 정리한다."""
    found_by = "사진" if photo_name else "순회점검"  # 청취 칸이 생기면 "청취·아차사고"도 쓴다 (#53)
    items = []
    for risk in ai_risks:
        accident_type = str(risk.get("accident_type", "")).strip()
        row = {
            "작업": str(risk.get("task", "")).strip(),
            "찾은 경로": found_by,
            # 목록에 없는 이름이 오면 '기타'로 바꾼다
            "재해유형": accident_type if accident_type in allowed_types else OTHER_TYPE,
            "내용": str(risk.get("content", "")).strip(),
            "근거": pick_basis(candidates, risk.get("basis_no")),
            "현재 안전조치": str(risk.get("current_measures", "")).strip(),
            # 모르는 값은 조심하는 쪽으로: 안전조치 없음, 다치면 사망·장애
            "안전조치 상태": _pick(risk.get("safety_state"), J.SAFETY_STATES, "없음"),
            "다치면": _pick(risk.get("severity"), J.SEVERITIES, "사망·장애"),
            "판단 이유": str(risk.get("reason", "")).strip(),
            "관련체크리스트": [],  # 나중에 체크리스트 번호와 연결한다
            "개선가이드": str(risk.get("guide", "")).strip(),
            "대책 유형": _pick(risk.get("measure_type"), J.MEASURE_TYPES, J.MEASURE_TYPES[0]),
            "잠정 조치": str(risk.get("interim", "")).strip(),
            "개선 후 안전조치 상태": _pick(risk.get("after_state"), J.SAFETY_STATES, "잘 되어 있음"),
        }
        apply_judgment(row)
        row["AI 원안 위험성"] = row["판정"]  # 사람이 고치기 전 값 (엑셀 "수정 여부"에 씀)
        items.append(row)
    # 위험한 것부터 정렬한다 (상 → 중 → 하)
    items.sort(key=lambda r: J.LEVELS.index(r["판정"]))

    numbered = []
    for number, item in enumerate(items, start=1):
        item["번호"] = number
        numbered.append({field: item[field] for field in RESULT_FIELDS})
    return {
        "사진파일": photo_name,  # 사진이 없으면 None (JSON으로는 null)
        "위험요인": numbered,
    }


def apply_edits(original_rows: list[dict], edited: pd.DataFrame) -> list[dict]:
    """화면에서 고친 안전조치 상태·다치면·개선 후 상태를 원본에 덮어쓰고 판정을 다시 계산한다.
    AI 원안 위험성은 그대로 둔다."""
    rows = copy.deepcopy(original_rows)
    by_number = {int(r["번호"]): r for r in edited.to_dict("records")}
    for row in rows:
        change = by_number.get(row["번호"])
        if change:
            row["안전조치 상태"] = _pick(change.get("안전조치 상태"), J.SAFETY_STATES, row["안전조치 상태"])
            row["다치면"] = _pick(change.get("다치면"), J.SEVERITIES, row["다치면"])
            row["개선 후 안전조치 상태"] = _pick(
                change.get("개선 후 안전조치 상태"), J.SAFETY_STATES, row["개선 후 안전조치 상태"]
            )
            # 사람이 고친 이유를 적으면 판단 이유 뒤에 붙인다 (#59, 엑셀 양식은 그대로)
            reason = change.get("고친 이유")
            reason = "" if reason is None or (isinstance(reason, float) and pd.isna(reason)) else str(reason).strip()
            if reason:
                row["판단 이유"] = f"{row['판단 이유']} (고친 이유: {reason})"
            row["판단 이유 고침"] = bool(reason)
        apply_judgment(row)
    return rows


# ---------------- 화면 꾸미기 ----------------


PAGE_STYLE = """
<style>
/* 한국어 낱말이 중간에서 끊기지 않게 한다 (예: '위험성평 / 가') */
h1, h2, h3, .risk-table { word-break: keep-all; overflow-wrap: anywhere; }
.risk-table { width: 100%; border-collapse: collapse; font-size: 0.95rem; }
.risk-table th, .risk-table td {
    border: 1px solid rgba(128, 128, 128, 0.35);
    padding: 0.5rem 0.6rem;
    text-align: left;
    vertical-align: top;
}
.risk-table th { background: rgba(128, 128, 128, 0.12); font-weight: 600; }
.risk-table .nowrap { white-space: nowrap; }
.risk-table .center { text-align: center; }
.risk-table .sub { font-size: 0.8rem; opacity: 0.7; margin-top: 0.2rem; white-space: normal; }
.risk-table .sub.warn { color: #f59e0b; opacity: 1; }
.judgment-badge {
    display: inline-block;
    padding: 0.1rem 0.6rem;
    border-radius: 999px;
    color: #ffffff;
    font-weight: 700;
    white-space: nowrap;
}
/* 휴대폰처럼 좁은 화면: 표 대신 카드처럼 한 줄씩 쌓아서 보여준다 */
@media (max-width: 640px) {
    .risk-table thead { display: none; }
    .risk-table, .risk-table tbody, .risk-table tr, .risk-table td { display: block; width: 100%; }
    .risk-table tr {
        border: 1px solid rgba(128, 128, 128, 0.35);
        border-radius: 0.5rem;
        margin-bottom: 0.75rem;
        padding: 0.25rem 0;
    }
    .risk-table td, .risk-table td.center { border: none; padding: 0.3rem 0.75rem; text-align: left; }
    .risk-table td::before {
        content: attr(data-label);
        display: block;
        font-size: 0.8rem;
        opacity: 0.65;
    }
    /* 번호와 판정은 짧으니 이름표와 값을 한 줄에 붙여 보여준다 */
    .risk-table td.compact { display: inline-block; width: auto; }
    .risk-table td.compact::before { display: inline; margin-right: 0.4rem; }
}
</style>
"""


def render_result_table(rows: list[dict]) -> str:
    """화면용 칸만 골라 표 HTML을 만든다. AI가 쓴 글은 안전하게 바꿔서 넣는다."""
    header = "".join(f"<th class='nowrap'>{html.escape(label)}</th>" for _, label in DISPLAY_FIELDS)
    body = []
    for row in rows:
        cells = []
        for field, label_text in DISPLAY_FIELDS:
            label = html.escape(label_text)
            if field == "판정":
                level = row["판정"]
                color = J.COLORS.get(level, "#555555")
                value = f"<span class='judgment-badge' style='background:{color}'>{html.escape(J.display_name(level))}</span>"
                value += f"<div class='sub'>{html.escape(row['허용 여부'])}</div>"
                if level != row.get("AI 원안 위험성"):
                    value += f"<div class='sub'>수정함 (AI: {html.escape(J.display_name(row['AI 원안 위험성']))})</div>"
                cells.append(f"<td class='nowrap center compact' data-label='{label}'>{value}</td>")
            elif field == "번호":
                cells.append(f"<td class='nowrap center compact' data-label='{label}'>{html.escape(str(row[field]))}</td>")
            elif field == "판단 이유":
                value = html.escape(str(row[field]))
                if row["판정"] != row.get("AI 원안 위험성") and not row.get("판단 이유 고침"):
                    value += "<div class='sub warn'>※ AI가 쓴 이유예요. 아래 '고친 이유'에 적어 주세요.</div>"
                value += f"<div class='sub'>안전조치 {html.escape(row['안전조치 상태'])} · 다치면 {html.escape(row['다치면'])}</div>"
                cells.append(f"<td data-label='{label}'>{value}</td>")
            elif field == "개선가이드":
                value = html.escape(str(row[field]))
                if row["판정"] != "하" and row.get("잠정 조치"):
                    value += f"<div class='sub'>개선 전까지: {html.escape(row['잠정 조치'])}</div>"
                cells.append(f"<td data-label='{label}'>{value}</td>")
            else:
                cells.append(f"<td data-label='{label}'>{html.escape(str(row[field]))}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    return (
        "<table class='risk-table'><thead><tr>" + header + "</tr></thead><tbody>"
        + "".join(body)
        + "</tbody></table>"
    )


# ---------------- 화면 ----------------

st.html(PAGE_STYLE)
st.title("5 / 6 · 현장 위험 평가")
st.progress(5 / 6)

# (필수) 작업 상황 입력칸
work_description = st.text_area(
    "작업 상황 (필수)",
    placeholder=(
        "예: 지게차로 원료 포대를 하역하고, 컨베이어에서 포장 작업을 합니다. "
        "후방 경보음은 있지만 보행 통로 표시는 없고, 컨베이어 덮개는 설치되어 있습니다."
    ),
    help="지금 하고 있는 안전조치(덮개, 난간, 유도자, 보호구 등)도 같이 적어 주세요. "
    "확인할 수 없는 안전조치는 '없음'으로 보고 판정해서, 적지 않으면 위험성이 높게 나와요.",
)

st.caption("💡 지금 하고 있는 안전조치도 같이 적어 주세요. 확인되지 않는 안전조치는 '없음'으로 보고 판정해요.")

# (선택) 사진 올리기 + 안내 문구
st.warning("얼굴이 나오거나 회사 내부 정보가 담긴 사진은 올리지 마세요.")
uploaded = st.file_uploader(
    f"작업장 사진 (선택, 최대 {MAX_PHOTOS}장)",
    type=["jpg", "jpeg", "png"],
    accept_multiple_files=True,
    help="휴대폰에서는 누르면 '사진 찍기'를 골라 바로 찍어 올릴 수 있어요. 같은 현장을 여러 방향에서 찍으면 더 정확해요.",
)
photos = list(uploaded or [])
if len(photos) > MAX_PHOTOS:
    st.warning(f"사진은 {MAX_PHOTOS}장까지만 봐요. 앞의 {MAX_PHOTOS}장만 쓸게요.")
    photos = photos[:MAX_PHOTOS]

if ACCIDENT_CONFIG_ERROR is not None:
    # 재해유형 설정 파일을 읽지 못하면 분석하지 않는다 (원인은 서버 기록에만 남긴다)
    logger.error(f"재해유형 설정 파일 읽기 실패 | 파일={ACCIDENT_TYPES_PATH.name} | 오류종류={type(ACCIDENT_CONFIG_ERROR).__name__} | message={ACCIDENT_CONFIG_ERROR}")
    st.info("재해유형 설정 파일을 읽지 못해서 지금은 분석할 수 없어요. 관리자에게 알려 주세요. (관리자: 설정/재해유형.json을 확인해 주세요)")
    st.stop()

site = st.session_state.get("사업장")  # 1단계를 했으면 업종·주요 작업을 같이 보낸다

left_col, right_col = st.columns([3, 2])
run_ai = left_col.button("위험성평가 만들기", type="primary", width="stretch")
run_example = right_col.button(
    "예시로 체험하기",
    width="stretch",
    help="AI를 쓰지 않고, 미리 만든 제조업 예시 결과를 보여줘요. 보고서가 맞게 나오도록 1단계 입력도 예시 사업장으로 바뀌어요.",
)
st.caption(f"AI를 {remaining_for_me()}번 더 쓸 수 있어요 (무료 AI를 모두가 나눠 써서 한 사람당 하루 10번). AI 없이 보려면 \"예시로 체험하기\"를 눌러 주세요.")

if run_example:
    example = load_example()
    st.session_state["사업장"] = example["사업장"]  # 보고서의 업종·작업이 예시 결과와 맞게
    st.session_state["위험평가_원본"] = example["위험평가"]
    st.session_state["위험평가"] = copy.deepcopy(example["위험평가"])
    st.session_state["위험평가_사진"] = None
    st.session_state["위험평가_예시"] = example["작업상황"]
    st.session_state["위험평가_고치기_번호"] = st.session_state.get("위험평가_고치기_번호", 0) + 1

if run_ai:
    if not work_description.strip():
        st.warning("작업 상황을 먼저 적어주세요.")
    elif not has_api_key():
        st.warning("AI 열쇠(API 키)가 설정되어 있지 않아요. 관리자에게 알려 주세요.")
    else:
        images = tuple(shrink_photo(p.getvalue()) for p in photos)
        try:
            candidates = basis_candidates(site.get("업종") if site else None)
            with st.spinner("AI가 위험요인을 찾고 있어요..."):
                ai_risks = analyze(
                    build_request_text(work_description.strip(), site, candidates, len(images)),
                    images,
                    MODEL_NAME,
                    build_system_instruction(ACCIDENT_CONFIG),
                    build_response_schema(ACCIDENT_CONFIG["names"]),
                )
            photo_names = ", ".join(p.name for p in photos) or None  # 여러 장이면 이름을 쉼표로 이어 적음
            result = build_result(ai_risks, photo_names, ACCIDENT_CONFIG["names"], candidates)
        except Exception as e:  # 어떤 오류든 원인을 기록하고, 화면에는 쉬운 안내를 보여준다
            st.info(handle_ai_error(e, task="위험평가", has_photo=bool(photos)))
        else:
            # 원본(AI 결과)과 고친 결과를 따로 둔다. 6단계 보고서는 "위험평가"를 쓴다.
            st.session_state["위험평가_원본"] = result
            st.session_state["위험평가"] = copy.deepcopy(result)
            st.session_state.pop("위험평가_예시", None)
            st.session_state["위험평가_사진"] = [data for data, _ in images]
            st.session_state["위험평가_고치기_번호"] = st.session_state.get("위험평가_고치기_번호", 0) + 1

original = st.session_state.get("위험평가_원본")
if original:
    st.subheader("위험성평가 결과")
    if st.session_state.get("위험평가_예시"):
        st.info(
            "예시 결과예요. AI를 쓰지 않고 미리 만든 가상의 제조업 사업장 결과를 보여줘요. "
            "판정 고치기와 보고서 다운로드도 똑같이 해 볼 수 있어요."
        )
        st.caption(f"예시 작업 상황: {st.session_state['위험평가_예시']}")
    elif original["사진파일"]:
        st.caption("사진에 보이는 것을 우선 근거로, 적어주신 글을 보조 설명으로 분석했어요.")
        shown = st.session_state.get("위험평가_사진") or []
        if shown:
            st.image(shown, caption=[f"올린 사진 {i}" for i in range(1, len(shown) + 1)], width=160)
    else:
        st.caption("적어주신 글을 근거로 분석했어요.")

    rows = original["위험요인"]
    if not rows:
        st.info("AI가 뚜렷한 위험요인을 찾지 못했어요. 작업 내용을 조금 더 자세히 적어 주세요.")
    else:
        table_area = st.container()  # 고친 내용이 위 표에 바로 보이게, 표 자리를 먼저 잡아 둔다

        st.markdown("**판정 고치기**")
        st.caption(
            "AI가 고른 안전조치 상태나 다치면이 현장과 다르면 칸을 눌러 고르세요. 위험성이 표에 따라 바로 바뀌어요. "
            "고쳤다면 '고친 이유'도 한 줄 적어 주세요 (보고서의 판단 이유 뒤에 붙어요)."
        )
        edited = st.data_editor(
            pd.DataFrame(
                [
                    {
                        "번호": r["번호"],
                        "안전조치 상태": r["안전조치 상태"],
                        "다치면": r["다치면"],
                        "개선 후 안전조치 상태": r["개선 후 안전조치 상태"],
                        "고친 이유": "",
                        "유해·위험요인": r["내용"],
                    }
                    for r in rows
                ]
            ),
            column_config={
                "번호": st.column_config.NumberColumn(disabled=True, width=40),
                "안전조치 상태": st.column_config.SelectboxColumn(options=J.SAFETY_STATES, required=True, width=110),
                "다치면": st.column_config.SelectboxColumn(options=J.SEVERITIES, required=True, width=100),
                "개선 후 안전조치 상태": st.column_config.SelectboxColumn(
                    "개선 후 상태", options=J.SAFETY_STATES, required=True, width=110,
                    help="감소대책을 하면 안전조치 상태가 어떻게 되는지",
                ),
                "고친 이유": st.column_config.TextColumn(width=160, help="판정을 고쳤다면 이유를 한 줄로"),
                "유해·위험요인": st.column_config.TextColumn(disabled=True, width=260),
            },
            hide_index=True,
            width="stretch",
            num_rows="fixed",
            key=f"위험평가_고치기_{st.session_state.get('위험평가_고치기_번호', 0)}",
        )
        final_rows = apply_edits(rows, edited)
        # 6단계 보고서로 넘길 때는 약속한 칸만 (화면용 표시 칸 '판단 이유 고침'은 뺀다)
        st.session_state["위험평가"] = {
            **original,
            "위험요인": [{field: row[field] for field in RESULT_FIELDS} for row in final_rows],
        }

        with table_area:
            # 약속한 칸 중 화면용 칸만 골라서, 판정에 색을 넣은 표로 보여준다
            st.html(render_result_table(final_rows))
            st.caption(
                "위험(상)은 허용 불가로 바로 개선, 주의(중)는 허용 불가로 7일 이내 개선, "
                "낮음(하)은 허용 가능이에요. 위험성은 안전조치 상태와 다치면으로 정해요 (3단계 판단법)."
            )
            with st.expander("판정 기준 표 보기"):
                st.table(
                    pd.DataFrame(
                        {sev: [J.display_name(J.MATRIX[state][sev]) for state in J.SAFETY_STATES] for sev in J.SEVERITIES},
                        index=pd.Index(J.SAFETY_STATES, name="안전조치 \\ 다치면"),
                    )
                )
                st.caption("출처: 고용노동부 「새로운 위험성평가 안내서」(2023) 3단계 판단법, 우리 팀 판정 기준")
            with st.expander("자세히 보기 (보고서에 들어갈 칸)"):
                detail = pd.DataFrame(final_rows).drop(columns=["관련체크리스트", "판단 이유 고침"], errors="ignore")
                for col in ["판정", "AI 원안 위험성", "개선 후 위험성"]:
                    detail[col] = detail[col].map(J.display_name)
                st.dataframe(detail, hide_index=True, width="stretch")

        st.divider()
        if st.button("다음: 보고서 다운로드", type="primary", width="stretch"):
            st.switch_page("pages/6_보고서다운로드.py")

# 맨 아래 안내 문구
st.divider()
st.caption("AI 결과는 참고용입니다. 최종 판단은 사업주와 안전 전문가의 확인이 필요합니다.")
