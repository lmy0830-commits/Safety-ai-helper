"""TBM 일지 (작업 전 안전 회의) — 평가 뒤 현장 앱

오늘 작업과 조심할 것을 적는다. 조심할 것은 남은 조치(위험성평가 결과)에서 골라 넣을 수 있다.
현장 코드(QR)를 만들었으면 근로자가 휴대폰으로 오늘 조심할 것을 보고 '확인했어요'를 누를 수 있다.
현장 코드가 있으면 오늘 일지 저장 버튼이 '한국어로만 저장'(AI 안 씀)과 '다른 언어로도 저장'으로 나뉜다 (12/5).
'다른 언어로도 저장'은 근로자 화면 국기 6개 언어로 한 번에 번역한다 (AI 횟수 1번, 내용이 그대로면 다시 안 함).
근로자가 자기 언어를 국기로 고르므로 관리자는 언어를 고르지 않는다.
"""

import importlib
from datetime import date

import streamlit as st

import fieldai as AI
import fieldapp as FA
import ui

if not hasattr(AI, "translate_all"):  # 배포 서버가 예전 fieldai.py를 기억하고 있으면 새로 읽는다 (#123과 같은 이유)
    AI = importlib.reload(AI)

st.set_page_config(page_title="TBM 일지", layout="centered")
ui.inject_field()  # 목록·제목 모양만 (사이트 전체 디자인은 그대로)
FA.wait_until_ready()
data = FA.app()

st.html('<div class="ra-eyebrow">평가 뒤 현장 관리</div><h1 class="ra-h1">TBM 일지</h1>')
st.write("작업 전 5~10분 동안 오늘 작업과 조심할 것을 함께 확인해요. 위험성평가 결과를 근로자에게 알리는 기록이 돼요.")

day = st.date_input("날짜", value=FA.today(), format="YYYY-MM-DD", key="tbm_day", max_value=FA.today())
key = day.isoformat()
saved = data["tbm"].get(key, {})
# 12/6: 저장 전에 'QR 만들기'나 다른 메뉴에 갔다 오면 적던 것이 사라졌다 → 적는 중인 것을 따로 담아 둔다
draft = st.session_state.setdefault("tbm_draft", {}).setdefault(key, {})

work = st.text_area("오늘 작업", value=draft.get("work", saved.get("work", "")), key=f"tbm_work_{key}", height=80,
                    placeholder="예: 2번 라인 금형 교체, 오후 하역 3대", max_chars=300)

# 조심할 것: 남은 조치에서 고르기 + 직접 적기
todo = FA.open_actions()
suggest = [f"{a['hazard']} → {a['measure']}" if a.get("measure") else a["hazard"] for a in todo][:12]
picked = st.multiselect(
    "오늘 조심할 것 (남은 조치에서 고르기)", suggest,
    default=[x for x in draft.get("picked", saved.get("cautions", [])) if x in suggest], key=f"tbm_pick_{key}",
    placeholder="위험성평가에서 고쳐야 한다고 나온 것" if suggest else "남은 조치가 없어요",
)
typed = st.text_area(
    "직접 적기 (한 줄에 하나)", key=f"tbm_typed_{key}", height=90, max_chars=600,
    value=draft.get("typed", "\n".join(x for x in saved.get("cautions", []) if x not in suggest)),
    placeholder="예: 지게차 후진할 때 뒤에 서지 않기",
)
cautions = picked + [line.strip() for line in typed.splitlines() if line.strip()]

workers = st.number_input("참석 인원 (명)", min_value=0, max_value=999, value=int(draft.get("count", saved.get("count", 0))),
                          key=f"tbm_count_{key}", help="이름은 적지 않아요. 서명은 종이 참여 명단에 받아요.")
draft.update(work=work, picked=picked, typed=typed, count=int(workers))
# 근로자 화면(QR)용 번역: 오늘 일지이고 현장 코드가 있을 때만 저장 버튼이 둘로 나뉜다 (12/5)
# '한국어로만 저장'은 AI를 쓰지 않고, '다른 언어로도 저장'은 국기 6개 언어로 한 번에 번역한다 (AI 1번)
show_workers = bool(data["siteCode"]) and key == FA.today().isoformat()
src = [work.strip()] + cautions  # 첫 줄은 오늘 작업, 나머지는 조심할 것
has_trans = bool(saved.get("translations")) and saved.get("src") == src  # 이 내용으로 이미 번역해 둠
if show_workers:
    st.caption("외국인 근로자가 있으면 '다른 언어로도 저장'을 눌러 주세요. 근로자 화면에서 국기를 누르면 "
               "영어·베트남어·중국어·태국어·우즈베크어·일본어로 보여요. AI 번역이라 참고용이에요.")
    left, right = st.columns(2)
    ko_only = left.button("한국어로만 저장", width="stretch", key=f"tbm_save_ko_{key}")
    with_trans = right.button("다른 언어로도 저장", type="primary", width="stretch", key=f"tbm_save_all_{key}",
                              icon=":material/translate:")
    right.caption("이미 번역해 둔 내용이라 AI 사용 횟수가 차감되지 않아요" if has_trans
                  else "누르면 AI 사용 횟수 1번이 차감돼요")
else:
    ko_only = st.button("저장", type="primary", width="stretch", key=f"tbm_save_{key}")
    with_trans = False

if ko_only or with_trans:
    if not work.strip() and not cautions:
        st.warning("오늘 작업이나 조심할 것을 하나 이상 적어 주세요.")
    else:
        translations, note = {}, ""
        if with_trans and has_trans:
            translations = saved["translations"]  # 내용이 그대로면 다시 번역하지 않는다
        elif with_trans and cautions:
            try:
                with st.spinner("근로자 화면용으로 번역하는 중이에요…"):
                    done = AI.translate_all(src)
                translations = {c: {"work": t[0], "texts": t[1:]} for c, t in done.items()}
            except AI.AiProblem as e:
                note = f" · 번역은 못 했어요({e}) 근로자 화면에는 한국어로 보여요"
        tbm = {"work": work.strip(), "cautions": cautions, "count": int(workers), "src": src,
               "translations": translations, "savedAt": FA.now_text()}
        data["tbm"][key] = tbm
        FA.push_tbm(key, tbm)
        st.session_state["tbm_draft"].pop(key, None)  # 저장했으니 적던 것은 비운다
        st.session_state["_toast"] = "TBM 일지를 저장했어요" + (" · 근로자 화면에도 보여요" if data["siteCode"] else "") + note
        st.rerun()

if data["siteCode"]:
    st.caption(f"근로자 화면(QR)에서 오늘 '확인했어요'를 누른 사람: {FA.my_attend(key)}명")
else:
    st.page_link("pages/10_근로자제보.py", label="근로자가 휴대폰으로 보게 QR 만들기", icon=":material/qr_code_2:")

past = sorted((k for k in data["tbm"] if k != key), reverse=True)[:10]
if past:
    ui.band()
    ui.section("지난 TBM", f"{len(data['tbm'])}개")
    items = []
    for k in past:
        t = data["tbm"][k]
        d = date.fromisoformat(k)
        items.append({"t": t.get("work") or "작업 적지 않음", "s": " · ".join(t.get("cautions", [])[:2]) or "조심할 것 없음",
                      "r": f"{d.month}/{d.day} · {t.get('count', 0)}명"})
    ui.rows(items)
    st.caption("지난 날짜를 고르면 그날 일지를 보고 고칠 수 있어요.")
