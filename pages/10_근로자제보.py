"""근로자 제보 · QR (평가 뒤 현장 앱)

현장 코드를 만들면 QR이 생긴다. 근로자는 QR로 들어와 오늘 TBM의 조심할 것을 보고, 위험한 것을 이름 없이 제보한다.
제보는 여기서 보고 '조치로 넣기'를 누르면 조치 관리에 들어간다.
현장 코드로 함께 보는 내용(오늘 TBM·제보·확인 수)만 서버 메모리에 있고, 앱이 다시 시작되면 지워진다.
시험 사이트(mn07095/safety-ai-streamlit)의 pages/9_근로자제보.py에서 가져왔다 (12/4, #113).
바꾼 점: 화면 모양은 ui.inject_field()만, 사업장 이름 칸을 이 화면에 둠, 맨 위에 시연·체험용 안내.
외국어로 온 제보는 '한국어로 번역'을 누르면 AI가 한국어로 옮겨 준다 (12/5). 조치로 넣을 때도 한국어 글이 들어간다.
"""

import importlib
import io
import uuid
from datetime import timedelta
from urllib.parse import urlsplit

import segno
import streamlit as st

import fieldai as AI
import fieldapp as FA
import ui

if not hasattr(AI, "to_korean"):  # 배포 서버가 예전 fieldai.py를 기억하고 있으면 새로 읽는다 (#123과 같은 이유)
    AI = importlib.reload(AI)

st.set_page_config(page_title="근로자 제보 · QR", layout="centered")
ui.inject_field()  # 목록·제목 모양만 (사이트 전체 디자인은 그대로)
FA.wait_until_ready()
data = FA.app()

st.html('<div class="ra-eyebrow">평가 뒤 현장 관리</div><h1 class="ra-h1">근로자 제보 · QR</h1>')
st.write("근로자는 QR을 찍어 오늘 조심할 것을 보고, 위험한 것을 이름 없이 알려줄 수 있어요. 로그인이나 앱 설치는 필요 없어요.")
st.caption("받은 제보는 서버에 임시로 보관되고 앱이 다시 시작되면 지워져요. 중요한 제보는 바로 조치 목록에 넣어 주세요.")

# 사업장 이름: 근로자 화면 맨 위에 보인다 (시험 사이트에서는 설정 화면에 있던 칸)
name = st.text_input("사업장 이름", value=data.get("siteName", ""), max_chars=30, placeholder="예: 3층 외벽 도장 현장",
                     help="근로자 화면 맨 위에 보여요. 회사 내부 정보는 적지 마세요.")
if name.strip() != data.get("siteName", ""):
    data["siteName"] = name.strip()
    shared = FA._my_site()  # 이미 만든 현장 코드가 있으면 근로자 화면 이름도 바로 바꾼다
    if shared is not None:
        shared["name"] = data["siteName"]

if not data["siteCode"]:
    st.info("현장 코드를 만들면 QR이 생겨요. 근로자 화면에는 사업장 이름과 오늘 TBM의 조심할 것만 보여요. "
            "평가 기록·조치 목록은 보이지 않아요.")
    if st.button("현장 코드 만들기", type="primary", width="stretch"):
        FA.ensure_site()
        today = FA.today().isoformat()
        if today in data["tbm"]:
            FA.push_tbm(today, data["tbm"][today])
        st.rerun()
    st.stop()

code = FA.ensure_site()
parts = urlsplit(st.context.url or "")
base = f"{parts.scheme}://{parts.netloc}" if parts.netloc else ""
# 12/6: embed=true를 붙이면 휴대폰에서 Streamlit의 Fork·GitHub·왕관 버튼이 안 보인다 (입력 칸을 가리던 것)
link = f"{base}/?w={code}&embed=true"

ui.section("QR", f"현장 코드 {code}")
qr = segno.make(link, error="m")
buf = io.BytesIO()
qr.save(buf, kind="png", scale=10, border=2)
left, right = st.columns([1, 1.4], vertical_alignment="center")
left.image(buf.getvalue(), width=200)
with right:
    st.markdown(f"**휴대폰 카메라로 찍으면 근로자 화면이 열려요.**  \n<small>{link}</small>", unsafe_allow_html=True)
    st.download_button("QR 그림 받기 (인쇄용)", buf.getvalue(), file_name=f"현장QR_{code}.png", mime="image/png",
                       width="stretch", on_click="ignore")
    st.caption("휴게실·출입구에 붙여 두세요.")

today = FA.today().isoformat()
if today not in data["tbm"]:
    st.page_link("pages/8_TBM.py", label="오늘 TBM을 쓰면 근로자 화면에 조심할 것이 보여요", icon=":material/groups:")



def is_foreign(text: str) -> bool:
    """글자 대부분이 한글이 아니면 외국어 제보로 본다"""
    letters = [c for c in text if c.isalpha()]
    hangul = sum("가" <= c <= "힣" for c in letters)
    return bool(letters) and hangul / len(letters) < 0.3


ui.band()
reports = FA.my_reports()
new = [r for r in reports if r["status"] == "새것"]
ui.section("받은 제보", f"새 제보 {len(new)}개 · 전체 {len(reports)}개")
if not reports:
    st.caption("아직 받은 제보가 없어요.")

for r in reports:
    when = r["at"][5:16].replace("T", " ")
    ko = r.get("ko")  # 한국어로 번역해 둔 것 {"text", "where"}
    text, where = (ko["text"], ko["where"]) if ko else (r["text"], r["where"])
    label = ("🔵 " if r["status"] == "새것" else "") + f"{where or '위치 없음'} · {text[:40]}  ·  {when}"
    with st.expander(label, expanded=r["status"] == "새것"):
        if ko:
            st.markdown(ko["text"])
            st.caption(f"원문: {r['where']} · {r['text']}" if r["where"] else f"원문: {r['text']}")
        else:
            st.markdown(r["text"])
            if is_foreign(r["text"] + r["where"]):
                if st.button("한국어로 번역", icon=":material/translate:", key=f"tr_{r['id']}",
                             help="AI가 번역해요. AI 하루 사용 횟수를 1번 써요. 번역은 참고용이에요."):
                    try:
                        with st.spinner("번역하는 중이에요…"):
                            out = AI.to_korean([r["text"], r["where"]])
                        r["ko"] = {"text": out[0].strip() or r["text"], "where": out[1].strip()}
                        st.rerun()
                    except AI.AiProblem as e:
                        st.warning(str(e))
        if r.get("photo"):
            st.image(r["photo"], width=240)
        st.caption(f"상태: {r['status']}")
        if r["status"] == "새것":
            level = st.segmented_control("위험 정도", ["상", "중", "하"], default="중", key=f"lv_{r['id']}",
                                         format_func={"상": "높음", "중": "중간", "하": "낮음"}.get)
            measure = st.text_input("대책", key=f"ms_{r['id']}", placeholder="예: 바닥 기름 닦고 미끄럼 방지 매트 깔기")
            a, b = st.columns(2)
            if a.button("조치로 넣기", type="primary", width="stretch", key=f"to_{r['id']}"):
                due = FA.today() + timedelta(days=FA.DUE_DAYS.get(level or "중", 7))
                data["actions"].append({
                    "id": uuid.uuid4().hex[:10], "record": "", "no": None, "task": "근로자 제보", "type": "",
                    "hazard": f"{where} {text}".strip(), "measure": measure.strip(), "now": "",
                    "risk": level or "중", "owner": "", "due": due.isoformat(), "status": "todo", "note": "",
                    "photo": "", "aiCheck": None, "doneAt": "", "beforePhoto": r.get("photo", ""),
                })
                r["status"] = "조치로"
                st.session_state["_toast"] = "조치 목록에 넣었어요"
                st.rerun()
            if b.button("보관", width="stretch", key=f"ar_{r['id']}"):
                r["status"] = "보관"
                st.rerun()

st.html('<p class="ra-foot">제보·오늘 TBM·확인 수는 근로자와 함께 봐야 해서 서버 메모리에 잠깐 있어요. '
        '무료 서버라 앱이 다시 시작되면 지워지니, 중요한 제보는 바로 조치로 넣어 주세요. '
        '조치로 넣은 것은 이 브라우저의 조치 목록에 남아요.</p>')
