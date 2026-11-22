"""체크리스트 항목 편집 (③ 화면) — 3단계 화면에서 불러 쓴다.

3단계에서 "항목 편집하기" 스위치를 켜면 이 화면이 나온다.
항목을 고치고, 지우고(바로 되돌리기 가능), 회사에서 쓰는 항목을 더 넣을 수 있다.

번호 약속:
    - "번호"는 이름표처럼 한 번 붙으면 바뀌지 않는다. 항목을 지워도 다른 항목 번호를 다시 매기지 않는다.
      (5단계 위험요인의 "관련체크리스트"가 이 번호로 체크리스트를 가리키기 때문, 이슈 #58)
    - 새로 넣는 항목은 지금 있는 가장 큰 번호 다음 번호를 받는다.
그 밖의 약속:
    - 직접 넣은 항목은 출처를 "자체"로 적고 근거는 비워 둔다 (기능설계메모 v2).
    - 항목 글을 고치면 내용이 달라진 것이라, 4단계에서 고른 결과와 메모를 비운다.

이 파일은 메뉴에 나오는 화면이 아니라서 app.py의 PAGES에는 넣지 않는다.
"""

import streamlit as st

MAX_ITEM_LENGTH = 200  # 항목 한 줄에 너무 긴 글이 들어가지 않게
SOURCE_OWN = "자체"  # 기능설계메모 v2 약속: 출처는 "AI생성" 또는 "자체"

# 편집 중인 상태를 적어 두는 칸 이름
EDITING_KEY = "편집_수정중"  # 지금 고치고 있는 항목의 번호
DELETED_KEY = "편집_지운항목"  # 방금 지운 항목 (되돌리기용)
LAST_NUMBER_KEY = "편집_쓴번호"  # 지금까지 쓴 가장 큰 번호 (지운 번호를 다시 쓰지 않으려고)


def reset_editor_state() -> None:
    """체크리스트를 새로 만들 때 편집 중이던 상태와 번호 기억을 지운다."""
    st.session_state.pop(EDITING_KEY, None)
    st.session_state.pop(DELETED_KEY, None)
    st.session_state.pop(LAST_NUMBER_KEY, None)


def next_number(items: list) -> int:
    """새 항목에 붙일 번호: 지금까지 쓴 가장 큰 번호 + 1 (지운 번호는 다시 쓰지 않음)."""
    biggest = max([row["번호"] for row in items], default=0)
    return max(biggest, st.session_state.get(LAST_NUMBER_KEY, 0)) + 1


def remember_number(number: int) -> None:
    """지운 항목의 번호도 '쓴 번호'로 기억해 둔다."""
    st.session_state[LAST_NUMBER_KEY] = max(number, st.session_state.get(LAST_NUMBER_KEY, 0))


def check_text(text: str, items: list, skip_number=None):
    """항목 글을 확인한다. 문제가 없으면 None, 있으면 안내 문구를 돌려준다."""
    if not text:
        return "항목 내용을 적어 주세요."
    if len(text) > MAX_ITEM_LENGTH:
        return f"항목은 {MAX_ITEM_LENGTH}자까지 적을 수 있어요."
    for row in items:
        if row["번호"] != skip_number and row["항목"].strip() == text:
            return f"{row['번호']}번에 같은 항목이 이미 있어요."
    return None


def show_checklist_editor(checklist: list) -> None:
    """체크리스트(list)를 그 자리에서 고친다. 바뀐 내용은 같은 목록에 바로 저장된다."""
    st.caption("항목을 고치거나 지울 수 있고, 맨 아래에서 회사에서 쓰는 항목을 더 넣을 수 있어요. 다 고쳤으면 스위치를 꺼 주세요.")

    # 방금 지운 항목이 있으면 되돌릴 수 있게 한다 (잘못 누른 경우)
    deleted = st.session_state.get(DELETED_KEY)
    if deleted:
        info_col, undo_col = st.columns([3, 1], vertical_alignment="center")
        info_col.info(f"\"{deleted['항목']['항목']}\" 항목을 지웠어요.")
        if undo_col.button("되돌리기", width="stretch"):
            checklist.insert(min(deleted["위치"], len(checklist)), deleted["항목"])
            st.session_state.pop(DELETED_KEY, None)
            st.rerun()

    editing = st.session_state.get(EDITING_KEY)  # 지금 고치고 있는 항목의 번호 (없으면 None)

    for index, row in enumerate(checklist):
        number = row["번호"]
        with st.container(border=True):
            if number == editing:
                # 고치는 중: 글 칸과 저장·취소 버튼
                new_text = st.text_area(
                    f"{number}번 항목 고치기",
                    value=row["항목"],
                    max_chars=MAX_ITEM_LENGTH,
                    key=f"편집_글_{number}",
                )
                save_col, cancel_col = st.columns(2)
                if save_col.button("저장", key=f"편집_저장_{number}", type="primary", width="stretch"):
                    text = new_text.strip()
                    problem = check_text(text, checklist, skip_number=number)
                    if problem:
                        st.warning(problem)
                    else:
                        if text != row["항목"]:
                            row["항목"] = text
                            row["결과"] = ""  # 내용이 바뀌었으니 예전 점검 결과는 비운다
                            row["메모"] = ""
                        st.session_state.pop(EDITING_KEY, None)
                        st.rerun()
                if cancel_col.button("취소", key=f"편집_취소_{number}", width="stretch"):
                    st.session_state.pop(EDITING_KEY, None)
                    st.rerun()
            else:
                st.markdown(f"**{number}. {row['항목']}**")
                basis = row.get("근거") or "-"
                source = "직접 추가" if row.get("출처") == SOURCE_OWN else "AI"
                st.caption(f"근거: {basis} · 만든 곳: {source}")
                edit_col, delete_col, _ = st.columns([1, 1, 2])
                if edit_col.button("고치기", key=f"편집_고치기_{number}", width="stretch"):
                    st.session_state[EDITING_KEY] = number
                    st.rerun()
                if delete_col.button("지우기", key=f"편집_지우기_{number}", width="stretch"):
                    remember_number(number)
                    st.session_state[DELETED_KEY] = {"위치": index, "항목": checklist.pop(index)}
                    st.session_state.pop(EDITING_KEY, None)
                    st.rerun()

    # 항목 추가: 회사 자체 점검 항목을 넣는다 (근거는 비워 둠)
    with st.form("편집_추가", clear_on_submit=True):
        new_item = st.text_input(
            "항목 추가",
            max_chars=MAX_ITEM_LENGTH,
            placeholder="예: 소화기가 정해진 자리에 있고 압력이 정상인가",
        )
        if st.form_submit_button("+ 항목 추가", width="stretch"):
            text = new_item.strip()
            problem = check_text(text, checklist)
            if problem:
                st.warning(problem)
            else:
                checklist.append({
                    "번호": next_number(checklist),
                    "항목": text,
                    "근거": "",
                    "출처": SOURCE_OWN,
                    "결과": "",
                    "메모": "",
                })
                st.session_state.pop(DELETED_KEY, None)
                st.rerun()
