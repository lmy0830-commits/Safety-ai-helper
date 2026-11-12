import streamlit as st

# 화면 맨 위 제목
st.title("AI 사업장 위험성평가 도우미")

# (필수) 작업 상황 입력칸
work_description = st.text_area(
    "작업 상황 (필수)",
    placeholder="예: 지게차로 원료 포대를 하역하고, 컨베이어에서 포장 작업을 합니다.",
)

# (선택) 사진 올리기 + 안내 문구
st.warning("얼굴이 나오거나 회사 내부 정보가 담긴 사진은 올리지 마세요.")
photo = st.file_uploader("작업장 사진 (선택)", type=["jpg", "jpeg", "png"])

# 연습용 가짜 결과 (진짜 AI를 부르지 않음)
FAKE_RESULTS = [
    {"위험요인": "지게차 후진 시 보행자 충돌", "위험도": "높음", "개선대책": "보행 통로 구분, 후방 경보장치 설치"},
    {"위험요인": "컨베이어 끼임", "위험도": "높음", "개선대책": "비상정지 장치 점검, 방호 덮개 설치"},
    {"위험요인": "포대 반복 들기로 인한 요통", "위험도": "중간", "개선대책": "운반 보조기구 사용, 작업 순환"},
]

# 버튼
if st.button("위험성평가 만들기", type="primary"):
    if not work_description.strip():
        st.error("작업 상황을 먼저 적어주세요.")
    else:
        st.subheader("위험성평가 결과")
        st.caption("지금은 연습용 예시 결과입니다. 입력 내용과 관계없이 항상 같은 결과가 나옵니다.")
        st.dataframe(FAKE_RESULTS, hide_index=True, width="stretch")

# 맨 아래 안내 문구
st.divider()
st.caption("AI 결과는 참고용입니다.")
