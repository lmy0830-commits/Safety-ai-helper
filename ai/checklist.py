"""사업장 정보로 AI가 점검 체크리스트를 만든다. (② AI)

입력: 업종, 근로자 수, 주요 작업(여러 개)
결과: 계획서 "역할 간 데이터 약속"의 "체크리스트" 형식
      [{"번호", "항목", "근거", "출처", "결과", "메모"}, ...]
      출처는 "AI생성", 결과·메모는 빈칸("")

근거: AI는 설정/법령.json에서 뽑은 [근거 후보]의 번호만 고른다.
      근거 칸은 프로그램이 그 번호의 조항 이름으로 채우므로, 법령 파일에 없는 조항은 들어갈 수 없다.
      맞는 조항이 없으면(0 또는 없는 번호) 빈칸("")으로 둔다. (이슈 #20)
"""

import json
from pathlib import Path

import streamlit as st

from ai.common import MODEL_NAME, PROJECT_ROOT, FriendlyError, call_ai_json, logger
from ai.laws import article_label, load_laws

# AI 지시문 파일 (고칠 때는 새 버전 파일을 만들고 이 이름을 바꾼다)
PROMPT_PATH = PROJECT_ROOT / "ai" / "프롬프트" / "체크리스트_v2.md"
# PM 설정 파일 (읽기만 한다)
SETTINGS_PATH = PROJECT_ROOT / "설정" / "재해유형.json"

MIN_ITEMS = 8
MAX_ITEMS = 12
SOURCE_AI = "AI생성"
CHECKLIST_FIELDS = ["번호", "항목", "근거", "출처", "결과", "메모"]

# AI가 돌려줄 모양: 질문 문장과 근거 후보 번호만 받고, 나머지 칸은 프로그램이 채운다
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "minItems": MIN_ITEMS,
            "maxItems": MAX_ITEMS,
            "items": {
                "type": "object",
                "properties": {
                    "question": {"type": "string", "description": "예/아니오로 답할 수 있는 점검 질문"},
                    "basis_no": {"type": "integer", "description": "[근거 후보]의 번호. 맞는 조항이 없으면 0"},
                },
                "required": ["question", "basis_no"],
            },
        }
    },
    "required": ["items"],
}


def load_prompt(path: Path = PROMPT_PATH) -> str:
    """지시문 파일을 읽는다."""
    return path.read_text(encoding="utf-8-sig").strip()


def load_industry_settings(path: Path = SETTINGS_PATH) -> dict:
    """설정/재해유형.json에서 업종별 자주 나오는 재해유형과 각 유형의 뜻을 읽는다. 파일은 고치지 않는다."""
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    by_industry = {
        str(industry).strip(): [str(t).strip() for t in type_names]
        for industry, type_names in data["업종별_자주나오는유형"].items()
    }
    meanings = {
        str(t.get("이름", "")).strip(): str(t.get("뜻", "")).strip()
        for t in data.get("재해유형", [])
    }
    return {"업종별": by_industry, "뜻": meanings}


def list_industries() -> list[str]:
    """화면의 업종 선택 목록 (PM 설정 파일 순서 그대로)"""
    return list(load_industry_settings()["업종별"].keys())


def clean_tasks(main_tasks: list[str]) -> list[str]:
    """빈칸과 중복을 뺀 주요 작업 목록"""
    seen, result = set(), []
    for task in main_tasks:
        task = str(task).strip()
        if task and task not in seen:
            seen.add(task)
            result.append(task)
    return result


def basis_candidates(industry: str, laws: dict | None = None) -> list[dict]:
    """근거 후보 = 그 업종의 조항 + 모든 업종 공통 조항. 목록 순서(1부터)가 AI가 고를 번호다."""
    laws = laws or load_laws()
    candidates = []
    for row in laws["업종별"].get(industry, []):
        candidates.append({"조항": article_label(row), "확인할것": f"{row.get('주요작업', '')}: {row.get('사진판단포인트', '')}", "구분": "업종"})
    for row in laws["공통"]:
        candidates.append({"조항": article_label(row), "확인할것": row.get("내용", ""), "구분": "공통"})
    return candidates


def build_request_text(
    industry: str, worker_count: int, main_tasks: list[str], settings: dict, candidates: list[dict]
) -> str:
    """AI에게 보낼 사업장 정보, 중점 재해유형, 근거 후보"""
    focus_lines = []
    for name in settings["업종별"][industry]:
        meaning = settings["뜻"].get(name, "")
        focus_lines.append(f"- {name}: {meaning}" if meaning else f"- {name}")
    task_lines = "\n".join(f"- {t}" for t in main_tasks)
    return (
        "[사업장 정보]\n"
        f"- 업종: {industry}\n"
        f"- 근로자 수: {worker_count}명\n"
        f"- 주요 작업:\n{task_lines}\n\n"
        f"[중점 재해유형] ({industry}에서 자주 나오는 유형)\n" + "\n".join(focus_lines) + "\n\n"
        "[근거 후보] (번호. [업종/공통] 조항 - 확인할 것)\n"
        + "\n".join(
            f"{no}. [{c['구분']}] {c['조항']} - {c['확인할것']}" for no, c in enumerate(candidates, start=1)
        )
    )


def _normalize_question(text: str) -> str:
    """질문 끝의 물음표·마침표를 떼고 앞뒤 빈칸을 정리한다."""
    return str(text).strip().rstrip("?？.。 ").strip()


def _to_int(value) -> int:
    """AI가 준 번호를 숫자로. 숫자가 아니면 0(근거 없음)."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


@st.cache_data(show_spinner=False, max_entries=100)
def _ask_ai(request_text: str, system_instruction: str, model_name: str) -> list[tuple[str, int]]:
    """같은 사업장 정보·지시문·모델이면 AI를 다시 부르지 않고 저장해 둔 결과를 쓴다.
    오류가 나거나 항목이 모자라면 저장하지 않으므로, 다음에 누를 때 다시 시도한다."""
    data = call_ai_json([request_text], system_instruction, RESPONSE_SCHEMA, model_name)
    try:
        raw_items = data["items"]
        pairs = [(_normalize_question(item["question"]), _to_int(item.get("basis_no"))) for item in raw_items]
    except (KeyError, TypeError, AttributeError):
        raise FriendlyError("AI가 체크리스트를 표 모양으로 정리하지 못했어요. 한 번 더 눌러 주세요.")

    # 빈 항목과 똑같은 항목은 뺀다
    seen, unique = set(), []
    for q, no in pairs:
        if q and q not in seen:
            seen.add(q)
            unique.append((q, no))

    if len(unique) < MIN_ITEMS:
        logger.warning(f"체크리스트 항목 부족 | 받은 개수={len(unique)} | 모델={model_name}")
        raise FriendlyError("AI가 체크리스트 항목을 충분히 만들지 못했어요. 한 번 더 눌러 주세요.")
    return unique[:MAX_ITEMS]


def generate_checklist(industry: str, worker_count: int, main_tasks: list[str]) -> list[dict]:
    """사업장 정보(업종, 근로자 수, 주요 작업)로 점검 체크리스트를 만든다.

    industry: 업종 (설정/재해유형.json의 "업종별_자주나오는유형"에 있는 이름)
    worker_count: 근로자 수 (1명 이상)
    main_tasks: 주요 작업 목록 (1개 이상)
    """
    settings = load_industry_settings()
    if industry not in settings["업종별"]:
        raise FriendlyError(f"'{industry}'은(는) 아직 지원하지 않는 업종이에요. 목록에서 골라 주세요.")
    try:
        worker_count = int(worker_count)
    except (TypeError, ValueError):
        raise FriendlyError("근로자 수는 숫자로 적어 주세요.")
    if worker_count < 1:
        raise FriendlyError("근로자 수는 1명 이상으로 적어 주세요.")
    tasks = clean_tasks(main_tasks)
    if not tasks:
        raise FriendlyError("주요 작업을 하나 이상 적어 주세요.")

    candidates = basis_candidates(industry)
    pairs = _ask_ai(
        build_request_text(industry, worker_count, tasks, settings, candidates),
        load_prompt(),
        MODEL_NAME,
    )
    checklist = []
    for number, (question, basis_no) in enumerate(pairs, start=1):
        # 후보 목록에 있는 번호일 때만 그 조항 이름을 넣는다 (0이나 없는 번호는 빈칸)
        basis = candidates[basis_no - 1]["조항"] if 1 <= basis_no <= len(candidates) else ""
        checklist.append(
            {
                "번호": number,
                "항목": question,
                "근거": basis,
                "출처": SOURCE_AI,
                "결과": "",  # 점검 화면에서 적합·부적합·해당없음을 고른다
                "메모": "",
            }
        )
    filled = sum(1 for row in checklist if row["근거"])
    logger.info(f"체크리스트 근거 채움 | {filled}/{len(checklist)} | 업종={industry}")
    return checklist
