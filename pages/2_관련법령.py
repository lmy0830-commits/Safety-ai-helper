"""2단계: 관련 법령 안내 화면 (② AI·배포)

1단계에서 저장한 st.session_state["사업장"]의 업종·주요 작업으로
설정/법령.json(① PM 법령 표)에서 관련 조항을 보여준다. AI는 쓰지 않는다.
법제처 Open API로 조문 본문을 불러오는 것은 4주차에 붙인다.
"""

import streamlit as st

from ai.common import logger
from ai.laws import needs_other_laws, unmatched_tasks, article_label, duty_notice, laws_for, load_laws

st.set_page_config(page_title="2단계 관련 법령", layout="centered")
st.title("2 / 6 · 관련 법령")
st.progress(2 / 6)
# 이 단계에서 하는 일 (모든 단계 같은 자리: 제목·진행 막대 바로 아래 한 줄, 11/22 결정)
st.write("우리 사업장에 적용되는 법령과 위험성평가 의무를 확인해요. 여기 나온 조항이 3단계 체크리스트와 5단계 판정의 근거가 돼요.")

site = st.session_state.get("사업장")
if not site:
    st.info("먼저 1단계에서 사업장 정보를 입력해 주세요.")
    st.page_link("pages/1_사업장정보.py", label="1단계 사업장 정보로 가기", icon="➡️")
    st.stop()

try:
    data = load_laws()
except (OSError, ValueError, KeyError, TypeError) as e:
    logger.error(f"법령 설정 읽기 실패 | 오류종류={type(e).__name__} | message={e}")
    st.info("법령 자료를 읽지 못했어요. 관리자에게 알려 주세요. (관리자: 설정/법령.json을 확인해 주세요)")
    st.stop()

# 근로자 수에 따른 위험성평가 의무·과태료 안내 (#52)
st.info("\n\n".join(duty_notice(site.get("근로자수"), site.get("업종"))), icon="📌")

st.write(f"**{site['업종']}**에서 주요 작업과 관련해 지켜야 할 산업안전보건 법령이에요.")
st.caption(f"입력한 주요 작업: {', '.join(site['주요작업'])}")
st.page_link("pages/1_사업장정보.py", label="사업장 정보 고치기", icon="✏️")


def law_table(rows: list[dict], with_task: bool):
    """조항 목록을 표로 보여준다. 원문 링크는 누르면 국가법령정보센터로 열린다."""
    table = []
    for r in rows:
        line = {}
        if with_task:
            line["관련"] = "⭐" if r.get("관련") else ""
            line["주요 작업"] = r.get("주요작업", "")
        line["조항"] = article_label(r)
        line["확인할 것" if with_task else "내용"] = r.get("사진판단포인트") or r.get("내용", "")
        line["원문"] = r.get("원문링크", "")
        table.append(line)
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={"원문": st.column_config.LinkColumn("원문", display_text="원문 보기")},
    )


rows = laws_for(site["업종"], site["주요작업"], data)
st.subheader("업종별 관련 조항")
# 목록에 없는 작업은 맞는 조항이 없다고 먼저 알린다 (#93)
missing = unmatched_tasks(site["업종"], site["주요작업"], data) if rows else []
if missing:
    st.info(
        f"입력한 작업 중 **{', '.join(missing)}**에 맞는 조항은 아직 목록에 없어요. "
        "지금은 건설업·제조업·시설관리(조경)의 대표 작업 조항만 들어 있어요. "
        "[국가법령정보센터](https://www.law.go.kr)에서 작업 이름으로 검색해 확인해 주세요.",
        icon="ℹ️",
    )
if needs_other_laws(site["주요작업"]):
    st.warning(
        "위험물·화약류·고압가스·화학물질을 다루는 작업은 산업안전보건 법령 말고도 "
        "「위험물안전관리법」, 「총포·도검·화약류 등의 안전관리에 관한 법률」, 「고압가스 안전관리법」, "
        "「화학물질관리법」 같은 법령을 따로 확인해야 해요. 이 앱은 산업안전보건 법령만 다뤄요."
    )
if rows:
    if any(r["관련"] for r in rows):
        st.caption("⭐ 표시는 입력한 주요 작업과 낱말이 겹치는 조항이에요.")
    law_table(rows, with_task=True)
else:
    st.info(f"'{site['업종']}'의 법령 자료는 아직 준비 중이에요. 아래 공통 법령을 참고해 주세요.")

with st.expander("모든 업종에 공통으로 해당하는 법령", expanded=not rows):
    law_table(data["공통"], with_task=False)

st.caption(
    f"법령 자료 확인일: {data.get('법령확인일', '-')} · 최신 조문은 원문 링크에서 꼭 확인해 주세요."
)

st.divider()
if st.button("다음: 체크리스트 만들기", type="primary", width="stretch"):
    st.switch_page("pages/3_체크리스트만들기.py")
st.caption("이 안내는 참고용입니다. 법적 판단은 전문가의 확인이 필요합니다.")
