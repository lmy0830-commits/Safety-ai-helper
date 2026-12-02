"""앱의 시작 파일: 왼쪽 메뉴를 6단계 순서로 만든다. (② AI·배포)

화면 내용은 pages/ 폴더의 각 파일에 있다.
새 단계 화면 파일을 pages/에 만들면, 아래 PAGES 목록에도 한 줄 넣어야 메뉴에 나온다.
(메뉴를 직접 만들기 때문에 pages/ 폴더를 자동으로 읽지 않는다)
"""

import streamlit as st

from pages import autosave

st.set_page_config(page_title="AI 사업장 위험성평가 도우미", layout="centered")


def coming_soon(step: str, owner: str):
    """아직 만들지 않은 단계의 자리. 화면 파일이 생기면 PAGES에서 바꾼다."""

    def page():
        st.title(step)
        st.info(f"이 단계는 만드는 중이에요. ({owner})")
        st.caption("왼쪽 메뉴에서 다른 단계를 먼저 써 볼 수 있어요.")

    return page


PAGES = [
    st.Page("pages/0_홈.py", title="홈", url_path="home", default=True),
    st.Page("pages/1_사업장정보.py", title="1 사업장 정보", url_path="info"),
    st.Page("pages/2_관련법령.py", title="2 관련 법령", url_path="law"),
    st.Page("pages/3_체크리스트만들기.py", title="3 체크리스트 만들기", url_path="checklist"),
    st.Page("pages/4_체크리스트점검.py", title="4 체크리스트 점검", url_path="check"),
    st.Page("pages/5_현장위험평가.py", title="5 현장 위험 평가", url_path="risk"),
    st.Page("pages/6_보고서다운로드.py", title="6 보고서 다운로드", url_path="report"),
]

# 왼쪽 메뉴를 좁혀도 아래 이름이 한 줄에 다 들어가는 너비까지만 줄어들게 한다 (11/28)
st.html(
    "<style>section[data-testid='stSidebar'] { min-width: 270px !important; }"
    " section[data-testid='stSidebar'] [data-testid='stCaptionContainer'] { white-space: nowrap; }</style>"
)
st.sidebar.caption("AI 사업장 위험성평가 도우미")
# 새로고침해도 입력한 내용이 남게 이 기기 브라우저에 저장한다 (③ 화면, 12/2, pages/autosave.py)
autosave.restore()  # 처음 열 때 저장해 둔 작업 불러오기
autosave.save("before")  # 화면이 중간에 멈춰도(st.stop) 바로 전까지는 저장되게
autosave.sidebar()  # 왼쪽 메뉴 아래 '작업 저장' 칸
st.navigation(PAGES).run()
autosave.save("after")  # 이번 화면에서 바뀐 것까지 저장
