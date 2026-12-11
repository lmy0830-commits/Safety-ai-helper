"""앱의 시작 파일: 왼쪽 메뉴를 6단계 순서로 만든다. (② AI·배포)

화면 내용은 pages/ 폴더의 각 파일에 있다.
새 단계 화면 파일을 pages/에 만들면, 아래 PAGES 목록의 알맞은 묶음에 한 줄 넣어야 메뉴에 나온다.
(메뉴를 직접 만들기 때문에 pages/ 폴더를 자동으로 읽지 않는다)
"""

import importlib

import streamlit as st

import fieldapp as FA  # 조치·TBM 기록을 이 브라우저에 저장 (평가 뒤 현장 관리, #113)
if not hasattr(FA, "strict_on"):  # 배포 서버가 예전 fieldapp.py를 기억하고 있으면 새로 읽는다 (12/4, #122 뒤 설정 화면 오류)
    FA = importlib.reload(FA)

# 프로젝트 이름 AHCHA!(아차) (#98, #100): 브라우저 탭 제목·아이콘, 왼쪽 메뉴 맨 위 로고
st.set_page_config(page_title="AHCHA! 아차 · AI 위험성평가 도우미", page_icon="assets/logo/favicon.png", layout="centered")
st.logo("assets/logo/ahcha_stack.png", size="large", icon_image="assets/logo/favicon.png")  # 왼쪽 위는 스택형 (12/3)


def coming_soon(step: str, owner: str):
    """아직 만들지 않은 단계의 자리. 화면 파일이 생기면 PAGES에서 바꾼다."""

    def page():
        st.title(step)
        st.info(f"이 단계는 만드는 중이에요. ({owner})")
        st.caption("왼쪽 메뉴에서 다른 단계를 먼저 써 볼 수 있어요.")

    return page


# 왼쪽 메뉴: 홈 / 위험성평가 6단계 / 평가 뒤 현장 관리로 묶는다 (12/3, #113)
PAGES = {
    "": [
        st.Page("pages/0_홈.py", title="홈", url_path="home", default=True, icon=":material/home:"),
    ],
    "위험성평가 6단계": [
        st.Page("pages/1_사업장정보.py", title="1 사업장 정보", url_path="info"),
        st.Page("pages/2_관련법령.py", title="2 관련 법령", url_path="law"),
        st.Page("pages/3_체크리스트만들기.py", title="3 체크리스트 만들기", url_path="checklist"),
        st.Page("pages/4_체크리스트점검.py", title="4 체크리스트 점검", url_path="check"),
        st.Page("pages/5_현장위험평가.py", title="5 현장 위험 평가", url_path="risk"),
        st.Page("pages/6_보고서다운로드.py", title="6 보고서 다운로드", url_path="report"),
    ],
    "평가 뒤 현장 관리": [
        st.Page("pages/7_조치.py", title="조치 관리", url_path="actions", icon=":material/build:"),
        st.Page("pages/8_TBM.py", title="TBM 일지", url_path="tbm", icon=":material/groups:"),
        st.Page("pages/10_근로자제보.py", title="근로자 제보 · QR", url_path="inbox", icon=":material/campaign:"),
        st.Page("pages/9_설정백업.py", title="설정 · 백업", url_path="settings", icon=":material/settings:"),
    ],
}
# 근로자가 QR로 들어오면(주소 끝 ?w=현장코드) 메뉴 없이 이 화면만 보여준다 (12/4, #113)
WORKER = st.Page("pages/11_근로자화면.py", title="오늘 안전", url_path="worker")

# 왼쪽 메뉴를 좁혀도 아래 이름이 한 줄에 다 들어가는 너비까지만 줄어들게 한다 (11/28)
st.html(
    "<style>section[data-testid='stSidebar'] { min-width: 270px !important; }"
    # 12/6: 아래 안내 글(새로고침하면 지워져요…)이 한 줄로 옆으로 잘려서 줄바꿈하게 바꿈
    " section[data-testid='stSidebar'] [data-testid='stCaptionContainer'] { white-space: normal; }"
    # 브라우저 저장 다리(fieldapp.py)는 화면에 자리를 차지하지 않게
    " .st-key-ra_bridge, .st-key-ra_bridge_end { position: absolute !important; width: 0; height: 0; overflow: hidden; }"
    # 왼쪽 메뉴를 펼쳤을 때 스택형 로고가 너무 작지 않게 (Streamlit 기본은 높이 32px까지)
    " [data-testid='stSidebarHeader'] { height: auto; padding-top: 1.25rem; padding-bottom: 0.75rem; align-items: flex-start; }"
    " [data-testid='stSidebarHeader'] [data-testid='stSidebarLogo'] { height: 64px; max-width: 100%; }"
    # 12/11: 휴대폰에서 단계 제목이 '사업장 정 / 보'처럼 글자 중간에서 끊겨서,
    # 제목은 단어 단위로만 줄을 바꾸고, 휴대폰에서는 글자를 줄여 한 줄에 들어가게 한다 (조치·TBM 화면의 ui.py와 같은 23px)
    " h1, h2, h3 { word-break: keep-all; }"
    " @media (max-width: 640px) { .stApp h1 { font-size: 23px !important; } }"
    # 메뉴 묶음 이름(위험성평가 6단계 / 평가 뒤 현장 관리)을 굵게 (12/3)
    " [data-testid='stNavSectionHeader'] p { font-weight: 700; }"
    # 휴대폰에서 왼쪽 위 >> 버튼이 메뉴라는 걸 알 수 있게 '메뉴' 글자를 붙인다 (12/4)
    " [data-testid='stExpandSidebarButton'] { width: auto !important; padding: 0 8px 0 12px !important; gap: 2px;"
    " display: inline-flex !important; align-items: center; border-radius: 8px !important; background: #EAF1FB !important; }"
    " [data-testid='stExpandSidebarButton']::before { content: '메뉴'; font-size: 14px; font-weight: 700; line-height: 1; color: #1D4ED8; }"
    " [data-testid='stExpandSidebarButton'] [data-testid='stIconMaterial'] { color: #1D4ED8 !important; }</style>"
)
if st.query_params.get("w"):  # 근로자 QR 화면: 왼쪽 메뉴와 이 브라우저 기록 없이 이 화면만
    st.html("<style>[data-testid='stSidebar'],[data-testid='stSidebarCollapsedControl'],"
            "[data-testid='stExpandSidebarButton']{display:none!important}</style>")
    st.navigation([WORKER], position="hidden").run()
    st.stop()
st.sidebar.caption("AI 사업장 위험성평가 도우미")
st.sidebar.caption("새로고침하거나 창을 닫으면 1~6단계에 입력한 내용은 지워져요. 6단계에서 '평가 마치고 조치 목록 만들기'를 누른 결과와 조치·TBM은 이 기기에 저장돼요.")  # 12/4: 기록이 어디까지 남는지 안내
FA.sync()  # 이 브라우저에 넣어 둔 조치·TBM 기록 읽기·쓰기 (#113)
if st.session_state.get("_toast"):
    st.toast(st.session_state.pop("_toast"))
st.navigation(PAGES).run()
FA.flush()  # 12/6: 화면에서 바꾼 것을 바로 브라우저에 저장 (새로고침해도 남게)
