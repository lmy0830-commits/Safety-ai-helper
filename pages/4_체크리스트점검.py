"""4단계: 체크리스트 점검 화면 (③ 화면)

3단계에서 저장한 st.session_state["체크리스트"]를 꺼내 항목마다 보여준다.
3단계를 아직 안 했으면 예시 체크리스트(ai/예시/체험예시.json)로 볼 수 있다.
형식은 기능설계메모 v2의 데이터 약속을 따른다:
    [{"번호": 1, "항목": "...", "근거": "...", "출처": "AI생성", "결과": "", "메모": ""}, ...]

만든 것 (이슈 #16):
    - 체크리스트 보여주기
    - 항목 추가·삭제·수정 (직접 넣은 항목은 출처를 "자체"로 적는다)
    - 항목마다 적합·부적합·해당없음 선택과 메모 → 각 항목의 "결과", "메모" 칸에 저장
      (아직 고르지 않은 항목은 "결과"가 빈칸 "")
이 결과는 ② AI가 5단계 판정에 연결한다.
"""

import streamlit as st

from ai.examples import load_example

MAX_ITEM_LENGTH = 200  # 항목 한 줄에 너무 긴 글이 들어가지 않게
MAX_MEMO_LENGTH = 200
SOURCE_OWN = "자체"  # 기능설계메모 v2 약속: 출처는 "AI생성" 또는 "자체"
RESULTS = ["적합", "부적합", "해당없음"]  # 기능설계메모 v2 약속: 결과는 이 셋 중 하나


def use_example() -> None:
    """AI 없이 예시 사업장과 예시 체크리스트를 넣는다 (3단계의 예시로 체험하기와 같은 값)."""
    example = load_example()
    st.session_state["사업장"] = example["사업장"]
    st.session_state["체크리스트"] = example["체크리스트"]
    st.session_state["체크리스트_사업장"] = dict(st.session_state["사업장"])
    st.session_state["체크리스트_예시"] = True
    st.session_state.pop("점검_수정중", None)
    st.session_state.pop("점검_지운항목", None)


def renumber(items: list) -> None:
    """추가·삭제한 뒤 번호를 1부터 다시 매긴다."""
    for number, row in enumerate(items, start=1):
        row["번호"] = number


def check_text(text: str, items: list, skip_index=None):
    """항목 글을 확인한다. 문제가 없으면 None, 있으면 안내 문구를 돌려준다."""
    if not text:
        return "항목 내용을 적어 주세요."
    if len(text) > MAX_ITEM_LENGTH:
        return f"항목은 {MAX_ITEM_LENGTH}자까지 적을 수 있어요."
    for index, row in enumerate(items):
        if index != skip_index and row["항목"].strip() == text:
            return f"{row['번호']}번에 같은 항목이 이미 있어요."
    return None


st.set_page_config(page_title="4단계 체크리스트 점검", layout="centered")
st.title("4 / 6 · 체크리스트 점검")
st.progress(4 / 6)
st.write("3단계 체크리스트를 현장에서 하나씩 확인해 적합/부적합을 표시해요. 이 결과는 5단계 판정에 쓰여요.")

checklist = st.session_state.get("체크리스트")

# 3단계를 아직 안 했으면 먼저 하게 안내한다
if checklist is None:  # 빈 목록([])은 항목을 다 지운 경우라 그대로 보여준다
    st.info("먼저 3단계에서 체크리스트를 만들어 주세요.")
    st.page_link("pages/3_체크리스트만들기.py", label="3단계 체크리스트 만들기로 가기", icon="➡️")
    if st.button("예시로 체험하기 (AI 안 씀)", help="가상의 제조업 사업장으로 미리 만든 체크리스트를 보여줘요."):
        use_example()
        st.rerun()
    st.stop()

if st.session_state.get("체크리스트_예시"):
    st.info("예시 체크리스트예요. 가상의 제조업 사업장 결과를 보여줘요. 내 사업장으로 하려면 1단계부터 다시 입력해 주세요.")

site = st.session_state.get("사업장")
if site:
    st.caption(f"{site['업종']} · 근로자 {site['근로자수']}명 · 주요 작업: {', '.join(site['주요작업'])}")

st.subheader(f"점검 항목 {len(checklist)}개")
summary_area = st.empty()  # 몇 개 확인했는지 안내 자리 (항목을 다 그린 뒤 채움)

# 점검할 때 화면이 복잡하지 않게, 편집 버튼은 스위치를 켰을 때만 보여준다
edit_mode = st.toggle(
    "항목 편집하기",
    key="점검_편집모드",
    help="켜면 항목을 고치거나 지우고, 회사에서 쓰는 항목을 더 넣을 수 있어요.",
)
if not edit_mode:
    # 스위치를 끄면 고치던 것과 되돌리기 안내는 정리한다
    st.session_state.pop("점검_수정중", None)
    st.session_state.pop("점검_지운항목", None)
else:
    st.caption("항목을 고치거나 지울 수 있고, 맨 아래에서 회사에서 쓰는 항목을 더 넣을 수 있어요. 다 고쳤으면 스위치를 꺼 주세요.")

# 방금 지운 항목이 있으면 되돌릴 수 있게 한다 (휴대폰에서 잘못 누른 경우)
deleted = st.session_state.get("점검_지운항목")
if deleted:
    info_col, undo_col = st.columns([3, 1], vertical_alignment="center")
    info_col.info(f"\"{deleted['항목']['항목']}\" 항목을 지웠어요.")
    if undo_col.button("되돌리기", width="stretch"):
        checklist.insert(min(deleted["위치"], len(checklist)), deleted["항목"])
        renumber(checklist)
        st.session_state.pop("점검_지운항목", None)
        st.rerun()

editing = st.session_state.get("점검_수정중")  # 지금 고치고 있는 항목의 위치 (없으면 None)

# 휴대폰에서도 보기 쉽게 표 대신 항목마다 상자 하나로 보여준다
for index, row in enumerate(checklist):
    with st.container(border=True):
        if index == editing:
            # 고치는 중: 글 칸과 저장·취소 버튼
            new_text = st.text_area(
                f"{row['번호']}번 항목 고치기",
                value=row["항목"],
                max_chars=MAX_ITEM_LENGTH,
                key=f"점검_수정글_{index}",
            )
            save_col, cancel_col = st.columns(2)
            if save_col.button("저장", key=f"점검_저장_{index}", type="primary", width="stretch"):
                problem = check_text(new_text.strip(), checklist, skip_index=index)
                if problem:
                    st.warning(problem)
                else:
                    row["항목"] = new_text.strip()
                    st.session_state.pop("점검_수정중", None)
                    st.rerun()
            if cancel_col.button("취소", key=f"점검_취소_{index}", width="stretch"):
                st.session_state.pop("점검_수정중", None)
                st.rerun()
        else:
            st.markdown(f"**{row['번호']}. {row['항목']}**")
            basis = row.get("근거") or "-"
            source = "직접 추가" if row.get("출처") == SOURCE_OWN else "AI"
            st.caption(f"근거: {basis} · 만든 곳: {source}")

            # 점검 결과와 메모. 칸 이름(key)에 항목 글을 넣어서, 항목을 지우거나 고쳐도
            # 다른 항목의 선택이 섞이지 않게 한다 (같은 항목 글은 두 번 못 넣게 막아 둠)
            saved_result = row.get("결과", "")
            result = st.radio(
                f"{row['번호']}번 점검 결과",
                RESULTS,
                index=RESULTS.index(saved_result) if saved_result in RESULTS else None,
                horizontal=True,
                key=f"점검_결과_{row['항목']}",
                label_visibility="collapsed",
            )
            row["결과"] = result or ""
            memo = st.text_input(
                f"{row['번호']}번 메모",
                value=row.get("메모", ""),
                max_chars=MAX_MEMO_LENGTH,
                placeholder="메모 (부적합이면 무엇이 문제인지 적어 주세요)",
                key=f"점검_메모_{row['항목']}",
                label_visibility="collapsed",
            )
            row["메모"] = memo.strip()
            if row["결과"] == "부적합" and not row["메모"]:
                st.caption("부적합이면 무엇이 문제인지 메모를 남겨 주세요. 5단계 판정에 도움이 돼요.")

            if edit_mode:
                edit_col, delete_col, _ = st.columns([1, 1, 2])
                if edit_col.button("고치기", key=f"점검_고치기_{index}", width="stretch"):
                    st.session_state["점검_수정중"] = index
                    st.rerun()
                if delete_col.button("지우기", key=f"점검_지우기_{index}", width="stretch"):
                    st.session_state["점검_지운항목"] = {"위치": index, "항목": checklist.pop(index)}
                    renumber(checklist)
                    st.session_state.pop("점검_수정중", None)
                    st.rerun()

# 항목 추가: 회사 자체 점검 항목을 넣는다 (근거는 비워 둠). 편집 스위치를 켰을 때만 보인다
# 항목을 다 지웠을 때는 스위치를 안 켜도 바로 넣을 수 있게 보여준다
if edit_mode or not checklist:
    with st.form("점검_추가", clear_on_submit=True):
        new_item = st.text_input(
            "항목 추가",
            max_chars=MAX_ITEM_LENGTH,
            placeholder="예: 소화기가 정해진 자리에 있고 압력이 정상인가",
        )
        if st.form_submit_button("+ 항목 추가", width="stretch"):
            problem = check_text(new_item.strip(), checklist)
            if problem:
                st.warning(problem)
            else:
                checklist.append({
                    "번호": len(checklist) + 1,
                    "항목": new_item.strip(),
                    "근거": "",
                    "출처": SOURCE_OWN,
                    "결과": "",
                    "메모": "",
                })
                st.session_state.pop("점검_지운항목", None)
                st.rerun()

# 몇 개 확인했는지 위쪽에 알려 준다
done = sum(1 for row in checklist if row.get("결과") in RESULTS)
bad = sum(1 for row in checklist if row.get("결과") == "부적합")
if checklist:
    summary_area.caption(f"확인한 항목 {done} / {len(checklist)}개 · 부적합 {bad}개")

st.divider()
if checklist and done == len(checklist):
    st.success(f"모든 항목을 확인했어요. 부적합 {bad}개는 다음 단계에서 위험 평가에 참고해요.")
elif checklist:
    st.info(f"아직 확인하지 않은 항목이 {len(checklist) - done}개 있어요. 나중에 다시 와서 이어서 해도 돼요.")
if st.button("다음: 현장 위험 평가", type="primary", width="stretch"):
    st.switch_page("pages/5_현장위험평가.py")

st.caption("AI 결과는 참고용 초안입니다. 최종 판단은 사업주와 안전 전문가가 확인해 주세요.")
