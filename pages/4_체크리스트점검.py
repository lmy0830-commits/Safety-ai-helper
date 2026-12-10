"""4단계: 체크리스트 점검 화면 (③ 화면)

3단계에서 저장한 st.session_state["체크리스트"]를 꺼내 항목마다 보여주고,
현장에서 확인한 결과를 고르게 한다. 항목 고치기·지우기·추가는 3단계에서 한다.
3단계를 아직 안 했으면 예시 체크리스트(ai/예시/체험예시.json)로 볼 수 있다.
형식은 기능설계메모 v2의 데이터 약속을 따른다:
    [{"번호": 1, "항목": "...", "근거": "...", "출처": "AI생성", "결과": "", "메모": ""}, ...]

만든 것 (이슈 #16, #58):
    - 항목마다 적합·부적합·해당없음 선택과 메모 → 각 항목의 "결과", "메모" 칸에 저장
      (아직 고르지 않은 항목은 "결과"가 빈칸 "")
이 결과는 ② AI가 5단계 판정에 연결한다 (#58).
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st

from ai import tasks as TK
from ai.examples import load_example
from pages.checklist_editor import SOURCE_OWN, reset_editor_state
from report import checklist_sheet as CS

MAX_MEMO_LENGTH = 200
RESULTS = ["적합", "부적합", "해당없음"]  # 기능설계메모 v2 약속: 결과는 이 셋 중 하나


def use_example() -> None:
    """AI 없이 예시 사업장과 예시 체크리스트를 넣는다 (3단계의 예시로 체험하기와 같은 값)."""
    example = load_example()
    st.session_state["사업장"] = example["사업장"]
    st.session_state["체크리스트"] = example["체크리스트"]
    st.session_state["체크리스트_사업장"] = dict(st.session_state["사업장"])
    st.session_state["체크리스트_예시"] = True
    reset_editor_state()


st.set_page_config(page_title="4단계 체크리스트 점검", layout="centered")
st.title("4 / 6 · 체크리스트 점검")
st.progress(4 / 6)
st.write("3단계 체크리스트를 현장에서 하나씩 확인해 적합/부적합을 표시해요. 이 결과는 5단계 판정에 쓰여요.")

checklist = st.session_state.get("체크리스트")

# 3단계를 아직 안 했으면 먼저 하게 안내한다
if checklist is None:
    st.info("먼저 3단계에서 체크리스트를 만들어 주세요.")
    st.page_link("pages/3_체크리스트만들기.py", label="3단계 체크리스트 만들기로 가기", icon="➡️")
    if st.button("예시로 체험하기", help="가상의 제조업 사업장으로 미리 만든 체크리스트를 보여줘요."):
        use_example()
        st.rerun()
    st.stop()

# 3단계 편집에서 항목을 다 지운 경우
if not checklist:
    st.info("점검할 항목이 없어요. 3단계에서 항목을 넣어 주세요.")
    st.page_link("pages/3_체크리스트만들기.py", label="3단계 체크리스트 만들기로 가기", icon="➡️")
    st.stop()

if st.session_state.get("체크리스트_예시"):
    st.info("예시 체크리스트예요. 가상의 제조업 사업장 결과를 보여줘요. 내 사업장으로 하려면 1단계부터 다시 입력해 주세요.")

site = st.session_state.get("사업장")
if site:
    st.caption(f"{TK.industry_label(site)} · 근로자 {site['근로자수']}명 · 주요 작업: {', '.join(site['주요작업'])}")

st.subheader(f"점검 항목 {len(checklist)}개")
summary_area = st.empty()  # 몇 개 확인했는지 안내 자리 (항목을 다 그린 뒤 채움)
st.caption("항목을 고치거나 더 넣으려면 3단계에서 \"항목 편집하기\"를 켜 주세요.")

def clear_result(key: str, row: dict) -> None:
    """고른 점검 결과를 비운다 (아직 확인 안 한 상태로)"""
    st.session_state[key] = None
    row["결과"] = ""


# 휴대폰에서도 보기 쉽게 표 대신 항목마다 상자 하나로 보여준다
for row in checklist:
    number = row["번호"]
    with st.container(border=True):
        st.markdown(f"**{number}. {row['항목']}**")
        basis = row.get("근거") or "-"
        source = "직접 추가" if row.get("출처") == SOURCE_OWN else "AI"
        st.caption(f"근거: {basis} · 만든 곳: {source}")

        # 점검 결과와 메모. 칸 이름(key)에 번호와 항목 글을 함께 넣어 다른 항목과 섞이지 않게 한다
        saved_result = row.get("결과", "")
        result_key = f"점검_결과_{number}_{row['항목']}"
        result = st.radio(
            f"{number}번 점검 결과",
            RESULTS,
            index=RESULTS.index(saved_result) if saved_result in RESULTS else None,
            horizontal=True,
            key=result_key,
            label_visibility="collapsed",
        )
        row["결과"] = result or ""
        if row["결과"]:  # 12/4: 한 번 고르면 비울 수 없던 것
            st.button("선택 지우기", key=f"점검_지우기_{number}_{row['항목']}", type="tertiary",
                      on_click=clear_result, args=(result_key, row))
        memo = st.text_input(
            f"{number}번 메모",
            value=row.get("메모", ""),
            max_chars=MAX_MEMO_LENGTH,
            placeholder="메모 (부적합이면 무엇이 문제인지 적어 주세요)",
            key=f"점검_메모_{number}_{row['항목']}",
            label_visibility="collapsed",
        )
        row["메모"] = memo.strip()
        if row["결과"] == "부적합" and not row["메모"]:
            st.caption("부적합이면 무엇이 문제인지 메모를 남겨 주세요. 5단계 판정에 도움이 돼요.")

# 몇 개 확인했는지 위쪽에 알려 준다
done = sum(1 for row in checklist if row.get("결과") in RESULTS)
bad = sum(1 for row in checklist if row.get("결과") == "부적합")
summary_area.caption(f"확인한 항목 {done} / {len(checklist)}개 · 부적합 {bad}개")

# 점검표 내려받기 (12/1 결정 B): 지금까지 고른 결과를 넣은 것과, 인쇄용 빈 점검표
site = st.session_state.get("사업장")
today = datetime.now(ZoneInfo("Asia/Seoul")).date()
left, right = st.columns(2)
left.download_button(
    "점검 결과 내려받기 (엑셀)",
    data=CS.build_checklist_file(checklist, site, today, blank=False),
    file_name=f"점검결과_{today.isoformat()}.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    width="stretch",
    help="지금까지 고른 적합·부적합과 메모가 들어가요. 6단계 보고서에도 같은 시트가 들어가요.",
)
right.download_button(
    "🖨️ 빈 점검표 내려받기 (인쇄용)",
    data=CS.build_checklist_file(checklist, site, blank=True),
    file_name="점검표_빈칸.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    width="stretch",
    help="인쇄해서 현장에서 표시한 뒤, 이 화면에서 결과를 골라 넣으면 돼요.",
)

st.divider()
if done == len(checklist):
    st.success(f"모든 항목을 확인했어요. 부적합 {bad}개는 다음 단계에서 위험 평가에 참고해요.")
else:
    st.info(f"아직 확인하지 않은 항목이 {len(checklist) - done}개 있어요. 나중에 다시 와서 이어서 해도 돼요.")
if st.button("다음: 현장 위험 평가", type="primary", width="stretch"):
    st.switch_page("pages/5_현장위험평가.py")

st.caption("AI 결과는 참고용 초안입니다. 최종 판단은 사업주와 안전 전문가가 확인해 주세요.")
