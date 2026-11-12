import json
import os

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

# .env 파일에서 설정을 읽어온다 (키 값은 화면이나 기록에 절대 출력하지 않는다)
load_dotenv()
DEFAULT_MODEL = "gemini-3.5-flash-lite"
MODEL_NAME = os.getenv("AI_MODEL") or DEFAULT_MODEL

RISK_LEVELS = ["높음", "중간", "낮음"]

# AI에게 주는 기본 지시문
SYSTEM_INSTRUCTION = """당신은 한국 산업안전 분야의 위험성평가를 돕는 도우미입니다.
사용자가 알려준 작업에서 위험요인을 찾고, 위험도와 개선대책을 제안하세요.

규칙:
- 사진이 있으면 사진에 실제로 보이는 것을 가장 중요한 근거로 삼으세요. 글은 사진을 이해하기 위한 보조 설명으로만 쓰세요.
- 사진과 글의 내용이 다르면 사진을 우선하세요.
- 사진이 없으면 글을 근거로 판단하세요.
- 위험도는 반드시 "높음", "중간", "낮음" 중 하나로만 적으세요.
- 개선대책은 현장에서 바로 할 수 있는 구체적인 행동으로, 쉬운 한국어로 짧게 적으세요.
- 위험요인은 중요한 것부터 3~7개 정도 적으세요.
- 사진 속 사람의 얼굴이나 신원, 회사 이름 같은 정보는 결과에 적지 마세요."""

# AI가 돌려줄 결과의 모양 (표 칸에 맞춤)
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "risks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "hazard": {"type": "string", "description": "위험요인"},
                    "level": {"type": "string", "enum": RISK_LEVELS, "description": "위험도"},
                    "measure": {"type": "string", "description": "개선대책"},
                },
                "required": ["hazard", "level", "measure"],
            },
        }
    },
    "required": ["risks"],
}


class FriendlyError(Exception):
    """화면에 그대로 보여줘도 되는 쉬운 안내 문구를 담는 오류"""


@st.cache_resource
def get_client(api_key: str) -> genai.Client:
    return genai.Client(api_key=api_key)


def friendly_message(error: Exception) -> str:
    """어려운 오류를 쉬운 한국어 안내로 바꾼다 (원래 오류 내용은 보여주지 않는다)"""
    if isinstance(error, FriendlyError):
        return str(error)
    if isinstance(error, errors.APIError):
        code = error.code
        if code == 429:
            return "지금은 AI 사용 한도를 넘었어요. 잠시(1~2분) 뒤에 다시 눌러 주세요. 계속 안 되면 오늘 쓸 수 있는 양을 다 쓴 것일 수 있어요."
        if code in (401, 403):
            return "AI 열쇠(API 키)가 맞지 않거나 사용 권한이 없어요. .env 파일의 AI_API_KEY를 다시 확인해 주세요."
        if code == 404:
            return f"'{MODEL_NAME}'라는 AI 모델을 찾지 못했어요. .env 파일의 AI_MODEL 이름을 확인해 주세요."
        if code == 400:
            return "AI가 요청을 이해하지 못했어요. 사진이 너무 크거나 형식이 맞지 않을 수 있어요. 사진 없이 다시 해 보거나, 다른 사진으로 해 주세요."
        if code is not None and code >= 500:
            return "AI 서비스가 지금 바빠서 응답하지 못했어요. 잠시 뒤에 다시 눌러 주세요."
    return "AI 분석 중에 문제가 생겼어요. 인터넷 연결을 확인하고 잠시 뒤에 다시 눌러 주세요."


@st.cache_data(show_spinner=False, max_entries=100)
def analyze(work_text: str, image_bytes: bytes | None, image_mime: str | None, model_name: str) -> list[dict]:
    """같은 글·사진·모델로 다시 누르면 AI를 다시 부르지 않고 저장해 둔 결과를 쓴다.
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
            system_instruction=SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            response_json_schema=RESPONSE_SCHEMA,
            temperature=0.2,
        ),
    )

    try:
        data = json.loads(response.text or "")
        risks = data["risks"]
    except (ValueError, KeyError, TypeError):
        raise FriendlyError("AI가 결과를 표 모양으로 정리하지 못했어요. 한 번 더 눌러 주세요.")

    rows = []
    for item in risks:
        level = item.get("level", "")
        rows.append({
            "위험요인": item.get("hazard", "").strip(),
            "위험도": level if level in RISK_LEVELS else "중간",
            "개선대책": item.get("measure", "").strip(),
        })
    # 위험도 높은 것부터 보여준다
    rows.sort(key=lambda r: RISK_LEVELS.index(r["위험도"]))
    return rows


# ---------------- 화면 ----------------

st.title("AI 사업장 위험성평가 도우미")

# (필수) 작업 상황 입력칸
work_description = st.text_area(
    "작업 상황 (필수)",
    placeholder="예: 지게차로 원료 포대를 하역하고, 컨베이어에서 포장 작업을 합니다.",
)

# (선택) 사진 올리기 + 안내 문구
st.warning("얼굴이 나오거나 회사 내부 정보가 담긴 사진은 올리지 마세요.")
photo = st.file_uploader("작업장 사진 (선택)", type=["jpg", "jpeg", "png"])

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
                results = analyze(work_description.strip(), image_bytes, image_mime, MODEL_NAME)
        except Exception as e:  # 어떤 오류든 쉬운 안내로 바꿔서 보여준다
            st.info(friendly_message(e))
        else:
            st.subheader("위험성평가 결과")
            if photo:
                st.caption("사진에 보이는 것을 우선 근거로, 적어주신 글을 보조 설명으로 분석했어요.")
            else:
                st.caption("적어주신 글을 근거로 분석했어요.")
            if results:
                # 긴 글도 잘리지 않고 여러 줄로 다 보이는 표
                st.table(results, hide_index=True)
            else:
                st.info("AI가 뚜렷한 위험요인을 찾지 못했어요. 작업 내용을 조금 더 자세히 적어 주세요.")

# 맨 아래 안내 문구
st.divider()
st.caption("AI 결과는 참고용입니다. 최종 판단은 사업주와 안전 전문가의 확인이 필요합니다.")
