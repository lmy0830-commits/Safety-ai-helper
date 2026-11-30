"""체크리스트 지시문 전후 비교 (② AI·배포, #93)

같은 사업장 정보를 지시문 v2와 v3로 각각 만들어, 질문이 입력한 작업에 맞게 바뀌었는지 비교한다.
입력 3가지: 위험물(화약류) 운반·보관 / 건설 기본 / 제조 기본 → AI 6번 사용

실행 (내 컴퓨터, 저장소 맨 위 폴더에서. .env에 AI 키가 있어야 함)
    python tools/체크리스트비교.py
    python tools/체크리스트비교.py --fake     # AI 없이 모양만 확인 (AI 0번)
결과: docs/03_테스트/기록/<오늘>_테스트_체크리스트지시문비교_v2v3_v1.md
"""

import argparse
import os
import sys
import time
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from ai import checklist as C  # noqa: E402
from ai.common import MODEL_NAME  # noqa: E402
from ai.laws import basis_candidates, pick_basis  # noqa: E402

PROMPTS = ["체크리스트_v2.md", "체크리스트_v3.md"]
CASES = [
    ("위험물", "제조업", 20, ["화약류 운반", "화약류 보관"]),
    ("건설 기본", "건설업", 10, ["비계 위 외벽 도장", "자재 인양"]),
    ("제조 기본", "제조업", 30, ["지게차 하역", "컨베이어 포장"]),
]
WAIT_SECONDS = 6  # 무료 AI 1분 한도를 넘지 않게


def run(prompt_name: str, industry: str, workers: int, tasks: list[str], fake: bool) -> list[tuple[str, str]]:
    """(질문, 근거) 목록. 근거가 없으면 '-'"""
    settings = C.load_industry_settings()
    candidates = basis_candidates(industry)
    request = C.build_request_text(industry, workers, tasks, settings, candidates)
    if fake:
        pairs = [(f"(가짜) {tasks[i % len(tasks)]} 질문 {i + 1}", i % 3) for i in range(8)]
    else:
        prompt = C.load_prompt(ROOT / "ai" / "프롬프트" / prompt_name)
        with mock.patch("ai.limits.check_and_count", return_value={"me": 0, "total": 0, "minute": 0}):  # 앱 사용 횟수 한도는 이 도구에 안 씀
            pairs = C._ask_ai.__wrapped__(request, prompt, MODEL_NAME)
        time.sleep(WAIT_SECONDS)
    return [(q, pick_basis(candidates, no) or "-") for q, no in pairs]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fake", action="store_true", help="AI 없이 문서 모양만 확인")
    args = parser.parse_args()

    today = date.today().isoformat()
    lines = [
        "# 체크리스트 지시문 v2 → v3 비교 (#93)",
        "",
        f"측정일: {today} · 모델: {MODEL_NAME} · {'가짜 AI (모양 확인용)' if args.fake else 'AI 6번 사용'} · 도구: `tools/체크리스트비교.py`",
        "",
        "v3에서 바뀐 점: 입력한 주요 작업이 기준, 항목 3분의 2 이상을 그 작업에 맞게, 작업에서 날 사고는 AI가 직접 생각,",
        "근거 후보에 맞추려고 질문을 바꾸지 않음(맞는 조항이 없으면 근거 '-').",
        "",
        "**볼 것**: 위험물 입력에서 화기·정전기·보관·누출 같은 질문이 나오는지, 건설·제조 기본은 나빠지지 않았는지.",
        "",
        "| 입력 | 지시문 | 항목 수 | 근거 '-' 수 |",
        "|---|---|---|---|",
    ]
    detail = []
    for name, industry, workers, tasks in CASES:
        for prompt_name in PROMPTS:
            version = prompt_name.replace("체크리스트_", "").replace(".md", "")
            print(f"{name} / {version} ...", flush=True)
            try:
                items = run(prompt_name, industry, workers, tasks, args.fake)
            except Exception as e:  # 실패해도 나머지는 계속
                print(f"  실패: {type(e).__name__}: {e}", flush=True)
                lines.append(f"| {name} | {version} | 실패 | - |")
                detail.append(f"\n### {name} · {version}\n\n실패: {type(e).__name__}\n")
                continue
            no_basis = sum(1 for _, b in items if b == "-")
            lines.append(f"| {name} | {version} | {len(items)} | {no_basis} |")
            rows = "\n".join(f"| {i} | {q} | {b} |" for i, (q, b) in enumerate(items, start=1))
            detail.append(
                f"\n### {name} · {version}\n\n{industry} · {workers}명 · 주요 작업: {', '.join(tasks)}\n\n"
                f"| 번호 | 항목 | 근거 |\n|---|---|---|\n{rows}\n"
            )
    lines.append("\n## 항목 전체")
    lines.extend(detail)
    lines.append("\n## 판단 (사람이 채움)\n\n- 위험물: \n- 건설 기본: \n- 제조 기본: \n")

    suffix = "_가짜AI" if args.fake else ""
    out = ROOT / "docs" / "03_테스트" / "기록" / f"{today}_테스트_체크리스트지시문비교_v2v3{suffix}_v1.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n저장: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
