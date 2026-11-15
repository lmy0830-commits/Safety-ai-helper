import html
import json
from pathlib import Path

import streamlit as st
from google.genai import types

# 모델·키·오류 안내·기록은 위험 평가와 체크리스트가 함께 쓰는 ai/common.py에 있다
from ai.common import (
    MODEL_NAME,
    FriendlyError,
    call_ai_json,
    handle_ai_error,
    has_api_key,
    logger,
)
from ai.checklist import generate_checklist, list_industries

# 판정은 이 셋 중 하나만 쓴다 (위험한 순서)
JUDGMENTS = ["위험", "주의", "안전"]
# 판정별 허용 여부 (11/15 팀 결정). 엑셀 보고서의 "허용 여부" 칸도 이 값을 쓴다.
ALLOWANCE = {
    "위험": "허용 불가 (바로 개선)",
    "주의": "허용 불가 (기한 안에 개선)",
    "안전": "허용 가능",
}


def allowance_for(judgment: str) -> str:
    """판정으로 허용 여부를 정한다. 모르는 값이면 조심하는 쪽(허용 불가)으로."""
    return ALLOWANCE.get(judgment, ALLOWANCE["주의"])

# 결과 약속: 위험요인 하나마다 이 순서로 칸을 둔다
RESULT_FIELDS = ["번호", "재해유형", "내용", "판정", "근거", "관련체크리스트", "개선가이드"]
# 화면 표에는 이 칸만 보여준다
DISPLAY_FIELDS = ["번호", "재해유형", "내용", "판정", "개선가이드"]

# ---------------- 재해유형 (PM 설정 파일에서 읽기만 한다) ----------------

ACCIDENT_TYPES_PATH = Path(__file__).parent / "설정" / "재해유형.json"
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
    """AI 기본 지시문. 재해유형 목록과 구분원칙은 설정 파일 내용을 그대로 넣는다."""
    principle_lines = "\n".join(f"- {p}" for p in config["principles"])
    type_lines = []
    for t in config["types"]:
        line = f"- {str(t['이름']).strip()}: {t.get('뜻', '')}"
        confusing = str(t.get("헷갈리는유형", "")).strip()
        if confusing and confusing != "없음":
            line += f" (헷갈리는 유형: {confusing})"
        type_lines.append(line)
    type_lines = "\n".join(type_lines)

    return f"""당신은 한국 산업안전 분야의 위험성평가를 돕는 도우미입니다.
사용자가 알려준 작업에서 위험요인을 찾고, 재해유형, 내용, 판정, 개선가이드를 적으세요.

규칙:
- 사진이 있으면 사진에 실제로 보이는 것을 가장 중요한 근거로 삼으세요. 글은 사진을 이해하기 위한 보조 설명으로만 쓰세요.
- 사진과 글의 내용이 다르면 사진을 우선하세요.
- 사진이 없으면 글을 근거로 판단하세요.
- 재해유형은 아래 [재해유형 목록]에 있는 이름 하나를 글자 그대로 쓰세요. 맞는 것이 없으면 "{OTHER_TYPE}"를 쓰세요.
- 재해유형을 고를 때는 아래 [구분원칙]을 따르세요.
- 내용은 어떤 상황에서 어떻게 다칠 수 있는지 한 문장으로 적으세요.
- 판정은 반드시 "위험", "주의", "안전" 중 하나로만 적고, 아래 [판정 기준]을 따르세요.
- 개선가이드는 현장에서 바로 할 수 있는 구체적인 행동으로, 쉬운 한국어로 짧게 적으세요.
- 위험요인은 중요한 것부터 3~7개 정도 적으세요.
- 사진 속 사람의 얼굴이나 신원, 회사 이름 같은 정보는 결과에 적지 마세요.

[판정 기준]
- 위험: 사망·중상으로 이어질 수 있는데 안전조치가 없음 (예: 난간 없는 고소작업, 덮개 없는 회전부, 노출된 충전부). 허용 불가, 바로 작업을 멈추고 개선해야 함
- 주의: 안전조치가 있지만 부족하거나, 가벼운 부상 가능 (예: 미끄럼 표지는 있으나 바닥 젖음, 보호구 일부 미착용). 허용 불가, 정해진 기한 안에 개선해야 함
- 안전: 필요한 안전조치가 갖춰져 있음. 허용 가능, 현재 상태를 유지하고 정기 점검
- 안전조치가 있는지 사진이나 글로 확인할 수 없을 때는 이렇게 판정:
  - 사망·중상으로 이어질 수 있는 위험(떨어짐, 물체에 맞음, 끼임, 감전 등)은 안전조치가 있다고 확인되지 않으면 위험
  - 가벼운 부상 위험은 안전조치를 확인할 수 없으면 주의
  - 안전은 필요한 안전조치가 갖춰진 것이 사진이나 글로 확인될 때만

[구분원칙]
{principle_lines}

[재해유형 목록] (이름: 뜻)
{type_lines}"""


def build_response_schema(type_names: list[str]) -> dict:
    """AI가 돌려줄 모양. AI는 4칸만 채우고, 번호·근거·관련체크리스트는 프로그램이 채운다.
    재해유형은 목록에 있는 이름만 고를 수 있게 막아 둔다."""
    return {
        "type": "object",
        "properties": {
            "risks": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "accident_type": {"type": "string", "enum": type_names, "description": "재해유형"},
                        "content": {"type": "string", "description": "내용"},
                        "judgment": {"type": "string", "enum": JUDGMENTS, "description": "판정"},
                        "guide": {"type": "string", "description": "개선가이드"},
                    },
                    "required": ["accident_type", "content", "judgment", "guide"],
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
    work_text: str,
    image_bytes: bytes | None,
    image_mime: str | None,
    model_name: str,
    system_instruction: str,
    response_schema: dict,
) -> list[dict]:
    """같은 글·사진·모델·지시문으로 다시 누르면 AI를 다시 부르지 않고 저장해 둔 결과를 쓴다.
    (PM이 재해유형 파일을 바꾸면 지시문이 달라지므로 새로 부른다)
    오류가 나면 저장하지 않으므로, 다음에 누를 때 다시 시도한다."""
    # 사진과 글을 한 번의 호출로 함께 보낸다
    contents = []
    if image_bytes:
        contents.append(types.Part.from_bytes(data=image_bytes, mime_type=image_mime))
        contents.append(f"[주요 근거: 위 사진]\n[보조 설명: 작업 상황]\n{work_text}")
    else:
        contents.append(f"[작업 상황]\n{work_text}")

    data = call_ai_json(contents, system_instruction, response_schema, model_name)
    try:
        risks = data["risks"]
    except KeyError:
        raise FriendlyError("AI가 결과를 표 모양으로 정리하지 못했어요. 한 번 더 눌러 주세요.")

    return risks


def build_result(ai_risks: list[dict], photo_name: str | None, allowed_types: list[str]) -> dict:
    """AI 결과를 팀이 약속한 모양으로 정리한다."""
    items = []
    for risk in ai_risks:
        judgment = risk.get("judgment", "")
        accident_type = str(risk.get("accident_type", "")).strip()
        items.append({
            # 목록에 없는 이름이 오면 '기타'로 바꾼다
            "재해유형": accident_type if accident_type in allowed_types else OTHER_TYPE,
            "내용": str(risk.get("content", "")).strip(),
            "판정": judgment if judgment in JUDGMENTS else "주의",
            "개선가이드": str(risk.get("guide", "")).strip(),
        })
    # 위험한 것부터 정렬한다
    items.sort(key=lambda r: JUDGMENTS.index(r["판정"]))

    numbered = []
    for number, item in enumerate(items, start=1):
        numbered.append({
            "번호": number,
            "재해유형": item["재해유형"],
            "내용": item["내용"],
            "판정": item["판정"],
            "근거": "",  # 나중에 법령 자료 기능이 생기면 채운다
            "관련체크리스트": [],  # 나중에 체크리스트 기능이 생기면 채운다
            "개선가이드": item["개선가이드"],
        })
    return {
        "사진파일": photo_name,  # 사진이 없으면 None (JSON으로는 null)
        "위험요인": numbered,
    }


# ---------------- 화면 꾸미기 ----------------

# 판정별 색 (글자는 그대로 두고 바탕색만 더한다. 흰 글자가 잘 읽히는 진한 색)
JUDGMENT_COLORS = {"위험": "#c62828", "주의": "#b45309", "안전": "#2e7d32"}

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
    header = "".join(f"<th class='nowrap'>{html.escape(field)}</th>" for field in DISPLAY_FIELDS)
    body = []
    for row in rows:
        cells = []
        for field in DISPLAY_FIELDS:
            value = html.escape(str(row[field]))
            label = html.escape(field)
            if field == "판정":
                color = JUDGMENT_COLORS.get(row[field], "#555555")
                value = f"<span class='judgment-badge' style='background:{color}'>{value}</span>"
                cells.append(f"<td class='nowrap center compact' data-label='{label}'>{value}</td>")
            elif field == "번호":
                cells.append(f"<td class='nowrap center compact' data-label='{label}'>{value}</td>")
            else:
                cells.append(f"<td data-label='{label}'>{value}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    return (
        "<table class='risk-table'><thead><tr>" + header + "</tr></thead><tbody>"
        + "".join(body)
        + "</tbody></table>"
    )


# ---------------- 화면 ----------------

st.html(PAGE_STYLE)
st.title("AI 사업장 위험성평가 도우미")

# (필수) 작업 상황 입력칸
work_description = st.text_area(
    "작업 상황 (필수)",
    placeholder="예: 지게차로 원료 포대를 하역하고, 컨베이어에서 포장 작업을 합니다.",
)

# (선택) 사진 올리기 + 안내 문구
st.warning("얼굴이 나오거나 회사 내부 정보가 담긴 사진은 올리지 마세요.")
photo = st.file_uploader("작업장 사진 (선택)", type=["jpg", "jpeg", "png"])

if ACCIDENT_CONFIG_ERROR is not None:
    # 재해유형 설정 파일을 읽지 못하면 분석하지 않는다 (원인은 서버 기록에만 남긴다)
    logger.error(f"재해유형 설정 파일 읽기 실패 | 파일={ACCIDENT_TYPES_PATH.name} | 오류종류={type(ACCIDENT_CONFIG_ERROR).__name__} | message={ACCIDENT_CONFIG_ERROR}")
    st.info("재해유형 설정 파일을 읽지 못해서 지금은 분석할 수 없어요. 관리자에게 알려 주세요. (관리자: 설정/재해유형.json을 확인해 주세요)")
    st.stop()

if st.button("위험성평가 만들기", type="primary"):
    if not work_description.strip():
        st.warning("작업 상황을 먼저 적어주세요.")
    elif not has_api_key():
        st.warning("AI 열쇠(API 키)가 설정되어 있지 않아요. .env 파일에 AI_API_KEY를 넣어 주세요.")
    else:
        image_bytes = photo.getvalue() if photo else None
        image_mime = photo.type if photo else None
        try:
            with st.spinner("AI가 위험요인을 찾고 있어요..."):
                ai_risks = analyze(
                    work_description.strip(),
                    image_bytes,
                    image_mime,
                    MODEL_NAME,
                    build_system_instruction(ACCIDENT_CONFIG),
                    build_response_schema(ACCIDENT_CONFIG["names"]),
                )
            result = build_result(ai_risks, photo.name if photo else None, ACCIDENT_CONFIG["names"])
        except Exception as e:  # 어떤 오류든 원인을 기록하고, 화면에는 쉬운 안내를 보여준다
            st.info(handle_ai_error(e, task="위험평가", has_photo=photo is not None))
        else:
            rows = result["위험요인"]
            st.subheader("위험성평가 결과")
            if photo:
                st.caption("사진에 보이는 것을 우선 근거로, 적어주신 글을 보조 설명으로 분석했어요.")
            else:
                st.caption("적어주신 글을 근거로 분석했어요.")
            if photo:
                # 올린 사진을 결과 표 위에 작게 보여준다
                st.image(image_bytes, caption="올린 사진", width=240)
            if rows:
                # 약속한 칸 중 화면용 칸만 골라서, 판정에 색을 넣은 표로 보여준다
                st.html(render_result_table(rows))
                st.caption("허용 여부: 위험·주의는 허용 불가(위험은 바로, 주의는 정해진 기한 안에 개선), 안전은 허용 가능이에요.")
            else:
                st.info("AI가 뚜렷한 위험요인을 찾지 못했어요. 작업 내용을 조금 더 자세히 적어 주세요.")

# 맨 아래 안내 문구
st.divider()
st.caption("AI 결과는 참고용입니다. 최종 판단은 사업주와 안전 전문가의 확인이 필요합니다.")


# ---------------- 체크리스트 생성 (시험용) ----------------
# ai/checklist.py가 잘 동작하는지 확인하는 칸. 나중에 정식 화면(pages/)이 생기면 지운다.

with st.expander("체크리스트 생성 (시험용)"):
    try:
        industries = list_industries()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as settings_error:
        logger.error(f"업종 설정 읽기 실패 | 오류종류={type(settings_error).__name__} | message={settings_error}")
        industries = []
        st.info("업종 설정 파일을 읽지 못했어요. 관리자에게 알려 주세요. (관리자: 설정/재해유형.json을 확인해 주세요)")

    if industries:
        cl_industry = st.selectbox("업종", industries, key="cl_industry")
        cl_workers = st.number_input("근로자 수", min_value=1, value=10, step=1, key="cl_workers")
        cl_tasks_text = st.text_area(
            "주요 작업 (쉼표나 줄바꿈으로 여러 개)",
            placeholder="예: 지게차 하역, 컨베이어 포장",
            key="cl_tasks",
        )

        if st.button("체크리스트 만들기", key="cl_button"):
            cl_tasks = [t for t in cl_tasks_text.replace("\n", ",").split(",") if t.strip()]
            if not cl_tasks:
                st.warning("주요 작업을 하나 이상 적어 주세요.")
            elif not has_api_key():
                st.warning("AI 열쇠(API 키)가 설정되어 있지 않아요. .env 파일에 AI_API_KEY를 넣어 주세요.")
            else:
                try:
                    with st.spinner("AI가 체크리스트를 만들고 있어요..."):
                        checklist = generate_checklist(cl_industry, int(cl_workers), cl_tasks)
                except Exception as e:  # 위험 평가와 같은 방식으로 원인 기록 + 쉬운 안내
                    st.info(handle_ai_error(e, task="체크리스트"))
                else:
                    st.caption(f"항목 {len(checklist)}개 · 근거·결과·메모는 아직 빈칸이에요.")
                    st.table(checklist, hide_index=True)
