"""정확도 측정 (이슈 #20, ② AI·배포)

① PM의 정답표(테스트자료/2026-11-22_정답표_v1.json)로 5단계 AI가 위험요인을 얼마나 맞히는지 잰다.
앱 화면(5단계)을 그대로 실행해서 사진 + 작업 이름을 넣고 "AI로 위험성평가 만들기"를 누른 결과를 채점한다.

채점 (정답표 문서의 채점 방법)
  ① 찾음: 정답 위험요인과 같은 재해유형을 AI가 찾았는지
  ② 판정 같음: 찾은 것의 위험성(상·중·하)이 정답과 같은지
     정답 위험성은 정답의 "안전조치 상태 × 다치면"을 지금 판정표(ai/judgment.py)로 다시 계산한다 (#51 반영)
  정답에 없는 위험요인을 AI가 더 찾으면 틀린 것으로 보지 않고 따로 센다.

실행 (내 컴퓨터, 저장소 맨 위 폴더에서. .env에 AI 키가 있어야 함)
  python tools/정확도측정.py            # 정확도 시험용 15장 (AI 15번 사용)
  python tools/정확도측정.py --all      # 시연용 국가유산 6장까지 21장 (AI 21번)
  python tools/정확도측정.py --fake     # AI 없이 채점 프로그램만 시험 (정답을 그대로 돌려주는 가짜 AI)
  python tools/정확도측정.py --only 건설_05,제조_02   # 고른 사진만 (실패한 사진 다시 할 때)
  python tools/정확도측정.py --prompt 위험평가_v1.md  # 이전 지시문으로 (같은 날 v1·v2 비교할 때)
결과: docs/03_테스트/기록/<오늘>_테스트_정확도측정_v1.md (이미 있으면 _v2, _v3 …)
AI 한도: 1분에 12번을 넘지 않게 사진 사이에 6초씩 쉰다.
"""

import argparse
import json
import logging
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

from ai import judgment as J  # noqa: E402

ANSWER_PATH = ROOT / "테스트자료" / "2026-11-22_정답표_v1.json"
PHOTO_DIR = ROOT / "테스트자료"
OUT_DIR = ROOT / "docs" / "03_테스트" / "기록"
WAIT_SECONDS = 6


class Upload:
    """5단계 사진 올리기 칸에 넣을 사진 (앱이 받는 모양과 같게)"""

    def __init__(self, path: Path):
        self.name = path.name
        self.type = "image/jpeg"
        self._data = path.read_bytes()

    def getvalue(self) -> bytes:
        return self._data


def fake_ai(answer: dict):
    """--fake: 정답을 AI 답 모양으로 돌려준다 (채점이 100%가 나와야 정상)"""
    def call(contents, system_instruction, schema, model, **kwargs):
        return {"risks": [
            {"task": answer["작업"], "accident_type": r["재해유형"], "content": r["위험요인"],
             "current_measures": "", "safety_state": r["안전조치 상태"], "severity": r["다치면"],
             "reason": r["판단 이유"], "guide": "", "measure_type": "공학적", "interim": "",
             "after_state": "잘 되어 있음", "basis_no": 0,
             "checklist_nos": [], "need_check": r["안전조치 상태"] == "없음",
             "check_question": "(가짜) 안전조치가 있나요?", "check_where": "(가짜) 현장"}
            for r in answer["위험요인"]
        ]}
    return call


class _ErrorLog(logging.Handler):
    """앱이 서버 기록에 남기는 오류 원인(키는 이미 가려져 있음)을 모아 결과 문서에 적는다."""

    def __init__(self):
        super().__init__(level=logging.WARNING)
        self.lines = []

    def emit(self, record):
        msg = record.getMessage()
        for part in msg.split(" | "):
            if part.startswith(("원인=", "code=")) or "다시 시도" in part:
                self.lines.append(part.strip())


def run_app(answer: dict, use_fake: bool) -> tuple[list[dict], str]:
    """5단계 화면을 실행해 AI 결과(위험요인 목록)를 받는다. 실패하면 ([], 실패 이유)."""
    errlog = _ErrorLog()
    logging.getLogger("safety_ai").addHandler(errlog)
    photo = Upload(PHOTO_DIR / answer["사진"])
    patches = [mock.patch("streamlit.file_uploader", return_value=[photo])]
    if use_fake:
        patches.append(mock.patch("ai.common.call_ai_json", fake_ai(answer)))
    for p in patches:
        p.start()
    try:
        at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
        at.session_state["사업장"] = {"업종": answer["업종"], "근로자수": 30, "주요작업": [answer["작업"]]}
        at.run()
        at.switch_page("pages/5_현장위험평가.py").run()
        at.text_area[0].set_value(answer["작업"])
        [b for b in at.button if b.label == "AI로 위험성평가 만들기"][0].click().run()
        if at.exception:
            return [], f"앱 오류: {at.exception[0].message}"
        result = at.session_state["위험평가_원본"] if "위험평가_원본" in at.session_state else None
        if not result:
            causes = [l for l in errlog.lines if l.startswith("원인=")]
            codes = [l for l in errlog.lines if l.startswith("code=")]
            retries = sum("다시 시도" in l for l in errlog.lines)
            reason = (causes[-1] if causes else " / ".join(i.value for i in at.info) or "결과 없음")
            if codes:
                reason += f" ({codes[-1].split(' message=')[0]})"
            if retries:
                reason += f", 자동 재시도 {retries}번"
            return [], reason
        return result["위험요인"], ""
    finally:
        logging.getLogger("safety_ai").removeHandler(errlog)
        for p in patches:
            p.stop()


def score(answer: dict, ai_rows: list[dict]) -> dict:
    """정답 위험요인마다 같은 재해유형의 AI 결과를 하나씩 짝지어 채점한다."""
    left = list(ai_rows)
    lines = []
    for r in answer["위험요인"]:
        expect = J.judge(r["안전조치 상태"], r["다치면"])
        match = next((a for a in left if a["재해유형"] == r["재해유형"]), None)
        if match:
            left.remove(match)
        lines.append({
            "재해유형": r["재해유형"], "정답 위험요인": r["위험요인"], "정답 판정": expect,
            "찾음": match is not None,
            "AI 판정": match["판정"] if match else "",
            "판정 같음": bool(match) and match["판정"] == expect,
            "안전조치 같음": bool(match) and match["안전조치 상태"] == r["안전조치 상태"],
            "다치면 같음": bool(match) and match["다치면"] == r["다치면"],
            "AI 위험요인": match["내용"] if match else "",
        })
    # #58: AI가 "확인 필요"로 표시해 5단계 맨 위 "현장에서 확인해 주세요" 목록에 나오는 것
    checks = [
        f"{a['재해유형']} ({J.display_name(a['판정'])}): {a.get('확인 질문') or '-'}"
        + (f" / 확인 위치: {a['확인 위치']}" if a.get("확인 위치") else "")
        for a in ai_rows if a.get("확인 필요")
    ]
    # #89: 판정이 상인 위험요인의 잠정 조치 (① PM이 #29에서 같이 봐 달라고 함, 12/10)
    interim = [{"재해유형": a["재해유형"], "위험요인": a["내용"], "잠정 조치": a.get("잠정 조치", ""),
                "확인 필요": bool(a.get("확인 필요"))} for a in ai_rows if a["판정"] == "상"]
    return {"줄": lines, "더 찾은 것": [f"{a['재해유형']}: {a['내용']}" for a in left], "현장 확인": checks,
            "상 잠정": interim}


def pct(a: int, b: int) -> str:
    return f"{a}/{b} ({a / b * 100:.0f}%)" if b else "-"


PROMPT_NAME = ""


def app_prompt_name() -> str:
    """앱(5단계)이 지금 쓰는 지시문 파일 이름"""
    import re
    text = (ROOT / "pages" / "5_현장위험평가.py").read_text(encoding="utf-8")
    m = re.search(r'RISK_PROMPT_PATH = .*?"(위험평가_[^"]+\.md)"', text)
    return m.group(1) if m else "알 수 없음"


def write_report(results: list[dict], use_fake: bool, seconds: float) -> Path:
    total = [l for r in results for l in r["점수"]["줄"]]
    found = [l for l in total if l["찾음"]]
    same = [l for l in found if l["판정 같음"]]
    extra = sum(len(r["점수"]["더 찾은 것"]) for r in results)
    failed = [r for r in results if r["오류"]]

    out = []
    out.append(f"# 정확도 측정 ({date.today().isoformat()}{', 가짜 AI 시험' if use_fake else ''})\n")
    out.append(f"측정: ② AI·배포 / 정답표: ① PM `테스트자료/{ANSWER_PATH.name}` / **지시문: `ai/프롬프트/{PROMPT_NAME}`** / 관련: #20\n")
    out.append("방법: 5단계 화면에 사진 1장 + 작업 이름(정답표의 \"작업\")을 넣고 실행. "
               "1단계 업종은 정답표 업종. 채점은 정답표 문서의 방법(재해유형으로 찾았는지, 판정이 같은지). "
               "정답 판정은 지금 판정표로 다시 계산(#51 반영).\n")
    out.append("## 결과 요약\n")
    out.append("| 항목 | 결과 |\n|---|---|")
    out.append(f"| 사진 | {len(results)}장 (실패 {len(failed)}장) |")
    out.append(f"| ① 정답 위험요인을 찾음 | **{pct(len(found), len(total))}** |")
    out.append(f"| ② 찾은 것 중 판정 같음 | **{pct(len(same), len(found))}** |")
    out.append(f"| 찾은 것 중 안전조치 상태 같음 | {pct(sum(l['안전조치 같음'] for l in found), len(found))} |")
    out.append(f"| 찾은 것 중 다치면 같음 | {pct(sum(l['다치면 같음'] for l in found), len(found))} |")
    out.append(f"| 정답에 없는데 더 찾은 위험요인 | {extra}개 (틀린 것으로 보지 않음) |")
    checks = sum(len(r["점수"].get("현장 확인", [])) for r in results)
    asked = sum(1 for r in results if r["점수"].get("현장 확인"))
    out.append(f"| \"현장에서 확인해 주세요\" 질문 (#58) | {checks}개 (사진 {asked}장에서) |")
    hi = [i for r in results for i in r["점수"].get("상 잠정", [])]
    out.append(f"| 판정 상인 위험요인 중 잠정 조치가 있음 (#89) | {pct(sum(bool(i['잠정 조치']) for i in hi), len(hi))} |")
    out.append(f"| 걸린 시간 | {seconds / 60:.1f}분 |\n")

    out.append("## 업종별\n")
    out.append("| 업종 | 찾음 | 판정 같음 |\n|---|---|---|")
    for ind in dict.fromkeys(r["업종"] for r in results):
        ls = [l for r in results if r["업종"] == ind for l in r["점수"]["줄"]]
        fs = [l for l in ls if l["찾음"]]
        out.append(f"| {ind} | {pct(len(fs), len(ls))} | {pct(sum(l['판정 같음'] for l in fs), len(fs))} |")
    out.append("")

    out.append("## 사진별\n")
    out.append("| 사진 | 재해유형 | 정답 판정 | AI 판정 | 결과 | AI가 쓴 위험요인 |\n|---|---|---|---|---|---|")
    for r in results:
        name = r["사진"].replace("2026-11-22_테스트사진_", "").replace(".jpg", "")
        if r["오류"]:
            out.append(f"| {name} | - | - | - | ⚠️ {r['오류']} | |")
            continue
        for l in r["점수"]["줄"]:
            mark = "✅" if l["판정 같음"] else ("🟡 판정 다름" if l["찾음"] else "❌ 못 찾음")
            out.append(f"| {name} | {l['재해유형']} | {l['정답 판정']} | {l['AI 판정'] or '-'} | {mark} | {l['AI 위험요인']} |")
    out.append("")
    out.append("## 정답에 없는데 AI가 더 찾은 것\n")
    for r in results:
        for e in r["점수"]["더 찾은 것"]:
            out.append(f"- {r['사진'].replace('2026-11-22_테스트사진_', '').replace('.jpg', '')}: {e}")
    out.append("\n## \"현장에서 확인해 주세요\" 질문 (#58)\n")
    out.append("사진·글로 안전조치를 확인하지 못한 사망·중상 위험. 앱에서는 5단계 맨 위에 질문으로 나오고, 답하기 전까지 높음(상) + 확인 필요.\n")
    for r in results:
        for c in r["점수"].get("현장 확인", []):
            out.append(f"- {r['사진'].replace('2026-11-22_테스트사진_', '').replace('.jpg', '')}: {c}")
    out.append("\n## 판정 상인 위험요인의 잠정 조치 (#89)\n")
    out.append("① PM 기준: ① 비어 있지 않은가 ② 오늘 바로 할 수 있는 조치인가(작업 중지·출입 제한, 감시인·신호수, 경고 표지, "
               "임시 난간·덮개, 보호구 임시 지급 등. '개선 필요'처럼 막연하면 ✗) ③ 확인 필요 항목은 '현장 확인 전까지 작업 전 확인' 같은 내용인가. "
               "②③은 사람이 보고 '적절' 칸에 ○/✗.\n")
    out.append("| 사진 | 재해유형 | 확인 필요 | 잠정 조치 | 적절 |\n|---|---|---|---|---|")
    for r in results:
        for i in r["점수"].get("상 잠정", []):
            name = r["사진"].replace("2026-11-22_테스트사진_", "").replace(".jpg", "")
            out.append(f"| {name} | {i['재해유형']} | {'예' if i['확인 필요'] else ''} | {i['잠정 조치'] or '(비어 있음)'} | |")
    out.append("\n## 다음에 할 것\n- 못 찾음·판정 다름이 많은 재해유형을 보고 다음 지시문에서 고칠 점 정리\n"
               "- ① PM: 더 찾은 것 중 맞는 것이 있으면 정답표 v2에 추가\n")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tag = PROMPT_NAME.replace("위험평가_", "지시문").replace(".md", "")
    base = f"{date.today().isoformat()}_테스트_정확도측정_{tag}{'_가짜AI' if use_fake else ''}{'_일부' if len(results) < 15 else ''}"
    v = 1
    while (OUT_DIR / f"{base}_v{v}.md").exists():
        v += 1
    path = OUT_DIR / f"{base}_v{v}.md"
    path.write_text("\n".join(out), encoding="utf-8")
    return path


def main():
    global ANSWER_PATH
    parser = argparse.ArgumentParser(description="정답표로 5단계 AI 정확도 측정 (#20)")
    parser.add_argument("--all", action="store_true", help="시연용 국가유산 사진까지")
    parser.add_argument("--fake", action="store_true", help="AI 없이 채점 프로그램만 시험")
    parser.add_argument("--only", default="", help="이 사진만 (예: 건설_05,제조_02)")
    parser.add_argument("--answers", default=ANSWER_PATH.name,
                        help="이 정답표 파일로 (테스트자료/ 안의 이름, 예: 2026-11-22_정답표_v2.json). 없으면 정답표 v1")
    parser.add_argument("--prompt", default="", help="이 지시문 파일로 (예: 위험평가_v1.md). 없으면 앱이 쓰는 지시문")
    args = parser.parse_args()

    if not args.fake and not os.getenv("AI_API_KEY"):
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
        if not os.getenv("AI_API_KEY"):
            sys.exit(".env에 AI_API_KEY가 없어요. 키를 넣거나 --fake로 시험해 주세요.")
    if args.fake:
        os.environ.setdefault("AI_API_KEY", "fake")
    if args.prompt:
        if not (ROOT / "ai" / "프롬프트" / args.prompt).exists():
            sys.exit(f"ai/프롬프트/{args.prompt} 파일이 없어요.")
        os.environ["RISK_PROMPT_FILE"] = args.prompt
    global PROMPT_NAME
    PROMPT_NAME = args.prompt or app_prompt_name()

    ANSWER_PATH = PHOTO_DIR / args.answers
    if not ANSWER_PATH.exists():
        sys.exit(f"테스트자료/{args.answers} 파일이 없어요.")
    answers = json.loads(ANSWER_PATH.read_text(encoding="utf-8"))
    if args.only:
        picks = [p.strip() for p in args.only.split(",") if p.strip()]
        answers = [a for a in answers if any(p in a["사진"] for p in picks)]
    elif not args.all:
        answers = [a for a in answers if a["업종"] != "국가유산 보수·관리"]
    print(f"지시문: {PROMPT_NAME}")
    print(f"사진 {len(answers)}장 측정 시작 ({'가짜 AI' if args.fake else '진짜 AI, ' + str(len(answers)) + '번 사용'})")

    start = time.time()
    results = []
    for i, answer in enumerate(answers, start=1):
        rows, error = run_app(answer, args.fake)
        sc = score(answer, rows) if not error else {"줄": [], "더 찾은 것": []}
        found = sum(l["찾음"] for l in sc["줄"])
        print(f"[{i}/{len(answers)}] {answer['사진']} → " + (f"⚠️ {error}" if error else f"찾음 {found}/{len(sc['줄'])}"))
        results.append({"사진": answer["사진"], "업종": answer["업종"], "점수": sc, "오류": error})
        if not args.fake and i < len(answers):
            time.sleep(WAIT_SECONDS)
    path = write_report(results, args.fake, time.time() - start)
    print(f"\n결과 문서: {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
