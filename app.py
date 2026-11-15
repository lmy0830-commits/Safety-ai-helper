import html
import json
import logging
import os
import re
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

# .env 파일에서 설정을 읽어온다 (키 값은 화면이나 기록에 절대 출력하지 않는다)
load_dotenv()
DEFAULT_MODEL = "gemini-3.5-flash-lite"
MODEL_NAME = os.getenv("AI_MODEL") or DEFAULT_MODEL

# 판정은 이 셋 중 하나만 쓴다 (위험한 순서)
JUDGMENTS = ["위험", "주의", "안전"]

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
- 위험: 사망·중상으로 이어질 수 있는데 안전조치가 없음 (예: 난간 없는 고소작업, 덮개 없는 회전부, 노출된 충전부)
- 주의: 안전조치가 있지만 부족하거나, 가벼운 부상 가능 (예: 미끄럼 표지는 있으나 바닥 젖음, 보호구 일부 미착용)
- 안전: 필요한 안전조치가 갖춰져 있음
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


class FriendlyError(Exception):
    """화면에 그대로 보여줘도 되는 쉬운 안내 문구를 담는 오류"""


# ---------------- 오류 기록(로그) ----------------

# 서버 기록에 남길 도구. 화면에는 나오지 않고, 앱을 실행한 창(또는 배포한 곳의 로그)에만 남는다.
logger = logging.getLogger("safety_ai")
if not logger.handlers:  # 화면이 새로 그려질 때마다 중복으로 붙지 않게 한 번만 설정
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False

# Google API 키 모양 (AIza로 시작하는 39글자)과 주소 속 key=... 부분
_KEY_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z_\-]{35,}"),
    re.compile(r"(key=)(?!\[키 가림\])[^&\s\"']+", re.IGNORECASE),
]


def redact(text: str) -> str:
    """기록에 남기기 전에 API 키로 보이는 부분을 모두 [키 가림]으로 바꾼다."""
    api_key = os.getenv("AI_API_KEY")
    if api_key:
        text = text.replace(api_key, "[키 가림]")
    for pattern in _KEY_PATTERNS:
        text = pattern.sub(lambda m: (m.group(1) if m.groups() else "") + "[키 가림]", text)
    return text


# ---------------- 오류 원인 나누기 ----------------

ERROR_KEY = "키 문제"
ERROR_MODEL = "모델 이름 문제"
ERROR_QUOTA = "한도 초과"
ERROR_PHOTO = "사진 문제"
ERROR_OTHER = "그 밖의 오류"


def classify_error(error: Exception, has_photo: bool) -> str:
    """오류를 5가지 원인 중 하나로 나눈다."""
    if not isinstance(error, errors.APIError):
        return ERROR_OTHER
    code = error.code
    status = (error.status or "").upper()
    text = f"{error.message or ''} {error.details or ''}".lower()

    if code == 429 or status == "RESOURCE_EXHAUSTED":
        return ERROR_QUOTA
    # 잘못된 키는 400으로 오는 경우가 많아서, 메시지 내용으로도 확인한다
    if (
        code in (401, 403)
        or status in ("UNAUTHENTICATED", "PERMISSION_DENIED")
        or "api key" in text
        or "api_key" in text
    ):
        return ERROR_KEY
    if code == 404 or ("model" in text and ("not found" in text or "not supported" in text)):
        return ERROR_MODEL
    if code == 400 and (has_photo or any(word in text for word in ("image", "mime", "inline_data"))):
        return ERROR_PHOTO
    return ERROR_OTHER


def log_error(error: Exception, category: str, has_photo: bool) -> None:
    """진짜 원인을 서버 기록에 남긴다. 키 값과 사용자가 적은 글은 남기지 않는다."""
    if isinstance(error, errors.APIError):
        detail = f"code={error.code} status={error.status} message={error.message}"
    else:
        detail = f"message={error}"
    logger.error(
        redact(
            f"AI 호출 실패 | 원인={category} | 오류종류={type(error).__name__} | "
            f"{detail} | 사진={'있음' if has_photo else '없음'} | 모델={MODEL_NAME}"
        )
    )


def friendly_message(error: Exception, category: str) -> str:
    """원인에 맞는 쉬운 한국어 안내 (원래 오류 내용은 화면에 보여주지 않는다)"""
    if isinstance(error, FriendlyError):
        return str(error)
    if category == ERROR_KEY:
        return (
            "AI 열쇠(API 키)에 문제가 있어서 분석하지 못했어요. 키가 틀렸거나, 만료됐거나, 사용 권한이 없을 수 있어요. "
            "관리자에게 알려 주세요. (관리자: AI_API_KEY 설정을 확인해 주세요)"
        )
    if category == ERROR_MODEL:
        return (
            "AI 모델 이름에 문제가 있어서 분석하지 못했어요. 관리자에게 알려 주세요. "
            f"(관리자: AI_MODEL 설정 '{MODEL_NAME}'이 맞는지 확인해 주세요)"
        )
    if category == ERROR_QUOTA:
        return "오늘 쓸 수 있는 AI 사용량을 다 썼어요. 오후 5시 이후에 다시 시도해 주세요."
    if category == ERROR_PHOTO:
        return "올린 사진을 AI가 읽지 못했어요. 다른 사진(JPG, PNG)으로 바꾸거나, 사진 없이 다시 해 보세요."
    return "AI 분석 중에 문제가 생겼어요. 잠시 뒤에 다시 눌러 주세요. 계속 안 되면 관리자에게 알려 주세요."


@st.cache_resource
def get_client(api_key: str) -> genai.Client:
    return genai.Client(api_key=api_key)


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
    api_key = os.getenv("AI_API_KEY")
    client = get_client(api_key)

    # 사진과 글을 한 번의 호출로 함께 보낸다
    contents = []
    if image_bytes:
        contents.append(types.Part.from_bytes(data=image_bytes, mime_type=image_mime))
        contents.append(f"[주요 근거: 위 사진]\n[보조 설명: 작업 상황]\n{work_text}")
    else:
        contents.append(f"[작업 상황]\n{work_text}")

    response = client.models.generate_content(
        model=model_name,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            response_json_schema=response_schema,
            temperature=0.2,
        ),
    )

    try:
        data = json.loads(response.text or "")
        risks = data["risks"]
    except (ValueError, KeyError, TypeError):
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
    elif not os.getenv("AI_API_KEY"):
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
            category = classify_error(e, has_photo=photo is not None)
            log_error(e, category, has_photo=photo is not None)
            st.info(friendly_message(e, category))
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
            else:
                st.info("AI가 뚜렷한 위험요인을 찾지 못했어요. 작업 내용을 조금 더 자세히 적어 주세요.")

# 맨 아래 안내 문구
st.divider()
st.caption("AI 결과는 참고용입니다. 최종 판단은 사업주와 안전 전문가의 확인이 필요합니다.")
