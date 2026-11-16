"""3단계: 체크리스트 만들기 화면 (② AI)

1단계에서 저장한 st.session_state["사업장"]을 꺼내 AI 체크리스트를 만들고,
결과를 st.session_state["체크리스트"]에 담아 4단계 점검 화면(③ 화면)이 꺼내 쓰게 한다.
형식은 기능설계메모 v2의 데이터 약속을 따른다:
    [{"번호": 1, "항목": "...", "근거": "산업안전보건기준에 관한 규칙 제42조(추락의 방지)", "출처": "AI생성", "결과": "", "메모": ""}, ...]
근거는 설정/법령.json에 있는 조항에서만 고른다(맞는 조항이 없으면 빈칸).
"""

import streamlit as st

from ai.checklist import generate_checklist
from ai.common import handle_ai_error, has_api_key

st.set_page_config(page_title="3단계 체크리스트 만들기", layout="centered")
st.title("3 / 6 · 체크리스트 만들기")
st.progress(3 / 6)

site = st.session_state.get("사업장")

# 1단계를 아직 안 했으면 먼저 하게 안내한다
if not site:
    st.info("먼저 1단계에서 사업장 정보를 입력해 주세요.")
    st.page_link("pages/1_사업장정보.py", label="1단계 사업장 정보로 가기", icon="➡️")
    st.stop()

# 입력한 사업장 정보를 한눈에 보여준다
st.write("입력한 사업장 정보로 AI가 점검 체크리스트를 만들어요.")
st.markdown(
    f"- **업종**: {site['업종']}\n"
    f"- **근로자 수**: {site['근로자수']}명\n"
    f"- **주요 작업**: {', '.join(site['주요작업'])}"
)
st.page_link("pages/1_사업장정보.py", label="사업장 정보 고치기", icon="✏️")

# 사업장 정보가 바뀌면 예전 체크리스트는 맞지 않으므로 지운다
if st.session_state.get("체크리스트_사업장") != site:
    st.session_state.pop("체크리스트", None)

st.divider()
if st.button("체크리스트 만들기", type="primary", width="stretch"):
    if not has_api_key():
        st.warning("AI 열쇠(API 키)가 설정되어 있지 않아요. 관리자에게 알려 주세요.")
    else:
        try:
            with st.spinner("AI가 체크리스트를 만들고 있어요..."):
                checklist = generate_checklist(site["업종"], site["근로자수"], site["주요작업"])
        except Exception as e:  # 위험 평가와 같은 방식으로 원인 기록 + 쉬운 안내
            st.info(handle_ai_error(e, task="체크리스트"))
        else:
            st.session_state["체크리스트"] = checklist
            st.session_state["체크리스트_사업장"] = dict(site)

checklist = st.session_state.get("체크리스트")
if checklist:
    st.subheader("점검 체크리스트")
    filled = sum(1 for row in checklist if row.get("근거"))
    st.caption(
        f"항목 {len(checklist)}개 · 근거가 붙은 항목 {filled}개. "
        "근거는 2단계 법령 표에 있는 조항에서만 골라요. 맞는 조항이 없으면 \"-\"로 보여요."
    )
    st.table(
        [{"번호": row["번호"], "항목": row["항목"], "근거": row.get("근거") or "-"} for row in checklist],
        hide_index=True,
    )
    st.success("체크리스트를 저장했어요. 다음 단계(체크리스트 점검)는 만드는 중이에요.")
    # 4단계 점검 화면(③ 화면)이 생기면 아래 줄로 넘어가게 한다
    # st.page_link("pages/4_체크리스트점검.py", label="다음: 체크리스트 점검", icon="➡️")

st.caption("AI 결과는 참고용 초안입니다. 최종 판단은 사업주와 안전 전문가가 확인해 주세요.")
