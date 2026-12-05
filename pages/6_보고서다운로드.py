"""6단계: 보고서 다운로드 화면 (② AI·배포)

5단계 결과(st.session_state["위험평가"])와 1단계 사업장 정보(st.session_state["사업장"])를
① PM의 보고서 양식 v3에 채워 엑셀 파일로 내려받게 한다. 엑셀 만드는 코드는 report/excel.py.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st

import fieldapp as FA  # 평가 마치기 (#113)

from ai import judgment as J
from ai.common import logger
import importlib
import inspect

import report.checklist_sheet
import report.excel

# 배포 서버가 예전 report/excel.py를 기억하고 있으면 새로 읽는다 (12/5, "kind" 오류)
if "kind" not in inspect.signature(report.excel.build_report).parameters:
    importlib.reload(report.checklist_sheet)
    importlib.reload(report.excel)
from report.excel import build_report

st.set_page_config(page_title="6단계 보고서 다운로드", layout="centered")
st.title("6 / 6 · 보고서 다운로드")
st.progress(6 / 6)
# 이 단계에서 하는 일 (모든 단계 같은 자리: 제목·진행 막대 바로 아래 한 줄, 11/22 결정)
st.write("지금까지의 결과를 위험성평가 보고서(엑셀)로 내려받아요. 인쇄해서 서명하고, 위험성평가 기록으로 3년 동안 보관해요.")

result = st.session_state.get("위험평가")
site = st.session_state.get("사업장")

if not result or not result.get("위험요인"):
    st.info("먼저 5단계에서 현장 위험 평가를 해 주세요. 평가 결과로 보고서를 만들어요.")
    st.page_link("pages/5_현장위험평가.py", label="5단계 현장 위험 평가로 가기", icon="➡️")
    st.stop()

rows = result["위험요인"]

# 한눈에 보기
counts = {level: sum(1 for r in rows if r["판정"] == level) for level in J.LEVELS}
cols = st.columns(3)
for col, level in zip(cols, J.LEVELS):
    col.metric(J.display_name(level), f"{counts[level]}개")
edited = sum(1 for r in rows if r["판정"] != r.get("AI 원안 위험성"))
st.caption(
    f"위험요인 {len(rows)}개 · 감소대책 실행계획에 들어갈 것(허용 불가) {counts['상'] + counts['중']}개"
    + (f" · 사람이 판정을 고친 것 {edited}개" if edited else "")
)
if not site:
    st.caption("1단계 사업장 정보를 입력하지 않아서 업종·근로자 수 칸은 비어 있어요.")

with st.expander("보고서에 들어가는 것"):
    st.markdown(
        "- **기본정보**: 업종, 근로자 수, 평가 구분, 평가일, 평가 대상 작업. 사업장명·참여 방법·서명 등은 출력 후 적어요.\n"
        "- **근로자 청취**: 1단계에서 저장한 면담 기록. 없으면 빈 표로 들어가요.\n"
        "- **점검 체크리스트**: 3·4단계 점검 항목과 고른 결과·메모 (체크리스트를 만들었을 때만).\n"
        "- **위험성평가표**: 5단계 결과. 안전조치 상태·다치면을 엑셀에서 바꿔도 위험성이 다시 계산돼요.\n"
        "- **감소대책 실행계획**: 높음(상)·중간(중)만. 조치 기한은 평가일로 자동 계산 (상 = 당일, 중 = 7일 뒤).\n"
        "- **감소대책 실행계획 사진 칸**: 개선 전 사진은 5단계에 올린 사진에서 자동으로, 개선 후 사진은 대책을 실행한 뒤 직접 붙여요.\n"
        "- **판정기준**: 고용노동부 3단계 판단법에 따라 평가 전에 정한 위험성 판단 기준표 (지침 제11조).\n"
        "- **면담 기록지, 참여 명단**: 인쇄해서 손으로 쓰는 빈 양식."
    )
    st.caption("칸 색: 흰색 = 앱 자동 입력(수정 가능), 회색 = 자동 계산, 노란색 = 출력 후 직접 기재")

st.warning(
    "면담 기록지와 참여 명단에는 근로자 이름·서명이 들어가요. "
    "게시하거나 작업 전 회의에서 나눌 때는 이 두 시트를 빼고, 담당자 보관용에만 넣어 주세요."
)

today = datetime.now(ZoneInfo("Asia/Seoul")).date()
try:
    data = build_report(
        result, site, today, interviews=st.session_state.get("청취"), checklist=st.session_state.get("체크리스트"),
        photos=st.session_state.get("위험평가_사진"), strict=FA.strict_on(),
        kind=(st.session_state.get("평가구분") or "최초") + "평가",
    )
except Exception as e:  # 원인은 서버 기록에만, 화면에는 쉬운 안내
    logger.error(f"엑셀 보고서 만들기 실패 | 오류종류={type(e).__name__} | message={e}")
    st.info("보고서 파일을 만들지 못했어요. 잠시 후 다시 시도하고, 계속되면 관리자에게 알려 주세요.")
else:
    st.download_button(
        "엑셀 보고서 내려받기",
        data=data,
        file_name=f"위험성평가보고서_{today.isoformat()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
        width="stretch",
    )

st.caption("AI 결과는 참고용 초안입니다. 최종 판단은 사업주와 안전 전문가가 확인하고 서명해 주세요.")

# ---------------- 평가 마치기 (#113: 평가 뒤 현장 관리로 이어진다) ----------------
st.divider()
st.markdown("#### 평가 마치기")
st.caption(
    "마치면 높음(상)·중간(중) 위험요인이 '조치 관리'에 기한(상 = 오늘, 중 = 7일 뒤)과 함께 들어가요. "
    "하던 평가 화면은 비워지니 엑셀은 먼저 받아 두세요. 기록은 이 브라우저에만 저장되고, "
    "다른 기기로 옮기려면 '설정 · 백업'에서 백업 파일을 받아 두세요."
)
if st.button("평가 마치고 조치 목록 만들기", type="primary", width="stretch", key="평가마치기"):
    record = FA.finish_assessment()
    fix = sum(1 for r in record["rows"] if r.get("판정") in ("상", "중"))
    FA.clear_assessment(keep_site=True)
    st.session_state["_toast"] = f"평가를 마쳤어요. 고칠 것 {fix}개를 조치 목록에 넣었어요"
    st.switch_page("pages/7_조치.py" if fix else "pages/0_홈.py")
