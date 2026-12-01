"""법제처 Open API가 되는지 확인 (② AI·배포, 12/1)

내 컴퓨터 .env에 LAW_API_OC="법제처 공동활용 아이디" 를 넣고, 저장소 맨 위 폴더에서:
    python tools/법제처API확인.py
"연구실"을 법령 이름·법령 내용으로 찾아서 개수와 앞의 몇 개를 보여준다. 아이디(OC)는 화면에 찍지 않는다.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from ai import law_api  # noqa: E402


def main() -> None:
    if not law_api.has_key():
        print("❌ .env에 LAW_API_OC가 없어요. LAW_API_OC=\"법제처 공동활용 아이디\" 한 줄을 넣어 주세요.")
        return
    for by_text in (False, True):
        how = "법령 내용으" if by_text else "법령 이름으"
        try:
            result = law_api.search_laws("연구실", by_text=by_text, display=10)
        except law_api.LawApiError as e:
            print(f"❌ {how}로 찾기 실패: {e}")
            try:  # 무엇이 왔는지 앞부분만 (아이디는 가림)
                raw = law_api._fetch({"OC": law_api.api_key(), "target": "law", "type": "JSON", "query": "연구실"})
                print("   받은 내용 맨 위 칸:", list(raw.keys()) if isinstance(raw, dict) else type(raw).__name__)
            except Exception as inner:
                print("   받은 내용:", str(inner)[:200].replace(law_api.api_key(), "***"))
            continue
        print(f"✅ '연구실'을 {how}로 찾기: 전체 {result['전체']}개")
        for law in result["법령"][:8]:
            print(f"   - {law['이름']} ({law['종류']}, {law['소관부처']}, 시행 {law['시행일자']})")


if __name__ == "__main__":
    main()
