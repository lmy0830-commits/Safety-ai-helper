"""작업 저장 (③ 화면) — 새로고침하거나 창을 닫았다 열어도 입력한 내용이 남게 한다.

두 가지 방법을 같이 쓴다.
    1. 자동 저장: 화면이 바뀔 때마다 지금까지 입력한 내용을 이 기기 브라우저 안(localStorage)에 넣어 둔다.
       다음에 같은 기기·같은 브라우저로 열면 알아서 불러온다. 서버에는 아무것도 남지 않는다.
       브라우저 저장 공간이 작아서(약 5MB) 5단계 사진은 넣지 않는다.
    2. 작업 파일: 왼쪽 메뉴의 "작업 파일 받기"로 사진까지 모두 담은 파일 하나를 받고,
       나중에 "작업 파일 불러오기"로 올리면 이어서 할 수 있다. 다른 기기로 옮길 때도 쓴다.

쓰는 곳: app.py에서 메뉴를 그리기 전에 restore(), save("before"), sidebar()를, 화면을 그린 뒤에 save("after")를 부른다.

저장하는 칸은 아래 SAVED_KEYS에 적힌 것만이다. 다른 단계에서 새로 남겨야 할 칸이 생기면 여기에 한 줄 넣는다.
(화면을 그리기 위한 임시 칸이나 AI 사용 횟수 칸은 넣지 않는다)

이 파일은 메뉴에 나오는 화면이 아니라서 app.py의 PAGES에는 넣지 않는다.
"""

from __future__ import annotations

import base64
import datetime as dt
import json
from zoneinfo import ZoneInfo

import streamlit as st

from ai.common import logger

STORAGE_KEY = "safety-ai-helper.작업"  # 브라우저 저장 공간에서 쓰는 이름
FILE_KIND = "safety-ai-helper 작업 파일"
VERSION = 1

# 저장해서 다음에 불러올 칸 (단계 순서)
SAVED_KEYS = [
    # 1단계
    "사업장", "청취", "업종_입력", "업종_입력_기준", "작업_입력", "작업_입력_기준",
    # 3·4단계 (점검 결과와 메모는 "체크리스트" 각 항목의 "결과", "메모" 칸에 들어 있다)
    "체크리스트", "체크리스트_원본", "체크리스트_사업장", "체크리스트_예시",
    # 5단계
    "위험평가", "위험평가_원본", "위험평가_예시", "위험평가_사진", "현장확인_답", "위험평가_고친값",
    "구역목록", "구역_다음번호",
]
PHOTO_KEY = "위험평가_사진"  # 브라우저 자동 저장에서는 뺀다 (작업 파일에만)

# 이 파일이 쓰는 칸 이름 (화면에는 안 보임)
LOADED = "_저장_불러옴"  # 처음 열 때 브라우저에서 불러오기를 마쳤는지
SAVED_AT = "_저장_시각"  # 마지막으로 브라우저에 넣은 시각
NOTICE = "_저장_알림"  # 불러오기 결과 안내 한 줄
CLEAR = "_저장_지우기"  # 이번에 브라우저 저장을 지울지
CONFIRM_CLEAR = "_저장_지우기_확인"  # "처음부터 새로 하기"를 한 번 눌렀는지
UPLOAD_NO = "_저장_파일칸_번호"  # 파일을 불러온 뒤 올리기 칸을 비우려고 바꾸는 번호
ERROR = "_저장_오류"

KST = ZoneInfo("Asia/Seoul")

# ---------------- 브라우저와 주고받는 작은 부품 ----------------
# 화면에는 아무것도 그리지 않는다. Python이 준 글을 브라우저 저장 공간에 넣거나, 저장된 글을 꺼내 돌려준다.
_JS = """
export default function (component) {
  const { data, setTriggerValue } = component;
  if (!data) return;
  let box;
  try { box = window.localStorage; } catch (e) { box = null; }
  if (data.mode === "load") {
    let text = "";
    try { text = (box && box.getItem(data.key)) || ""; } catch (e) { text = ""; }
    setTriggerValue("loaded", text);
    return;
  }
  if (!box) return;
  try {
    if (data.mode === "clear") {
      box.removeItem(data.key);
      window.__safetySaved = null;
    } else if (data.mode === "save" && data.text && window.__safetySaved !== data.text) {
      box.setItem(data.key, data.text);
      window.__safetySaved = data.text;
    }
  } catch (e) {
    setTriggerValue("failed", String(e && e.name || e));
  }
}
"""
_browser = st.components.v2.component("safety_autosave", js=_JS)


# ---------------- 저장할 수 있는 글로 바꾸기 / 되돌리기 ----------------
# 사진(bytes), 날짜(면담일), 숫자 이름표가 붙은 칸(5단계 현장 확인 답 등)도 그대로 되돌릴 수 있게 표시를 붙인다.
def _pack(value):
    if isinstance(value, bytes):
        return {"__사진": base64.b64encode(value).decode("ascii")}
    if isinstance(value, dt.datetime):
        return {"__시각": value.isoformat()}
    if isinstance(value, dt.date):
        return {"__날짜": value.isoformat()}
    if isinstance(value, dict):
        if all(isinstance(k, str) for k in value):
            return {k: _pack(v) for k, v in value.items()}
        return {"__표": [[_pack(k), _pack(v)] for k, v in value.items()]}
    if isinstance(value, (list, tuple)):
        return [_pack(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"저장할 수 없는 값: {type(value).__name__}")


def _unpack(value):
    if isinstance(value, list):
        return [_unpack(v) for v in value]
    if isinstance(value, dict):
        if len(value) == 1:
            (tag, inner), = value.items()
            if tag == "__사진":
                return base64.b64decode(inner)
            if tag == "__시각":
                return dt.datetime.fromisoformat(inner)
            if tag == "__날짜":
                return dt.date.fromisoformat(inner)
            if tag == "__표":
                return {_unpack(k): _unpack(v) for k, v in inner}
        return {k: _unpack(v) for k, v in value.items()}
    return value


def _snapshot(with_photos: bool) -> dict:
    """지금 입력한 내용 중 SAVED_KEYS 칸만 골라 저장할 수 있는 모양으로 만든다."""
    state = {}
    for key in SAVED_KEYS:
        if key not in st.session_state:
            continue
        value = st.session_state[key]
        if not with_photos:
            if key == PHOTO_KEY:
                continue
            if key == "구역목록" and isinstance(value, list):
                value = [{**z, "사진": []} if isinstance(z, dict) else z for z in value]
        try:
            state[key] = _pack(value)
        except TypeError as e:  # 모르는 모양의 값이 생겨도 나머지는 저장되게
            logger.warning("작업 저장: %s 칸을 건너뜀 (%s)", key, e)
    return state


def _has_work(state: dict) -> bool:
    return any(state.get(k) for k in ("사업장", "청취", "체크리스트", "위험평가"))


def _to_text(state: dict) -> str:
    saved_at = dt.datetime.now(KST).isoformat(timespec="seconds")
    return json.dumps({"종류": FILE_KIND, "버전": VERSION, "저장시각": saved_at, "내용": state}, ensure_ascii=False)


def _apply(text: str, clear_first: bool) -> str | None:
    """저장해 둔 글을 읽어 입력 내용으로 되돌린다. 저장 시각을 돌려준다.

    clear_first: 파일을 불러올 때는 지금 내용을 먼저 모두 지운다 (저장 파일에 없는 칸이 남지 않게).
    처음 열 때 브라우저에서 불러올 때는 지우지 않고 덮어쓴다. 브라우저가 답하기 전 첫 화면에서
    빈 칸(예: 청취 = [])이 먼저 만들어지기 때문에, 있는 칸도 저장해 둔 값으로 바꿔야 한다."""
    payload = json.loads(text)
    if payload.get("종류") != FILE_KIND or payload.get("버전") != VERSION:
        raise ValueError("우리 앱의 작업 파일이 아니에요")
    restored = {k: _unpack(v) for k, v in payload.get("내용", {}).items() if k in SAVED_KEYS}
    if clear_first:
        _forget_work()
    st.session_state.update(restored)
    return payload.get("저장시각")


def _forget_work() -> None:
    """입력한 내용과 화면 칸 기억을 모두 지운다 (처음부터 새로 하기, 파일 불러오기 전에)."""
    for key in list(st.session_state.keys()):
        if key in SAVED_KEYS or key.startswith(("점검_", "현장확인_", "위험평가_", "편집_", "작업버튼_")):
            del st.session_state[key]


def _when(saved_at: str | None) -> str:
    try:
        return dt.datetime.fromisoformat(saved_at).astimezone(KST).strftime("%m/%d %H:%M")
    except (TypeError, ValueError):
        return ""


# ---------------- app.py에서 부르는 것 ----------------
def restore() -> None:
    """처음 열 때 한 번, 이 기기 브라우저에 저장해 둔 내용을 불러온다. 메뉴를 그리기 전에 부른다."""
    if st.session_state.get(LOADED):
        return
    with st.sidebar:
        result = _browser(key="autosave_load", data={"mode": "load", "key": STORAGE_KEY},
                          on_loaded_change=lambda: None)
    text = result.loaded
    if text is None:  # 브라우저가 아직 답하지 않음 (곧 다시 실행된다)
        return
    st.session_state[LOADED] = True
    if not text:
        return
    try:
        saved_at = _apply(text, clear_first=False)
        st.session_state[NOTICE] = f"지난번 작업을 불러왔어요 ({_when(saved_at)} 저장)."
    except Exception as e:  # 예전 모양이거나 깨진 저장은 무시하고 새로 시작
        logger.warning("작업 저장: 브라우저 저장을 불러오지 못함 (%s)", e)


def save(where: str) -> None:
    """지금 내용을 브라우저에 넣는다. 처음 불러오기를 마치기 전에는 넣지 않는다 (빈 화면이 저장된 내용을 덮어쓰지 않게).

    app.py에서 두 번 부른다: 화면을 그리기 전("before")과 그린 뒤("after").
    화면이 st.stop()으로 멈추면 그 뒤의 코드는 실행되지 않아서, 앞에서 한 번 더 저장해 둔다.
    (앞에서 저장하는 것은 바로 전 화면까지의 내용이고, 뒤에서 저장하는 것은 이번 화면에서 바뀐 것까지다)"""
    if not st.session_state.get(LOADED):
        return
    if st.session_state.pop(CLEAR, False):
        data = {"mode": "clear", "key": STORAGE_KEY}
    else:
        state = _snapshot(with_photos=False)
        if not _has_work(state):
            return
        text = _to_text(state)
        data = {"mode": "save", "key": STORAGE_KEY, "text": text}
        st.session_state[SAVED_AT] = dt.datetime.now(KST).strftime("%H:%M")
    with st.sidebar:
        result = _browser(key=f"autosave_save_{where}", data=data, on_failed_change=lambda: None)
    if result.failed:
        st.session_state[ERROR] = result.failed


def _load_file(uploader_key: str) -> None:
    file = st.session_state.get(uploader_key)
    if file is None:
        return
    try:
        saved_at = _apply(file.getvalue().decode("utf-8"), clear_first=True)
        st.session_state[NOTICE] = f"작업 파일을 불러왔어요 ({_when(saved_at)} 저장한 파일)."
    except Exception as e:
        logger.warning("작업 저장: 파일을 불러오지 못함 (%s)", e)
        st.session_state[NOTICE] = "이 파일은 불러올 수 없어요. '작업 파일 받기'로 받은 파일인지 확인해 주세요."
    st.session_state[UPLOAD_NO] = st.session_state.get(UPLOAD_NO, 0) + 1  # 올리기 칸 비우기


def _start_over() -> None:
    _forget_work()
    st.session_state[CLEAR] = True
    st.session_state.pop(CONFIRM_CLEAR, None)
    st.session_state[NOTICE] = "이 기기에 저장된 내용을 지웠어요. 처음부터 시작해 주세요."


def _note(text: str) -> None:
    """왼쪽 메뉴의 작은 회색 안내 (app.py가 메뉴의 caption을 한 줄로 고정해 두어서, 줄이 바뀌는 글로 따로 쓴다)"""
    st.markdown(f"<div style='font-size:0.8rem;opacity:0.7;line-height:1.4'>{text}</div>", unsafe_allow_html=True)


def sidebar() -> None:
    """왼쪽 메뉴 아래 '작업 저장' 칸: 자동 저장 안내, 작업 파일 받기·불러오기, 처음부터 새로 하기."""
    # 브라우저와 주고받는 부품은 화면에 보일 것이 없어서 자리를 차지하지 않게 숨긴다
    st.html("<style>[class*='st-key-autosave_'] { display: none; }</style>")
    notice = st.session_state.pop(NOTICE, None)
    if notice:
        st.toast(notice)
    with st.sidebar:
        st.divider()
        st.markdown("**작업 저장**")
        state = _snapshot(with_photos=False)
        if st.session_state.get(ERROR):
            _note("이 브라우저에는 자동 저장이 안 돼요. 아래 '작업 파일 받기'로 저장해 주세요.")
        elif _has_work(state) and st.session_state.get(SAVED_AT):
            _note(f"이 기기에 자동 저장했어요 ({st.session_state[SAVED_AT]}). 사진은 작업 파일에만 들어가요.")
        else:
            _note("입력하면 이 기기에 자동으로 저장돼요. 서버에는 남지 않아요.")

        # 파일은 누를 때 만든다 (사진이 많으면 커서, 화면이 바뀔 때마다 만들지 않게)
        full = {k: st.session_state[k] for k in SAVED_KEYS if k in st.session_state}

        def build_file() -> bytes:
            packed = {}
            for k, v in full.items():
                try:
                    packed[k] = _pack(v)
                except TypeError:
                    pass
            return _to_text(packed).encode("utf-8")

        today = dt.datetime.now(KST).strftime("%Y-%m-%d_%H%M")
        st.download_button(
            "작업 파일 받기", data=build_file, file_name=f"위험성평가_작업_{today}.json",
            mime="application/json", width="stretch", disabled=not _has_work(state), on_click="ignore",
            help="사진까지 모두 담긴 파일이에요. 다른 기기에서 이어 하거나, 따로 보관할 때 써요.",
        )
        uploader_key = f"_저장_파일_{st.session_state.get(UPLOAD_NO, 0)}"
        st.file_uploader(
            "작업 파일 불러오기", type=["json"], key=uploader_key,
            on_change=_load_file, args=(uploader_key,),
            help="받아 둔 작업 파일을 올리면 그때 상태로 돌아가요. 지금 입력한 내용은 바뀌어요.",
        )

        if not _has_work(state):
            return
        if not st.session_state.get(CONFIRM_CLEAR):
            if st.button("처음부터 새로 하기", width="stretch"):
                st.session_state[CONFIRM_CLEAR] = True
                st.rerun()
        else:
            st.warning("입력한 내용과 이 기기에 저장된 내용이 모두 지워져요. 필요하면 먼저 작업 파일을 받아 두세요.")
            left, right = st.columns(2)
            left.button("지우기", type="primary", width="stretch", on_click=_start_over)
            if right.button("그만두기", width="stretch"):
                st.session_state.pop(CONFIRM_CLEAR, None)
                st.rerun()
