"""4단계: 체크리스트 점검 화면 (③ 화면)

3단계에서 저장한 st.session_state["체크리스트"]를 꺼내 항목마다 보여준다.
3단계를 아직 안 했으면 예시 체크리스트(ai/예시/체험예시.json)로 볼 수 있다.
형식은 기능설계메모 v2의 데이터 약속을 따른다:
    [{"번호": 1, "항목": "...", "근거": "...", "출처": "AI생성", "결과": "", "메모": ""}, ...]

이번에 만든 것: 체크리스트 보여주기 (이슈 #16 첫 번째 할 일)
다음에 만들 것: 항목 추가·삭제·수정, 적합·부적합·해당없음 선택과 메모
"""

import streamlit as st

from ai.examples import load_example


def use_example() -> None:
    """AI 없이 예시 사업장과 예시 체크리스트를 넣는다 (3단계의 예시로 체험하기와 같은 값)."""
    example = load_example()
    st.session_state["사업장"] = example["사업장"]
    st.session_state["체크리스트"] = example["체크리스트"]
    st.session_state["체크리스트_사업장"] = dict(st.session_state["사업장"])
    st.session_state["체크리스트_예시"] = True


st.set_page_config(page_title="4단계 체크리스트 점검", layout="centered")
st.title("4 / 6 · 체크리스트 점검")
st.progress(4 / 6)

checklist = st.session_state.get("체크리스트")

# 3단계를 아직 안 했으면 먼저 하게 안내한다
if not checklist:
    st.info("먼저 3단계에서 체크리스트를 만들어 주세요.")
    st.page_link("pages/3_체크리스트만들기.py", label="3단계 체크리스트 만들기로 가기", icon="➡️")
    if st.button("예시로 체험하기 (AI 안 씀)", help="가상의 제조업 사업장으로 미리 만든 체크리스트를 보여줘요."):
        use_example()
        st.rerun()
    st.stop()

st.write("현장을 돌면서 항목마다 지켜지고 있는지 확인해 주세요.")

if st.session_state.get("체크리스트_예시"):
    st.info("예시 체크리스트예요. 가상의 제조업 사업장 결과를 보여줘요. 내 사업장으로 하려면 1단계부터 다시 입력해 주세요.")

site = st.session_state.get("사업장")
if site:
    st.caption(f"{site['업종']} · 근로자 {site['근로자수']}명 · 주요 작업: {', '.join(site['주요작업'])}")

st.subheader(f"점검 항목 {len(checklist)}개")

# 휴대폰에서도 보기 쉽게 표 대신 항목마다 상자 하나로 보여준다
for row in checklist:
    with st.container(border=True):
        st.markdown(f"**{row['번호']}. {row['항목']}**")
        st.caption(f"근거: {row.get('근거') or '-'}")

st.caption("AI 결과는 참고용 초안입니다. 최종 판단은 사업주와 안전 전문가가 확인해 주세요.")
