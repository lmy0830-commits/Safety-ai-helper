"""1단계: 사업장 정보 입력 화면 (③ 화면)

여기서 받은 정보는 st.session_state["사업장"]에 담아 다음 단계 화면들이 꺼내 쓴다.
형식은 기능설계메모 v2의 데이터 약속을 따른다:
    {"업종": "건설업", "근로자수": 10, "주요작업": ["비계 위 외벽 보수", "자재 운반"]}
"""

import copy

import pandas as pd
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
# 다른 단계에 갔다 오면 표 칸이 처음으로 돌아가서, 그때만 저장해 둔 값으로 다시 채운다
if "청취_편집" not in st.session_state:
    st.session_state["청취_기준"] = copy.deepcopy(st.session_state.get("청취", []))
base = st.session_state["청취_기준"]
frame = pd.DataFrame(base, columns=IV.FIELDS)
frame["면담일"] = pd.to_datetime(frame["면담일"], errors="coerce").dt.date
edited = st.data_editor(
    frame,
    key="청취_편집",
    num_rows="dynamic",
    hide_index=True,
    width="stretch",
    column_config={
        "기록번호": st.column_config.TextColumn("기록번호", help="비우면 청취-01처럼 자동으로 붙어요"),
        "직군": st.column_config.TextColumn("직군", help="예: 하역 담당 (이름 대신)"),
        "면담일": st.column_config.DateColumn("면담일", format="YYYY-MM-DD"),
        "경험담": st.column_config.TextColumn("경험담", help="언제·어디서·무엇을·어떻게·왜", width="large"),
        "근로자 의견": st.column_config.TextColumn("근로자 의견"),
        "평가자 의견": st.column_config.TextColumn("평가자 의견"),
        "아차사고": st.column_config.SelectboxColumn("아차사고", options=[IV.YES, IV.NO], default=IV.NO),
    },
)
st.session_state["청취"] = IV.clean(edited.to_dict("records"))
if st.session_state["청취"]:
    near = sum(1 for r in st.session_state["청취"] if r["아차사고"] == IV.YES)
    st.caption(f"청취 {len(st.session_state['청취'])}건 저장됨 (아차사고 {near}건). 표 아래 + 를 눌러 더 넣을 수 있어요.")
else:
    st.caption("표 아래 + 를 눌러 면담 기록을 넣어요. 없으면 비워 두세요.")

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
