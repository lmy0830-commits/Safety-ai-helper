"""근로자 화면 (QR로 들어옴, 주소 끝 ?w=현장코드)

로그인 없이 오늘 TBM의 조심할 것을 보고 '확인했어요'를 누르고, 위험한 것을 이름 없이 제보한다.
평가 기록·조치 목록은 보이지 않는다.
시험 사이트(mn07095/safety-ai-streamlit)의 pages/12_근로자화면.py에서 가져왔다 (12/4, #113). 모양만 ui.inject_field()로.
오른쪽 위 국기를 누르면 화면 글자가 그 나라 말로 바뀐다 (12/5). 글자 번역은 pages/worker_text.py에 미리 넣어 두었다.
"""

from html import escape

import streamlit as st

import fieldapp as FA
import ui
from pages import worker_text as W

FLAG_CSS = (
    "<style>.st-key-w_flags{align-items:flex-end}"
    ".st-key-w_flags [data-testid='stButtonGroup']{justify-content:flex-end}"
    ".st-key-w_flags button{min-height:2rem;padding:0 0.4rem;font-size:1.15rem;line-height:1}</style>"
)


# 이미 고른 국기를 한 번 더 눌러 선택이 풀리면 한국어로 되돌린다
if not st.session_state.get("w_lang"):
    st.session_state["w_lang"] = "ko"
lang = st.session_state["w_lang"]
T = lambda key: W.t(lang, key)  # noqa: E731
st.set_page_config(page_title=T("page"), layout="centered")
ui.inject_field()  # 목록·제목 모양만
code = (st.query_params.get("w") or "").strip().upper()
site = FA.public_site(code)
day = FA.today()
tbm = (site["tbm"].get(day.isoformat()) or {}) if site else {}
done = {c for c in tbm.get("languages", []) if c in (tbm.get("translations") or {})}  # 관리자가 번역해 둔 언어

# 오른쪽 위 국기: 누르면 화면 글자가 그 나라 말로 바뀐다
st.html(FLAG_CSS)
with st.container(key="w_flags"):
    flags = W.ALWAYS + [c for c in W.EXTRA if c in done or c == lang]
    st.segmented_control("Language", flags, format_func=W.FLAGS.get, label_visibility="collapsed",
                         key="w_lang")

if not site:
    st.html(f'<h1 class="ra-h1">{escape(T("nf_title"))}</h1>')
    st.write(T("nf_body"))
    st.stop()

date_text = T("date").format(m=day.month, d=day.day)
st.html(f'<div class="ra-eyebrow">{escape(site.get("name") or T("our_site"))} · {escape(date_text)}</div>'
        f'<h1 class="ra-h1">{escape(T("h1"))}</h1>')

cautions = tbm.get("cautions") or []
if not cautions:
    st.info(T("no_tbm"))
else:
    if lang != "ko" and lang in done:
        texts = tbm["translations"][lang]["texts"]
    else:
        texts = cautions
        if lang != "ko":
            st.caption(T("ko_only"))
    if tbm.get("work"):
        st.caption(f"{T('work')}: {tbm['work']}")
    ui.rows([{"t": f"{i}. {t}"} for i, t in enumerate(texts, start=1)])
    if st.session_state.get("w_done") == day.isoformat():
        st.success(T("done"))
    elif st.button(T("confirm"), type="primary", width="stretch"):
        FA.worker_attend(code, day.isoformat())
        st.session_state["w_done"] = day.isoformat()
        st.rerun()

ui.band()
ui.section(T("sec"))
st.caption(T("cap") + ("" if T("cap").endswith("。") else " ") + T("own_lang"))
with st.form("w_report", clear_on_submit=True, border=False):
    where = st.text_input(T("where"), placeholder=T("where_ph"), max_chars=60)
    text = st.text_area(T("what"), placeholder=T("what_ph"), max_chars=500)
    photo = st.file_uploader(T("photo"), type=["jpg", "jpeg", "png", "webp"])
    sent = st.form_submit_button(T("send"), type="primary", width="stretch")
if sent:
    if not text.strip():
        st.warning(T("need"))
    elif FA.worker_report(code, text.strip(), where.strip(), FA.small_photo(photo.getvalue(), 720, 72) if photo else ""):
        st.success(T("thanks"))
