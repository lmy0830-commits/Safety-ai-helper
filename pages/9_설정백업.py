"""설정 · 백업 (평가 뒤 현장 관리, #113)

기록이 어디에 있는지, 다른 기기로 옮기는 백업 파일, 처음부터 다시.
시험 사이트(mn07095/safety-ai-streamlit)의 pages/11_설정.py에서 가져왔다.
사업장 이름 칸은 근로자 제보 · QR 화면(pages/10_근로자제보.py)에 두었다 (12/4).
"""

import copy
import json

import streamlit as st

import fieldapp as FA
import reset
import ui

st.set_page_config(page_title="설정 · 백업", layout="centered")
ui.inject_field()  # 목록·제목 모양만 (사이트 전체 디자인은 그대로)
FA.wait_until_ready()
data = FA.app()

st.html('<div class="ra-eyebrow">평가 뒤 현장 관리</div><h1 class="ra-h1">설정 · 백업</h1>')

ui.section("판정 기준")
judged = bool((st.session_state.get("위험평가") or {}).get("위험요인") or st.session_state.get("위험평가_원본"))
strict = st.toggle("엄격하게 판정하기", value=FA.strict_on(), disabled=judged)
if strict != FA.strict_on():
    data["strict"] = strict  # 이 브라우저에 저장된다
st.caption("독성·화학물질, 고압가스, 위험한 기계처럼 사고가 나면 크게 다치는 것을 다루는 사업장이면 켜 주세요. "
           "켜면 5단계에서 같은 상태라도 위험성을 더 높게 판정하고, 엑셀 보고서에도 엄격 기준으로 적혀요.")
if judged:
    st.caption("하던 평가가 5단계까지 와 있어서 지금은 바꿀 수 없어요. 평가를 마치거나 아래에서 하던 평가를 지운 뒤에 바꿔 주세요.")

ui.band()
ui.section("기록은 어디에 있나요")
st.markdown(
    "- 평가 기록·조치·TBM 일지는 **이 브라우저 안에만** 저장돼요. 서버에 남지 않아서 다른 사람에게 보이지 않아요.\n"
    "- 다른 컴퓨터·휴대폰에서는 보이지 않아요. 옮기려면 아래 백업 파일을 쓰세요.\n"
    "- AI를 쓸 때만 사진·글이 AI(Gemini)로 보내져 결과를 받아요."
)

ui.band()
ui.section("백업")
backup = json.dumps({k: v for k, v in data.items() if k != "siteToken"}, ensure_ascii=False, default=str, indent=1)
st.download_button("백업 파일 받기", backup.encode("utf-8"), file_name=f"AHCHA_현장기록_백업_{FA.today().isoformat()}.json",
                   mime="application/json", width="stretch", on_click="ignore", icon=":material/download:")
st.caption(f"평가 기록 {len(data['records'])}개 · 조치 {len(data['actions'])}개 · TBM {len(data['tbm'])}개가 들어가요.")
up = st.file_uploader("백업 파일 불러오기", type=["json"], help="지금 이 브라우저의 기록을 백업 파일 내용으로 바꿔요.")
st.caption("백업 파일에는 평가를 마친 기록·조치·TBM 일지가 들어가요. 작성 중이던 1~6단계 입력 칸은 들어가지 않아요. "
           "'모두 지우기'를 눌러도 이미 받아 둔 백업 파일은 그대로 남아요.")
if up and st.button("이 백업으로 바꾸기", width="stretch"):
    try:
        loaded = json.loads(up.getvalue().decode("utf-8"))
        fresh = FA.empty()
        fresh.update({k: v for k, v in loaded.items() if k in fresh and k not in ("siteCode", "siteToken")})
        st.session_state["_app"] = fresh
        # 12/4 테스트: 백업에는 평가 기록·조치·TBM만 있어 1단계가 비어 보였다 → 마지막 평가의 사업장 정보를 채워 둔다
        recs = fresh.get("records") or []
        if not st.session_state.get("사업장") and recs and recs[0].get("site"):
            st.session_state["사업장"] = copy.deepcopy(recs[0]["site"])
        st.session_state["_toast"] = "백업을 불러왔어요. 평가 기록·조치·TBM과 마지막 사업장 정보가 돌아왔어요. 근로자 QR은 '근로자 제보 · QR'에서 새로 만들어 주세요"
        st.rerun()
    except (ValueError, AttributeError):
        st.warning("백업 파일을 읽지 못했어요. 이 앱에서 받은 백업 파일인지 확인해 주세요.")

ui.band()
ui.section("처음부터 다시")
reset.body()
