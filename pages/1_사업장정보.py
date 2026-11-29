"""1단계: 사업장 정보 입력 화면 (③ 화면)

여기서 받은 정보는 st.session_state["사업장"]에 담아 다음 단계 화면들이 꺼내 쓴다.
형식은 기능설계메모 v2의 데이터 약속을 따른다:
    {"업종": "건설업", "근로자수": 10, "주요작업": ["비계 위 외벽 보수", "자재 운반"]}
"""

import streamlit as st

from ai import interview as IV
from ai.checklist import clean_tasks, list_industries
from ai.common import logger

# 주요 작업 입력칸은 처음에 3개, "작업 추가"로 최대 10개까지 늘린다
START_TASK_ROWS = 3
MAX_TASK_ROWS = 10
EXAMPLES = ["예: 비계 위 외벽 보수", "예: 자재 운반", "작업을 하나 더 적어 주세요"]

st.set_page_config(page_title="1단계 사업장 정보", layout="centered")
st.title("1 / 6 · 사업장 정보")
st.progress(1 / 6)
st.write("사업장에 대해 알려 주세요. 이 정보로 관련 법령과 체크리스트를 찾아요.")

# 이미 입력한 적이 있으면 그 값을 다시 보여준다 (다른 단계에 갔다 와도 지워지지 않게)
saved = st.session_state.get("사업장", {})

# ---------------- 업종 ----------------
try:
    industries = list_industries()  # ① PM 설정 파일(설정/재해유형.json)에서 읽기만 한다
except (OSError, ValueError, KeyError, TypeError, AttributeError) as settings_error:
    logger.error(f"업종 설정 읽기 실패 | 오류종류={type(settings_error).__name__} | message={settings_error}")
    st.info("업종 목록을 읽지 못했어요. 관리자에게 알려 주세요. (관리자: 설정/재해유형.json을 확인해 주세요)")
    st.stop()

saved_industry = saved.get("업종")
industry = st.selectbox(
    "업종",
    industries,
    index=industries.index(saved_industry) if saved_industry in industries else 0,
)

# ---------------- 근로자 수 ----------------
workers = st.number_input(
    "근로자 수 (명)",
    min_value=1,
    max_value=100000,
    value=int(saved.get("근로자수", 10)),
    step=1,
)

# ---------------- 주요 작업 ----------------
st.markdown("**주요 작업**")
saved_tasks = saved.get("주요작업", [])
if "task_rows" not in st.session_state:
    st.session_state.task_rows = max(START_TASK_ROWS, len(saved_tasks))

tasks = []
for i in range(st.session_state.task_rows):
    tasks.append(
        st.text_input(
            f"주요 작업 {i + 1}",
            value=saved_tasks[i] if i < len(saved_tasks) else "",
            placeholder=EXAMPLES[i] if i < len(EXAMPLES) else "작업을 하나 더 적어 주세요",
            label_visibility="collapsed",
            key=f"task_{i}",
        )
    )

if st.session_state.task_rows < MAX_TASK_ROWS:
    if st.button("+ 작업 추가"):
        st.session_state.task_rows += 1
        st.rerun()
st.caption("하나 이상 적어야 다음으로 넘어갈 수 있어요.")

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
with st.form("청취_입력", clear_on_submit=True, border=True):
    left, right = st.columns(2)
    job = left.text_input("직군", placeholder="예: 하역 담당 (이름 대신)")
    day = right.date_input("면담일", value=None, format="YYYY-MM-DD")
    story = st.text_area("경험담", placeholder="언제·어디서·무엇을·어떻게·왜 (예: 하역장 입구에서 지게차가 갑자기 후진해 부딪힐 뻔함)")
    worker_note = st.text_input("근로자 의견", placeholder="예: 보행 통로를 따로 표시해 주면 좋겠음")
    rater_note = st.text_input("평가자 의견", placeholder="예: 통로 분리와 유도자 배치 검토")
    near_miss = st.radio("다칠 뻔한 일(아차사고)인가요?", [IV.YES, IV.NO], index=1, horizontal=True)
    added = st.form_submit_button("+ 청취 추가", width="stretch")
if added:
    new_record = {"기록번호": "", "직군": job, "면담일": day, "경험담": story,
                  "근로자 의견": worker_note, "평가자 의견": rater_note, "아차사고": near_miss}
    cleaned = IV.clean([*records, new_record])
    if len(cleaned) == len(records):
        st.warning("직군, 경험담, 의견 중 하나 이상 적어 주세요.")
    else:
        st.session_state["청취"] = records = cleaned

for i, r in enumerate(records):
    with st.container(border=True):
        text_col, button_col = st.columns([5, 1])
        mark = " · ⚠️ 아차사고" if r["아차사고"] == IV.YES else ""
        text_col.markdown(f"**{r['기록번호']}** · {r['직군'] or '직군 없음'} · {r['면담일'] or '면담일 없음'}{mark}")
        details = [f"경험담: {r['경험담']}" if r["경험담"] else "",
                   f"근로자 의견: {r['근로자 의견']}" if r["근로자 의견"] else "",
                   f"평가자 의견: {r['평가자 의견']}" if r["평가자 의견"] else ""]
        text_col.caption("  \n".join(d for d in details if d))
        if button_col.button("지우기", key=f"청취_지우기_{r['기록번호']}"):
            st.session_state["청취"] = [x for x in records if x["기록번호"] != r["기록번호"]]
            st.rerun()
if records:
    near = sum(1 for r in records if r["아차사고"] == IV.YES)
    st.caption(f"청취 {len(records)}건 (아차사고 {near}건). 다른 단계에 갔다 와도 남아 있어요.")
else:
    st.caption("면담 기록이 없으면 비워 두고 넘어가도 돼요.")

# ---------------- 저장하고 다음으로 ----------------
st.divider()
if st.button("다음: 관련 법령 보기", type="primary", width="stretch"):
    main_tasks = clean_tasks(tasks)  # 빈칸과 중복은 뺀다
    if not main_tasks:
        st.warning("주요 작업을 하나 이상 적어 주세요.")
    else:
        st.session_state["사업장"] = {
            "업종": industry,
            "근로자수": int(workers),
            "주요작업": main_tasks,
        }
        # 저장하면 바로 2단계 법령 화면으로 넘어간다 (② AI)
        st.switch_page("pages/2_관련법령.py")

st.caption("AI 결과는 참고용 초안입니다. 최종 판단은 사업주와 안전 전문가가 확인해 주세요.")
