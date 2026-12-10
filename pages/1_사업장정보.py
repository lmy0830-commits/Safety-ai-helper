"""1단계: 사업장 정보 입력 화면 (③ 화면)

여기서 받은 정보는 st.session_state["사업장"]에 담아 다음 단계 화면들이 꺼내 쓴다.
형식은 기능설계메모 v2의 데이터 약속을 따른다:
    {"업종": "건설업", "근로자수": 10, "주요작업": ["비계 위 외벽 보수", "자재 운반"],
     "작업상세": [{"작업", "하는 일", "설비·장비", "물질", "직접"}]}   (12/1 추가, ai/tasks.py)
"""

from datetime import date

import streamlit as st

import fieldapp as FA
from ai import interview as IV
from ai import tasks as TK
from ai.checklist import list_industries
from ai.common import logger

st.set_page_config(page_title="1단계 사업장 정보", layout="centered")
st.title("1 / 6 · 사업장 정보")
st.progress(1 / 6)
st.write("사업장에 대해 알려 주세요. 이 정보로 관련 법령과 체크리스트를 찾아요.")
st.caption("ℹ️ 새로고침하거나 창을 닫으면 1~6단계에 입력한 내용은 지워져요. 6단계에서 '평가 마치고 조치 목록 만들기'를 누른 결과와 조치·TBM은 이 기기에 저장돼요.")  # 12/4 테스트: 단계를 오가면 기록이 사라질 수 있다는 안내

# 이미 입력한 적이 있으면 그 값을 다시 보여준다 (다른 단계에 갔다 와도 지워지지 않게)
saved = st.session_state.get("사업장", {})

# ---------------- 업종 ----------------
try:
    industries = list_industries()  # ① PM 설정 파일(설정/재해유형.json)에서 읽기만 한다
except (OSError, ValueError, KeyError, TypeError, AttributeError) as settings_error:
    logger.error(f"업종 설정 읽기 실패 | 오류종류={type(settings_error).__name__} | message={settings_error}")
    st.info("업종 목록을 읽지 못했어요. 관리자에게 알려 주세요. (관리자: 설정/재해유형.json을 확인해 주세요)")
    st.stop()

# 저장 전에 다른 단계에 갔다 와도 고른 업종이 남게 한다 (업종이 바뀌면 작업 버튼 목록도 바뀌므로)
if st.session_state.get("업종_입력_기준") != saved:
    st.session_state["업종_입력"] = saved.get("업종")
    st.session_state["근로자수_입력"] = int(saved.get("근로자수", 10))
    st.session_state["세부업종_입력"] = saved.get("세부업종", "")
    st.session_state["업종_입력_기준"] = saved
saved_industry = st.session_state.get("업종_입력")
industry = st.selectbox(
    "업종",
    industries,
    index=industries.index(saved_industry) if saved_industry in industries else 0,
)
st.session_state["업종_입력"] = industry
# 12/10 실무자 의견(#118·#119 "업종이 너무 넓다"): 세부 업종은 선택. AI 체크리스트·위험 평가와 엑셀에 같이 넘긴다.
# 2단계 법령 목록과 판정 기준은 위의 큰 업종 그대로 쓴다. 비워 두면 AI에게 가는 글이 전과 똑같다.
sub_industry = st.text_input(
    "세부 업종 (선택)",
    value=st.session_state.get("세부업종_입력", saved.get("세부업종", "")),
    max_chars=30,
    placeholder="예: 식품 제조, 아파트 관리, 철골 공사",
    help="적으면 AI가 체크리스트와 위험 평가를 업종에 더 맞게 만들어요. 법령 목록은 위 업종 기준이에요.",
).strip()
st.session_state["세부업종_입력"] = sub_industry

# ---------------- 근로자 수 ----------------
workers = st.number_input(
    "근로자 수 (명)",
    min_value=1,
    max_value=100000,
    value=int(st.session_state.get("근로자수_입력", saved.get("근로자수", 10))),  # 12/6: 저장 전에 다른 단계 갔다 와도 남게
    step=1,
)
st.session_state["근로자수_입력"] = int(workers)

# ---------------- 주요 작업: 고르기 + 자세히 적기 (12/1 결정, ② AI·배포) ----------------
st.markdown("**어떤 작업을 평가할까요?**")
options = TK.load_options()  # 설정/업종별작업.json (업종별 자주 하는 작업)
preset = TK.option_names(options, industry)

# 다른 단계에 갔다 와도 적던 내용이 남게 따로 담아 둔다.
# 다른 화면(예시로 체험하기 등)이 사업장 정보를 바꿨으면 그걸 다시 읽는다.
if st.session_state.get("작업_입력_기준") != saved or "작업_입력" not in st.session_state:
    st.session_state["작업_입력"] = TK.rows_from_site(saved)
    st.session_state["작업_입력_기준"] = saved
    st.session_state["작업버튼_번호"] = st.session_state.get("작업버튼_번호", 0) + 1
rows = st.session_state["작업_입력"]

if preset:
    picked = st.pills(
        f"① {industry}에서 자주 하는 작업 — 눌러서 고르세요 (여러 개 가능)",
        preset,
        selection_mode="multi",
        default=[r[TK.NAME] for r in rows if r[TK.NAME] in preset],
        key=f"작업버튼_{industry}_{st.session_state['작업버튼_번호']}",
    )
    rows = TK.merge_selection(rows, picked or [], preset)
else:
    st.caption("이 업종은 아직 버튼 목록이 없어요. 아래에 직접 적어 주세요.")

with st.form("작업_직접추가", clear_on_submit=True, border=False):
    left, right = st.columns([4, 1], vertical_alignment="bottom")
    typed = left.text_input("목록에 없는 작업 직접 적기", placeholder="예: 원료 혼합기 투입")
    if right.form_submit_button("+ 추가", width="stretch") and typed.strip():
        if len(rows) >= TK.MAX_TASKS:
            st.warning(f"작업은 {TK.MAX_TASKS}개까지 넣을 수 있어요.")
        else:
            rows = TK.clean_rows([*rows, TK.new_row(typed, custom=True)])

if rows:
    st.markdown("② 고른 작업을 자세히 적어 주세요")
    st.caption("자세히 적을수록 AI가 위험을 더 정확히 찾아요. 이름·회사 내부 문서 번호는 적지 마세요.")
    for i, row in enumerate(rows):
        hints = TK.hints_for(options, industry, row[TK.NAME])
        with st.container(border=True):
            head, button = st.columns([5, 1], vertical_alignment="center")
            head.markdown(f"**{row[TK.NAME]}**" + (" · 직접 적음" if row["직접"] else ""))
            if row["직접"] and button.button("지우기", key=f"작업_지우기_{row[TK.NAME]}"):
                rows = [r for r in rows if r[TK.NAME] != row[TK.NAME]]
                st.session_state["작업_입력"] = rows
                st.rerun()
            row["하는 일"] = st.text_input(
                TK.LABELS["하는 일"], value=row["하는 일"], placeholder=hints["하는 일"],
                key=f"작업_하는일_{row[TK.NAME]}",
            )
            a, b = st.columns(2)
            row["설비·장비"] = a.text_input(
                TK.LABELS["설비·장비"], value=row["설비·장비"], placeholder=hints["설비·장비"],
                key=f"작업_설비_{row[TK.NAME]}",
            )
            row["물질"] = b.text_input(
                TK.LABELS["물질"], value=row["물질"], placeholder=hints["물질"],
                key=f"작업_물질_{row[TK.NAME]}",
            )
    empty = TK.missing_detail(rows)
    if empty:
        st.warning(f"'{', '.join(empty)}'의 할 일이 비어 있어요. 자세히 적을수록 AI가 위험을 더 정확히 찾아요.", icon="💡")
st.session_state["작업_입력"] = rows
st.caption("하나 이상 골라야 다음으로 넘어갈 수 있어요.")

# ---------------- 근로자 청취 (선택, #53 / ② AI·배포가 11/29에 넣음) ----------------
st.divider()
st.markdown("**근로자 청취 (선택)**")
st.caption(
    "근로자와 면담한 내용을 적어 주세요. 다칠 뻔한 일(아차사고)은 5단계 위험성평가에 꼭 들어가요. "
    "서명은 종이 면담 기록지에만 받아요."
)
st.warning("이름·병명·치료 내용은 입력하지 마세요.", icon="⚠️")
records = st.session_state.setdefault("청취", [])

# 하나씩 적고 "청취 추가"를 누르면 아래 목록에 쌓인다 (표 칸 편집은 휴대폰·처음 쓰는 사람에게 어려워서 입력 칸으로)
# 12/4 테스트: 칸만 채우고 버튼을 안 누르면 저장이 안 되는데 사라진 것처럼 보여서, 버튼 위에 분명히 적는다
st.markdown("**다 적은 뒤 '이 청취 저장하기'를 눌러야 저장돼요.** 누르지 않고 다른 단계로 가면 적은 내용이 사라져요.")
with st.form("청취_입력", clear_on_submit=True, border=True):
    left, right = st.columns(2)
    job = left.text_input("직군", placeholder="예: 하역 담당 (이름 대신)")
    day = right.date_input("면담일", value=None, format="YYYY-MM-DD")
    story = st.text_area("경험담", placeholder="언제·어디서·무엇을·어떻게·왜 (예: 하역장 입구에서 지게차가 갑자기 후진해 부딪힐 뻔함)")
    worker_note = st.text_input("근로자 의견", placeholder="예: 보행 통로를 따로 표시해 주면 좋겠음")
    rater_note = st.text_input("평가자 의견", placeholder="예: 통로 분리와 유도자 배치 검토")
    near_miss = st.radio("다칠 뻔한 일(아차사고)인가요?", [IV.YES, IV.NO], index=1, horizontal=True)
    added = st.form_submit_button("+ 이 청취 저장하기", width="stretch")
if added:
    new_record = {"기록번호": "", "직군": job, "면담일": day, "경험담": story,
                  "근로자 의견": worker_note, "평가자 의견": rater_note, "아차사고": near_miss}
    cleaned = IV.clean([*records, new_record])
    if len(cleaned) == len(records):
        st.warning("직군, 경험담, 의견 중 하나 이상 적어 주세요.")
    else:
        st.session_state["청취"] = records = cleaned

editing = st.session_state.get("청취_수정중")  # 고치고 있는 기록번호 (12/8: 저장한 뒤에 고칠 수 없던 것)


def _start_edit(number: str) -> None:
    st.session_state["청취_수정중"] = number
    st.session_state["청취_수정_회차"] = st.session_state.get("청취_수정_회차", 0) + 1  # 칸을 지금 내용으로 새로 채운다


def _stop_edit() -> None:
    st.session_state.pop("청취_수정중", None)


for i, r in enumerate(records):
    with st.container(border=True):
        if r["기록번호"] == editing:
            # 고치기: 저장할 때와 같은 칸에 지금 내용을 채워 보여준다. 기록번호는 그대로 둔다
            k = f"{r['기록번호']}_{st.session_state.get('청취_수정_회차', 0)}"
            with st.form(f"청취_수정_{k}", border=False):
                st.markdown(f"**{r['기록번호']} 고치기**")
                left, right = st.columns(2)
                e_job = left.text_input("직군", value=r["직군"], placeholder="예: 하역 담당 (이름 대신)", key=f"청취수정_직군_{k}")
                e_day = right.date_input("면담일", value=date.fromisoformat(r["면담일"]) if r["면담일"] else None,
                                         format="YYYY-MM-DD", key=f"청취수정_면담일_{k}")
                e_story = st.text_area("경험담", value=r["경험담"], key=f"청취수정_경험담_{k}")
                e_worker = st.text_input("근로자 의견", value=r["근로자 의견"], key=f"청취수정_근로자_{k}")
                e_rater = st.text_input("평가자 의견", value=r["평가자 의견"], key=f"청취수정_평가자_{k}")
                e_near = st.radio("다칠 뻔한 일(아차사고)인가요?", [IV.YES, IV.NO],
                                  index=0 if r["아차사고"] == IV.YES else 1, horizontal=True,
                                  key=f"청취수정_아차_{k}")
                save_col, cancel_col = st.columns(2)
                saved_edit = save_col.form_submit_button("고친 내용 저장", type="primary", width="stretch")
                cancel_col.form_submit_button("취소", width="stretch", on_click=_stop_edit)
            if saved_edit:
                changed = {"기록번호": r["기록번호"], "직군": e_job, "면담일": e_day, "경험담": e_story,
                           "근로자 의견": e_worker, "평가자 의견": e_rater, "아차사고": e_near}
                fixed = IV.clean([changed])
                if not fixed:
                    st.warning("직군, 경험담, 의견 중 하나 이상 적어 주세요. 이 기록을 없애려면 취소한 뒤 '지우기'를 눌러 주세요.")
                else:
                    st.session_state["청취"] = [fixed[0] if x["기록번호"] == r["기록번호"] else x for x in records]
                    _stop_edit()
                    st.rerun()
            continue
        text_col, button_col = st.columns([4, 2], vertical_alignment="center")
        mark = " · ⚠️ 아차사고" if r["아차사고"] == IV.YES else ""
        text_col.markdown(f"**{r['기록번호']}** · {r['직군'] or '직군 없음'} · {r['면담일'] or '면담일 없음'}{mark}")
        details = [f"경험담: {r['경험담']}" if r["경험담"] else "",
                   f"근로자 의견: {r['근로자 의견']}" if r["근로자 의견"] else "",
                   f"평가자 의견: {r['평가자 의견']}" if r["평가자 의견"] else ""]
        text_col.caption("  \n".join(d for d in details if d))
        buttons = button_col.container(horizontal=True, horizontal_alignment="right", gap="small")
        buttons.button("수정하기", key=f"청취_수정버튼_{r['기록번호']}", on_click=_start_edit, args=(r["기록번호"],))
        if buttons.button("지우기", key=f"청취_지우기_{r['기록번호']}"):
            if editing == r["기록번호"]:
                _stop_edit()
            st.session_state["청취"] = [x for x in records if x["기록번호"] != r["기록번호"]]
            st.rerun()
if records:
    near = sum(1 for r in records if r["아차사고"] == IV.YES)
    st.caption(f"청취 {len(records)}건 (아차사고 {near}건). 다른 단계에 갔다 와도 남아 있어요.")
else:
    st.caption("면담 기록이 없으면 비워 두고 넘어가도 돼요.")

# ---------------- 저장하고 다음으로 ----------------
st.divider()
if FA.strict_on():  # 12/4: 설정 · 백업에서 켜 둔 판정 기준
    st.caption("설정 · 백업에서 '엄격하게 판정하기'를 켜 두었어요. 5단계에서 위험성을 더 높게 판정해요.")
if st.button("다음: 관련 법령 보기", type="primary", width="stretch"):
    detail_rows = TK.clean_rows(st.session_state["작업_입력"])
    if not detail_rows:
        st.warning("작업을 하나 이상 골라 주세요.")
    else:
        new_site = {
            "업종": industry,
            "세부업종": sub_industry,
            "근로자수": int(workers),
            "주요작업": [r[TK.NAME] for r in detail_rows],
            "작업상세": detail_rows,
        }
        st.session_state["사업장"] = new_site
        st.session_state["작업_입력_기준"] = new_site
        st.session_state["업종_입력_기준"] = new_site
        # 저장하면 바로 2단계 법령 화면으로 넘어간다 (② AI)
        st.switch_page("pages/2_관련법령.py")

st.caption("AI 결과는 참고용 초안입니다. 최종 판단은 사업주와 안전 전문가가 확인해 주세요.")
