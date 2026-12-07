"""시작 화면 (홈): 처음 접속한 사람에게 사이트 소개와 이용 순서를 보여준다. (③ 화면)

AI는 쓰지 않는다. "시작하기"를 누르면 1단계 사업장 정보로 간다.
"""

import streamlit as st

STEPS = [
    ("1", "사업장 정보", "업종, 근로자 수, 주요 작업을 적어요."),
    ("2", "관련 법령", "우리 작업에 해당하는 산업안전보건 법령을 쉽게 풀어 보여줘요."),
    ("3", "체크리스트 만들기", "AI가 업종과 작업에 맞는 점검 항목을 만들어요. 직접 고칠 수 있어요."),
    ("4", "체크리스트 점검", "항목마다 적합 · 부적합 · 해당없음을 고르고 메모를 남겨요."),
    ("5", "현장 위험 평가", "작업 상황과 사진을 넣으면 높음(상) · 중간(중) · 낮음(하)으로 판정해요."),
    ("6", "보고서 다운로드", "결과를 위험성평가표 엑셀 파일로 받아요."),
]

st.image("assets/logo/ahcha_wide.png", width=260)  # AHCHA!(아차) 가로형 로고 (#100)
# 제목 (12/7): 기본 크기로는 컴퓨터에서 '미'만 다음 줄로 내려갔다.
# 넓은 화면은 크고 굵게 한 줄, 좁은 화면(휴대폰, 왼쪽 메뉴를 펼친 좁은 창)은 "아차 하기 전에," / "AI 위험성평가 도우미" 두 줄.
# 글자 크기는 화면 전체가 아니라 제목 칸 폭(cqi)에 맞춘다.
st.html("""<style>
.st-key-home_title { container-type: inline-size; }
.st-key-home_title h1 { font-size: clamp(16px, 6.4cqi, 44px) !important; letter-spacing: -0.02em; }
.st-key-home_title .tl { white-space: nowrap; }
.st-key-home_title [data-testid='stHeaderActionElements'] { display: none; }
@container (max-width: 600px) {
  .st-key-home_title h1 { font-size: clamp(22px, 9cqi, 40px) !important; line-height: 1.3 !important; }
  .st-key-home_title .tl { display: block; }
}
</style>""")
with st.container(key="home_title"):
    st.markdown('# <span class="tl">아차 하기 전에,</span> <span class="tl">AI 위험성평가 도우미</span>', unsafe_allow_html=True)
st.subheader("안전 담당자가 없는 작은 사업장도 위험성평가 초안을 쉽게 만들 수 있어요.")
st.write(
    "업종과 작업을 적고 현장 사진을 올리면, AI가 위험요인을 찾아 판정하고 "
    "관련 법령과 개선 방법을 함께 알려줘요. 결과는 엑셀 보고서로 받을 수 있어요."
)

if st.button("시작하기", type="primary", use_container_width=True):
    st.switch_page("pages/1_사업장정보.py")

st.divider()
st.markdown("#### 이렇게 진행돼요")
for row in (STEPS[:3], STEPS[3:]):
    cols = st.columns(3)
    for col, (num, name, desc) in zip(cols, row):
        with col.container(border=True, height=150):
            st.markdown(f"**{num}. {name}**")
            st.caption(desc)

st.markdown("#### 알아두세요")
st.markdown(
    "- AI 결과는 **참고용 초안**이에요. 최종 판단은 사업주와 안전 전문가가 확인해 주세요.\n"
    "- 얼굴이 나오거나 회사 내부 정보가 담긴 사진은 올리지 마세요.\n"
    "- 무료 AI를 쓰고 있어서 하루에 쓸 수 있는 횟수가 정해져 있어요."
)

st.divider()
st.caption(
    "법령, 고용노동부 · 한국산업안전보건공단의 공개 자료를 바탕으로 만들었어요."
)
