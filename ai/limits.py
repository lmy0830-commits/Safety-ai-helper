"""AI 사용 횟수 보호 (② AI·배포)

무료 AI 한도는 모든 사용자가 함께 쓴다: 하루 약 500번, 1분에 15번 (모델 gemini-3.5-flash-lite 기준).
11/30 공개 때 한꺼번에 몰려도 앱이 막히지 않게, 진짜 한도에 닿기 전에 앱이 먼저 멈추고 쉬운 안내를 보여준다.

- 한 사람(같은 브라우저 창)당 하루 PER_PERSON번
- 앱 전체 1분에 PER_MINUTE번
- 앱 전체 하루 PER_DAY번
하루는 AI 한도가 다시 채워지는 시각(미국 태평양 시간 자정 = 한국 오후 5시, 4~10월은 오후 4시)에 바뀐다.

※ 횟수는 앱이 켜져 있는 동안 서버 메모리에만 센다. 앱이 다시 시작되면 0부터 센다.
※ 같은 입력으로 다시 누르면 저장해 둔 결과를 쓰므로(st.cache_data) 횟수가 늘지 않는다.
"""

import threading
import time
import uuid
from collections import deque
from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st

PER_PERSON = 30  # 한 사람 하루 (12/5: 1~6단계+조치·TBM까지 하면 10번을 넘어서 30번으로. 앱 전체 하루 한도는 그대로)
PER_MINUTE = 12  # 앱 전체 1분 (진짜 한도 15번보다 조금 적게)
PER_DAY = 450    # 앱 전체 하루 (진짜 한도 500번보다 조금 적게, 발표·테스트 여유)

QUOTA_TZ = ZoneInfo("America/Los_Angeles")  # AI 한도가 바뀌는 기준 시간대


class LimitReached(Exception):
    """횟수 제한에 걸림. 화면에 그대로 보여줘도 되는 안내 문구를 담는다."""


def quota_day() -> str:
    """AI 한도 기준 '오늘' (한국 시간 오후 5시/4시에 바뀜)"""
    return datetime.now(QUOTA_TZ).date().isoformat()


@st.cache_resource
def _counter() -> dict:
    """앱 전체가 함께 쓰는 횟수 기록 (모든 사용자 공통)"""
    return {"lock": threading.Lock(), "day": quota_day(), "total": 0, "people": {}, "recent": deque()}


def person_key() -> str:
    """한 사람을 구분하는 값: 이 브라우저 창 번호.
    인터넷 주소(IP)는 쓰지 않는다. 배포 서버에서 여러 사람이 같은 주소로 보이면 모두가 한꺼번에 막힐 수 있어서다.
    (새로고침하면 새 번호가 되지만, 진짜 한도는 앱 전체 1분·하루 제한이 지킨다)"""
    if "_사용자번호" not in st.session_state:
        st.session_state["_사용자번호"] = uuid.uuid4().hex
    return f"session:{st.session_state['_사용자번호']}"


def _reset_if_new_day(c: dict) -> None:
    today = quota_day()
    if c["day"] != today:
        c.update(day=today, total=0, people={})


def check_and_count() -> dict:
    """AI를 부르기 직전에 부른다. 제한에 걸리면 LimitReached, 아니면 1번 세고 현재 횟수를 돌려준다."""
    c = _counter()
    me = person_key()
    now = time.time()
    with c["lock"]:
        _reset_if_new_day(c)
        while c["recent"] and now - c["recent"][0] > 60:
            c["recent"].popleft()
        used_me = c["people"].get(me, 0)
        if c["total"] >= PER_DAY:
            raise LimitReached(
                "오늘 앱 전체의 AI 사용량을 다 썼어요. 한국 시간 오후 5시(4~10월은 오후 4시) 이후에 다시 채워져요. "
                "그동안은 '예시로 체험하기'로 결과 화면을 볼 수 있어요."
            )
        if used_me >= PER_PERSON:
            raise LimitReached(
                f"한 사람이 하루에 AI를 쓸 수 있는 횟수({PER_PERSON}번)를 다 썼어요. "
                "여러 사람이 함께 쓰는 무료 AI라 나눠 쓰고 있어요. 오후 5시 이후에 다시 해 주시거나, "
                "'예시로 체험하기'로 결과 화면을 볼 수 있어요."
            )
        if len(c["recent"]) >= PER_MINUTE:
            raise LimitReached("지금 사용하는 사람이 많아요. 1분쯤 뒤에 다시 눌러 주세요.")
        c["recent"].append(now)
        c["people"][me] = used_me + 1
        c["total"] += 1
        return {"me": used_me + 1, "total": c["total"], "minute": len(c["recent"])}


def remaining_for_me() -> int:
    """이 사람이 오늘 더 쓸 수 있는 횟수 (화면 안내용)"""
    c = _counter()
    with c["lock"]:
        _reset_if_new_day(c)
        left_me = PER_PERSON - c["people"].get(person_key(), 0)
        left_all = PER_DAY - c["total"]
    return max(0, min(left_me, left_all))
