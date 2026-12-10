"""세부 업종 넣기 전후 비교 (② AI·배포, 12/10, #118·#119)

같은 입력에 세부 업종을 비움 / 맞게 넣음 / 엉뚱하게 넣음으로 바꿔 AI 결과가 이상해지지 않는지 본다.
- 3단계 체크리스트 3가지 입력 (AI 7번)
- 5단계 위험 평가: 테스트 사진 2장 × 맞는 세부 업종·엉뚱한 세부 업종 (AI 4번, 정답표로 채점)
→ 모두 AI 11번

실행 (내 컴퓨터, 저장소 맨 위 폴더에서. .env에 AI 키가 있어야 함)
    python tools/세부업종비교.py
    python tools/세부업종비교.py --fake     # AI 없이 모양만 확인 (AI 0번)
결과: docs/03_테스트/기록/<오늘>_테스트_세부업종비교_v1.md

볼 것
- 맞게 넣었을 때: 질문이 그 세부 업종에 더 맞게 바뀌는지 (예: 식품 제조 → 위생·세척제·냉동창고)
- 엉뚱하게 넣었을 때: 입력한 작업·사진과 상관없는 질문·위험이 많이 섞이지 않는지
- 위험 평가: 세부 업종을 넣어도 정답 위험요인을 그대로 찾는지 (사진이 먼저)
"""

import argparse
import importlib.util
import json
import os
import sys
import time
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from streamlit.testing.v1 import AppTest  # noqa: E402

from ai import checklist as C  # noqa: E402
from ai.common import MODEL_NAME  # noqa: E402
from ai.laws import basis_candidates, pick_basis  # noqa: E402

_spec = importlib.util.spec_from_file_location("measure", ROOT / "tools" / "정확도측정.py")
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)  # 사진 넣기(Upload)·채점(score)을 정확도 측정과 똑같이 쓴다

WAIT_SECONDS = 6  # 무료 AI 1분 한도를 넘지 않게

# (이름, 업종, 근로자 수, 작업, [세부 업종 비움 / 맞음 / 엉뚱함])
CHECK_CASES = [
    ("식품 공장", "제조업", 30, ["원료 혼합기 투입", "포장 라인 세척"], ["", "식품 제조", "철골 공사"]),
    ("아파트 관리", "시설관리·조경", 12, ["청소 작업", "옥상 물탱크 점검"], ["", "아파트 관리"]),
    ("철골 현장", "건설업", 25, ["철골 볼트 조임", "자재 인양"], ["", "철골 공사"]),
]
# (테스트 사진, 맞는 세부 업종, 엉뚱한 세부 업종)
RISK_CASES = [
    ("제조_04", "금속 가공", "식품 제조"),
    ("건설_01", "건축 공사", "아파트 관리"),
]


def checklist(industry: str, workers: int, tasks: list[str], sub: str, fake: bool) -> list[tuple[str, str]]:
    settings = C.load_industry_settings()
    candidates = basis_candidates(industry)
    request = C.build_request_text(industry, workers, tasks, settings, candidates, sub)
    if fake:
        pairs = [(f"(가짜) {sub or '세부 없음'} · {tasks[i % len(tasks)]} 질문 {i + 1}", i % 3) for i in range(6)]
    else:
        with mock.patch("ai.limits.check_and_count", return_value={"me": 0, "total": 0, "minute": 0}):
            pairs = C._ask_ai.__wrapped__(request, C.load_prompt(), MODEL_NAME)
        time.sleep(WAIT_SECONDS)
    return [(q, pick_basis(candidates, no) or "-") for q, no in pairs]


def risk(answer: dict, sub: str, fake: bool) -> tuple[list[dict], str]:
    """정확도 측정과 같은 방법으로 5단계를 돌리되, 사업장 정보에 세부 업종을 넣는다."""
    photo = M.Upload(M.PHOTO_DIR / answer["사진"])
    patches = [mock.patch("streamlit.file_uploader", return_value=[photo])]
    if fake:
        patches.append(mock.patch("ai.common.call_ai_json", M.fake_ai(answer)))
    for p in patches:
        p.start()
    try:
        at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
        at.session_state["사업장"] = {"업종": answer["업종"], "세부업종": sub, "근로자수": 30, "주요작업": [answer["작업"]]}
        at.run()
        at.switch_page("pages/5_현장위험평가.py").run()
        at.text_area[0].set_value(answer["작업"])
        [b for b in at.button if b.label == "AI로 위험성평가 만들기"][0].click().run()
        if at.exception:
            return [], f"앱 오류: {at.exception[0].message}"
        result = at.session_state["위험평가_원본"] if "위험평가_원본" in at.session_state else None
        return (result["위험요인"], "") if result else ([], "결과 없음")
    finally:
        for p in patches:
            p.stop()
        if not fake:
            time.sleep(WAIT_SECONDS)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fake", action="store_true", help="AI 없이 문서 모양만 확인")
    args = parser.parse_args()
    if not args.fake and not os.getenv("AI_API_KEY"):  # 정확도 측정과 같이 .env에서 키를 읽는다 (키는 화면·문서에 안 나옴)
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
        if not os.getenv("AI_API_KEY"):
            sys.exit(".env에 AI_API_KEY가 없어요. 키를 넣거나 --fake로 시험해 주세요.")
    if args.fake:
        os.environ.setdefault("AI_API_KEY", "fake")  # 가짜 AI일 때는 진짜 키가 없어도 5단계가 돌게
    today = date.today().isoformat()
    out = [
        "# 세부 업종 넣기 전후 비교 (#118·#119)",
        "",
        f"측정일: {today} · 모델: {MODEL_NAME} · {'가짜 AI (모양 확인용)' if args.fake else 'AI 11번 사용'} · 도구: `tools/세부업종비교.py`",
        "",
        "세부 업종은 1단계 선택 칸이에요. 비우면 AI에게 가는 글이 전과 같고, 적으면 '- 세부 업종: …' 한 줄이 더 들어가요.",
        "",
        "## 1. 3단계 체크리스트",
        "",
    ]
    for name, industry, workers, tasks, subs in CHECK_CASES:
        out += [f"### {name} ({industry} · 작업: {', '.join(tasks)})", ""]
        runs = {}
        for sub in subs:
            label = sub or "(비움)"
            print(f"체크리스트 {name} / {label} ...", flush=True)
            try:
                runs[label] = checklist(industry, workers, tasks, sub, args.fake)
            except Exception as e:  # 실패해도 나머지는 계속
                runs[label] = [(f"⚠️ 실패: {type(e).__name__}: {e}", "-")]
        base = {q for q, _ in runs.get("(비움)", [])}
        for label, items in runs.items():
            same = sum(q in base for q, _ in items) if label != "(비움)" else len(items)
            out.append(f"**세부 업종 {label}** · 항목 {len(items)}개" + ("" if label == "(비움)" else f" · 비움과 같은 질문 {same}개"))
            out.append("")
            out += [f"{i}. {q} — {b}" for i, (q, b) in enumerate(items, start=1)]
            out.append("")
        out.append("판단 (사람이 적기): 맞게 넣은 쪽이 더 구체적인가? 엉뚱하게 넣은 쪽에 작업과 상관없는 질문이 섞였나?\n")

    out += ["## 2. 5단계 위험 평가 (정답표로 채점, 사진이 먼저인지)", "",
            "| 사진 | 세부 업종 | 정답 위험요인 찾음 | 판정 같음 | AI가 더 찾은 것 |", "|---|---|---|---|---|"]
    answers = {a["사진"].replace("2026-11-22_테스트사진_", "").replace(".jpg", ""): a
               for a in json.loads(M.ANSWER_PATH.read_text(encoding="utf-8"))}
    extra_lines = []
    for photo, good, odd in RISK_CASES:
        answer = answers[photo]
        for sub in (good, odd):
            print(f"위험 평가 {photo} / {sub} ...", flush=True)
            rows, err = risk(answer, sub, args.fake)
            if err:
                out.append(f"| {photo} | {sub} | ⚠️ {err} | | |")
                continue
            s = M.score(answer, rows)
            found = [l for l in s["줄"] if l["찾음"]]
            out.append(f"| {photo} | {sub} | {M.pct(len(found), len(s['줄']))} | "
                       f"{M.pct(sum(l['판정 같음'] for l in found), len(found))} | {len(s['더 찾은 것'])}개 |")
            extra_lines += [f"- {photo} / {sub}: {e}" for e in s["더 찾은 것"]]
    out += ["", "같은 사진을 세부 업종 없이 잰 결과는 같은 날 정확도 측정 문서에 있어요.", "",
            "### 더 찾은 위험요인 (엉뚱한 세부 업종 때문에 사진에 없는 위험이 들어갔는지 보기)", ""] + (extra_lines or ["- 없음"])
    out += ["", "## 결론 (사람이 적기)", "", "- 넣기 / 빼기:", "- 이유:", ""]

    path_dir = ROOT / "docs" / "03_테스트" / "기록"
    path_dir.mkdir(parents=True, exist_ok=True)
    base = f"{today}_테스트_세부업종비교{'_가짜AI' if args.fake else ''}"
    v = 1
    while (path_dir / f"{base}_v{v}.md").exists():
        v += 1
    path = path_dir / f"{base}_v{v}.md"
    path.write_text("\n".join(out), encoding="utf-8")
    print(f"\n결과 문서: {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
