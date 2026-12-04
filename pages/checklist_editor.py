"""체크리스트 항목 편집 (③ 화면) — 3단계 화면에서 불러 쓴다.

3단계에서 "항목 편집하기" 스위치를 켜면 이 화면이 나온다.
항목을 고치고, 지우고(바로 되돌리기 가능), 회사에서 쓰는 항목을 더 넣을 수 있다.

약속:
    - 번호는 항상 1부터 차례대로다. 항목을 지우면 뒤 항목 번호가 하나씩 앞당겨진다.
      [5단계 연결할 때 주의 (#58)] 5단계를 한 뒤에 3단계에서 항목을 지우면 번호가 바뀐다.
      그래서 5단계 "관련체크리스트"는 번호만 믿지 말고 항목 글로 찾는 게 안전하다.
      (같은 항목 글은 두 번 못 넣게 막아 두어서 글로 찾으면 하나만 나온다)
    - 근거는 아무 글이나 적지 않고, 2단계 법령 표(설정/법령.json)에 있는 그 업종 조항 중에서 고른다.
      3단계 AI 체크리스트와 같은 약속이다. 맞는 조항이 없으면 "근거 없음"(빈칸)으로 둔다.
    - 직접 넣은 항목은 출처를 "자체"로 적는다 (기능설계메모 v2).
    - 항목 글을 고치면 내용이 달라진 것이라, 4단계에서 고른 결과와 메모를 비운다.

이 파일은 메뉴에 나오는 화면이 아니라서 app.py의 PAGES에는 넣지 않는다.
"""

import streamlit as st

from ai import other_laws as OL
from ai.laws import basis_candidates

MAX_ITEM_LENGTH = 200  # 항목 한 줄에 너무 긴 글이 들어가지 않게
SOURCE_OWN = "자체"  # 기능설계메모 v2 약속: 출처는 "AI생성" 또는 "자체"
NO_BASIS = "근거 없음"
DIRECT = "직접 적기"  # 12/4: 회사 안전수칙 등 목록에 없는 근거를 직접 적을 수 있게

# 고르는 칸에서만 법 이름을 짧게 보여준다 (휴대폰에서 잘려 보여서, 12/4). 저장되는 값은 원래 이름 그대로.
SHORT_NAMES = [
    ("산업안전보건기준에 관한 규칙", "안전보건규칙"),
    ("산업안전보건법 시행규칙", "산안법 시행규칙"),
    ("산업안전보건법 시행령", "산안법 시행령"),
    ("산업안전보건법", "산안법"),
    ("사업장 위험성평가에 관한 지침(고시)", "위험성평가 지침"),
    ("중대재해 처벌 등에 관한 법률 시행령", "중대재해처벌법 시행령"),
    ("중대재해 처벌 등에 관한 법률", "중대재해처벌법"),
    ("화재의 예방 및 안전관리에 관한 법률", "화재예방법"),
    (" (조항은 원문에서 확인)", ""),
]


def short_label(label: str) -> str:
    for long, short in SHORT_NAMES:
        label = label.replace(long, short)
    return label

# 편집 중인 상태를 적어 두는 칸 이름
EDITING_KEY = "편집_수정중"  # 지금 고치고 있는 항목의 번호
DELETED_KEY = "편집_지운항목"  # 방금 지운 항목 (되돌리기용)


def reset_editor_state() -> None:
    """체크리스트를 새로 만들 때 편집 중이던 상태를 지운다."""
    st.session_state.pop(EDITING_KEY, None)
    st.session_state.pop(DELETED_KEY, None)


def renumber(items: list) -> None:
    """지우거나 되돌린 뒤 번호를 1부터 다시 매긴다."""
    for number, row in enumerate(items, start=1):
        row["번호"] = number


def basis_options(industry, current: str = "", site: dict | None = None) -> list:
    """근거로 고를 수 있는 조항 목록. 맨 앞은 "근거 없음", 맨 끝은 "직접 적기".
    3단계 AI와 같은 후보: 업종 조항 + 공통 조항 + 작업에 맞는 다른 법(고압가스·소방 등, 12/4 추가).
    지금 붙어 있는 근거가 목록에 없으면(업종을 바꾼 경우, 직접 적은 경우 등) 지워지지 않게 그것도 넣는다."""
    try:
        labels = [row["조항"] for row in basis_candidates(industry, others=OL.suggest(site))]
    except (OSError, ValueError, KeyError, TypeError):
        labels = []  # 법령 설정을 못 읽어도 편집은 되게 한다
    if current and current not in labels:
        labels.insert(0, current)
    return [NO_BASIS] + labels + [DIRECT]


def pick_basis(label: str, options: list, current: str, key: str) -> str:
    """근거 고르기 칸. 고른 조항 이름을 돌려준다 ("근거 없음"이면 빈칸)."""
    chosen = st.selectbox(
        label,
        options,
        index=options.index(current) if current in options else 0,
        key=key,
        format_func=short_label,
        help="2단계 법령 표에 있는 조항 중에서 골라요. 목록에 없으면 맨 아래 '직접 적기'를 골라 적어 주세요.",
    )
    if chosen == DIRECT:
        typed = st.text_input("근거 직접 적기", max_chars=100, key=f"{key}_직접",
                              placeholder="예: 회사 안전보건관리규정 제12조")
        return typed.strip()
    return "" if chosen == NO_BASIS else chosen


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


def show_checklist_editor(checklist: list, industry=None, site: dict | None = None, on_done=None) -> None:
    """체크리스트(list)를 그 자리에서 고친다. 바뀐 내용은 같은 목록에 바로 저장된다.
    industry: 업종 이름. 근거 고르기 목록을 그 업종 조항으로 보여준다.
    site: 1단계 사업장 정보 (작업에 맞는 다른 법을 근거 후보에 넣을 때). on_done: 맨 아래 '편집 마치기'를 누르면 부를 함수."""
    st.caption("항목을 고치거나 지울 수 있고, 맨 아래에서 회사에서 쓰는 항목을 더 넣을 수 있어요. 고친 내용은 바로 저장돼요.")

    # 방금 지운 항목이 있으면 되돌릴 수 있게 한다 (잘못 누른 경우)
    deleted = st.session_state.get(DELETED_KEY)
    if deleted:
        info_col, undo_col = st.columns([3, 1], vertical_alignment="center")
        info_col.info(f"\"{deleted['항목']['항목']}\" 항목을 지웠어요.")
        if undo_col.button("되돌리기", width="stretch"):
            checklist.insert(min(deleted["위치"], len(checklist)), deleted["항목"])
            renumber(checklist)
            st.session_state.pop(DELETED_KEY, None)
            st.rerun()

    editing = st.session_state.get(EDITING_KEY)  # 지금 고치고 있는 항목의 번호 (없으면 None)

    for index, row in enumerate(checklist):
        number = row["번호"]
        with st.container(border=True):
            if number == editing:
                # 고치는 중: 항목 글 칸, 근거 고르기, 저장·취소 버튼
                new_text = st.text_area(
                    f"{number}번 항목",
                    value=row["항목"],
                    max_chars=MAX_ITEM_LENGTH,
                    key=f"편집_글_{number}",
                )
                current_basis = row.get("근거", "")
                new_basis = pick_basis(
                    "근거",
                    basis_options(industry, current_basis, site),
                    current_basis,
                    key=f"편집_근거_{number}",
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
                        row["근거"] = new_basis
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
                    st.session_state[DELETED_KEY] = {"위치": index, "항목": checklist.pop(index)}
                    renumber(checklist)  # 뒤 항목 번호를 하나씩 앞당긴다
                    st.session_state.pop(EDITING_KEY, None)
                    st.rerun()

    # 항목 추가: 회사 자체 점검 항목을 넣는다
    with st.form("편집_추가", clear_on_submit=True):
        new_item = st.text_input(
            "항목 추가",
            max_chars=MAX_ITEM_LENGTH,
            placeholder="예: 소화기가 정해진 자리에 있고 압력이 정상인가",
        )
        options = basis_options(industry, "", site)
        new_basis = pick_basis("근거", options[:-1], "", key="편집_추가_근거")  # 입력 칸 안이라 '직접 적기'는 아래 칸으로
        typed_basis = st.text_input("근거 직접 적기 (목록에 없을 때)", max_chars=100, key="편집_추가_근거_직접",
                                    placeholder="예: 회사 안전보건관리규정 제12조")
        if st.form_submit_button("+ 항목 추가", width="stretch"):
            text = new_item.strip()
            problem = check_text(text, checklist)
            if problem:
                st.warning(problem)
            else:
                checklist.append({
                    "번호": len(checklist) + 1,
                    "항목": text,
                    "근거": typed_basis.strip() or new_basis,
                    "출처": SOURCE_OWN,
                    "결과": "",
                    "메모": "",
                })
                st.session_state.pop(DELETED_KEY, None)
                st.rerun()

    # 12/4: 긴 목록 맨 아래에서 위로 올라가지 않고 바로 편집을 마칠 수 있게
    if on_done:
        st.button("편집 마치기", type="primary", width="stretch", on_click=on_done, key="편집_마치기")
