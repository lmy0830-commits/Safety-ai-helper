"""다시 만들기 전에 확인 (② AI·배포, 11/28 결정)

3단계 "AI로 체크리스트 만들기"·"예시로 체험하기", 5단계 "AI로 위험성평가 만들기"·"예시로 체험하기"를
다시 누르면 지금 결과가 새 결과로 바뀐다. 그 전에 사람이 고친 내용(3단계 항목 편집, 4단계 점검 결과,
5단계 판정 고치기)이 있으면 먼저 물어본다. 고친 게 없으면 묻지 않고 바로 만든다. (AI 횟수도 아낌)

쓰는 법 (각 화면):
    run_ai, run_example = 버튼 두 개
    choice = confirm_rerun("3단계", has_changes, run_ai, run_example, 안내 문구)
    → "ai" / "example" / None  (None이면 아무것도 안 함, 확인 상자가 떠 있을 수 있음)

이 파일은 메뉴에 나오는 화면이 아니라서 app.py의 PAGES에는 넣지 않는다.
"""

import streamlit as st


def confirm_rerun(step: str, has_changes: bool, run_ai: bool, run_example: bool, message: str) -> str | None:
    """버튼을 눌렀을 때 진행할 일("ai"/"example")을 돌려준다.
    고친 게 있으면 버튼 바로 아래에 확인 상자를 띄우고, "다시 만들기"를 누를 때까지 None.
    (팝업 창 st.dialog는 안의 버튼이 따로 다시 실행돼서 환경에 따라 눌림이 사라질 수 있어, 화면 안 상자로 함)"""
    pending_key = f"{step}_다시만들기_대기"
    clicked = "ai" if run_ai else "example" if run_example else None
    if clicked:
        if not has_changes:
            st.session_state.pop(pending_key, None)
            return clicked
        st.session_state[pending_key] = clicked  # 확인을 기다림 (다음 화면에서도 상자가 남아 있게)

    pending = st.session_state.get(pending_key)
    if not pending:
        return None

    area = st.empty()
    with area.container(border=True):
        st.warning(message, icon="⚠️")
        st.caption("지금 결과를 남기고 싶으면 '취소'를 누르세요.")
        yes, no = st.columns(2)
        go = yes.button("다시 만들기", type="primary", width="stretch", key=f"{step}_다시만들기_예")
        stop = no.button("취소", width="stretch", key=f"{step}_다시만들기_취소")
    if go:
        st.session_state.pop(pending_key, None)
        area.empty()  # 상자를 지우고 바로 만든다
        return pending
    if stop:
        st.session_state.pop(pending_key, None)
        st.rerun()
    return None
