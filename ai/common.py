"""위험 평가와 체크리스트 생성이 함께 쓰는 AI 공통 부분.

- 모델 이름과 API 키 읽기 (.env)
- AI 호출과 결과(JSON) 읽기
- 오류 원인 나누기, 서버 기록(로그) 남기기와 키 가림, 쉬운 한국어 안내
"""

import json
import logging
import os
import re
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

# 저장소 맨 위 폴더 (app.py가 있는 곳)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# .env 파일에서 설정을 읽어온다 (키 값은 화면이나 기록에 절대 출력하지 않는다)
load_dotenv(PROJECT_ROOT / ".env")
DEFAULT_MODEL = "gemini-3.5-flash-lite"
MODEL_NAME = os.getenv("AI_MODEL") or DEFAULT_MODEL


def has_api_key() -> bool:
    return bool(os.getenv("AI_API_KEY"))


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
ERROR_BUSY = "AI 서버 바쁨"
ERROR_OTHER = "그 밖의 오류"


def classify_error(error: Exception, has_photo: bool = False) -> str:
    """오류를 5가지 원인 중 하나로 나눈다."""
    if not isinstance(error, errors.APIError):
        return ERROR_OTHER
    code = error.code
    status = (error.status or "").upper()
    text = f"{error.message or ''} {error.details or ''}".lower()

    if code == 429 or status == "RESOURCE_EXHAUSTED":
        return ERROR_QUOTA
    if code in RETRY_CODES or status in ("UNAVAILABLE", "INTERNAL", "DEADLINE_EXCEEDED"):
        return ERROR_BUSY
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


def log_error(error: Exception, category: str, has_photo: bool = False, task: str = "위험평가") -> None:
    """진짜 원인을 서버 기록에 남긴다. 키 값과 사용자가 적은 글은 남기지 않는다."""
    if isinstance(error, errors.APIError):
        detail = f"code={error.code} status={error.status} message={error.message}"
    else:
        detail = f"message={error}"
    logger.error(
        redact(
            f"AI 호출 실패 | 기능={task} | 원인={category} | 오류종류={type(error).__name__} | "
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
    if category == ERROR_BUSY:
        return "AI 서버(Google)에 지금 사용자가 많아서 잠깐 응답하지 못했어요. 1~2분 뒤에 다시 눌러 주세요."
    if category == ERROR_PHOTO:
        return "올린 사진을 AI가 읽지 못했어요. 다른 사진(JPG, PNG)으로 바꾸거나, 사진 없이 다시 해 보세요."
    return "AI 분석 중에 문제가 생겼어요. 잠시 뒤에 다시 눌러 주세요. 계속 안 되면 관리자에게 알려 주세요."


def handle_ai_error(error: Exception, task: str, has_photo: bool = False) -> str:
    """오류 원인을 나누고, 서버 기록에 남기고, 화면에 보여줄 쉬운 안내를 돌려준다."""
    category = classify_error(error, has_photo=has_photo)
    log_error(error, category, has_photo=has_photo, task=task)
    return friendly_message(error, category)


# ---------------- AI 호출 ----------------

# Google AI 서버가 잠깐 바쁠 때(503 등) 자동으로 다시 시도한다. 우리 앱 문제가 아니라 잠깐 생기는 오류다.
RETRY_CODES = (500, 503, 504)
RETRY_WAITS = (3, 8)  # 첫 실패 뒤 3초, 두 번째 실패 뒤 8초 기다렸다가 다시 (최대 3번 시도)


@st.cache_resource
def get_client(api_key: str) -> genai.Client:
    return genai.Client(api_key=api_key)


def call_ai_json(
    contents: list, system_instruction: str, response_schema: dict, model_name: str, task: str = "AI"
) -> dict:
    """AI를 한 번 부르고, 정해 둔 모양(JSON)으로 받은 결과를 돌려준다.
    부르기 전에 사용 횟수 제한(ai/limits.py)을 확인하고, 걸리면 쉬운 안내가 담긴 FriendlyError를 낸다.
    결과를 읽지 못하면 쉬운 안내가 담긴 FriendlyError를 낸다."""
    from ai.limits import LimitReached, check_and_count  # 서로 부르는 것을 피하려고 여기서 불러온다

    try:
        used = check_and_count()
    except LimitReached as e:
        logger.warning(f"AI 사용 제한 | 기능={task} | {e}")
        raise FriendlyError(str(e))
    # 실제 호출 횟수 기록 (1인당 몇 번 쓰는지 세기 위함, 사람 정보·입력 글은 남기지 않음)
    logger.info(f"AI 호출 | 기능={task} | 이 사람 오늘 {used['me']}번 | 앱 전체 오늘 {used['total']}번 | 최근 1분 {used['minute']}번")
    client = get_client(os.getenv("AI_API_KEY"))
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        response_mime_type="application/json",
        response_json_schema=response_schema,
        temperature=0.2,
    )
    for attempt in range(len(RETRY_WAITS) + 1):
        try:
            response = client.models.generate_content(model=model_name, contents=contents, config=config)
            break
        except errors.ServerError as e:
            if e.code not in RETRY_CODES or attempt == len(RETRY_WAITS):
                raise  # 다시 해도 안 되면 원래 오류로 (화면에는 쉬운 안내)
            wait = RETRY_WAITS[attempt]
            logger.warning(f"AI 서버 바쁨, {wait}초 뒤 다시 시도 | 기능={task} | code={e.code} | {attempt + 1}번째 실패")
            time.sleep(wait)
    try:
        data = json.loads(response.text or "")
    except (ValueError, TypeError):
        raise FriendlyError("AI가 결과를 표 모양으로 정리하지 못했어요. 한 번 더 눌러 주세요.")
    if not isinstance(data, dict):
        raise FriendlyError("AI가 결과를 표 모양으로 정리하지 못했어요. 한 번 더 눌러 주세요.")
    return data
