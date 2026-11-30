<div align="center">

# 🦺 AI 사업장 위험성평가 도우미

**업종과 작업만 입력하면 관련 법령, 점검 체크리스트, 위험 판정, 엑셀 보고서까지 한 번에 만들어 주는 무료 웹서비스입니다.**

<a href="https://safety-ai-2026.streamlit.app/"><img src="assets/readme/try_button.png" width="300" alt="앱 바로 체험하기"></a>

**👉 [safety-ai-2026.streamlit.app](https://safety-ai-2026.streamlit.app/)**

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://safety-ai-2026.streamlit.app/)
![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/language-Python-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.67-FF4B4B?logo=streamlit&logoColor=white)
![Gemini](https://img.shields.io/badge/AI-Google%20Gemini-1D4ED8)

<img src="assets/readme/intro.gif" width="230" alt="10초 소개 영상">

**무료 · 가입 없이 · 폰으로 5분**

[💬 의견 남기기](https://docs.google.com/forms/d/e/1FAIpQLScJ0lhCG7CK8PPSIHLT_86xDU85sb2VxSfShxkQRB25SVX4ug/viewform) · [🐞 오류 알리기](../../issues)

🚧 **11월 30일 첫 공개** 뒤에도 사용자 의견을 받아 계속 고치고 있어요. 최종 발표는 12월 16일입니다.

</div>

---

## 📌 왜 만들었나요?

위험성평가와 안전점검은 회사 규모와 상관없이 해야 하는 일입니다. 큰 회사는 내부 시스템을 만들어 쓰지만, 많은 사업장은 아직 서면이나 워드로 직접 작성하고 있습니다. 안전 전담 인력이 없거나 처음 해 보는 담당자에게는 양식 자체가 어렵습니다.

이 도우미는 생성형 AI가 초안과 근거를 먼저 만들고, 담당자는 확인하고 고치기만 하는 방식으로 이 부담을 줄이는 것이 목표입니다. 업종 설정만 바꾸면 공기업·공공기관에서도 쓸 수 있게 만들고 있습니다.

## 📱 6단계로 끝나요

| 1. 사업장 정보 | 2. 관련 법령 | 3. 체크리스트 만들기 |
|:---:|:---:|:---:|
| <img src="assets/readme/step1.png" width="230"> | <img src="assets/readme/step2.png" width="230"> | <img src="assets/readme/step3.png" width="230"> |
| 업종, 근로자 수, 주요 작업을 입력합니다 | 해당 법령 조항을 법제처 API로 불러와 요약과 원문 링크를 보여줍니다 | AI가 업종에 맞는 점검표를 만들고 근거 조항을 붙입니다 |
| **4. 체크리스트 점검** | **5. 현장 위험 평가** | **6. 보고서 다운로드** |
| <img src="assets/readme/step4.png" width="230"> | <img src="assets/readme/step5.png" width="230"> | <img src="assets/readme/step6.png" width="230"> |
| 현장을 돌며 항목마다 적합·부적합·해당없음을 고릅니다 | 작업 설명과 현장 사진으로 위험을 상·중·하로 판정하고 대책을 알려줍니다 | 결과를 위험성평가표 엑셀 양식에 채워 내려받습니다 |

> 💡 AI를 쓰지 않고 미리 만든 예시로 3~6단계를 둘러보려면 **"예시로 체험하기"** 버튼을 눌러 주세요.

<p align="center"><a href="https://safety-ai-2026.streamlit.app/"><img src="assets/readme/try_button.png" width="240" alt="앱 바로 체험하기"></a></p>

## ✨ 현재 동작하는 기능 (11/28 기준)

- **법령 근거가 붙은 체크리스트**: 항목마다 어느 법 몇 조에서 나온 것인지 함께 보여줍니다. 만든 항목은 고치거나 지울 수 있고, 회사에서 쓰던 항목을 더 넣을 수도 있습니다.
- **점검 결과가 판정으로 이어짐**: 4단계에서 "적합"을 고른 항목은 안전조치가 잘 되어 있는 것으로, "부적합"은 불충분한 것으로 5단계 판정에 바로 반영됩니다.
- **모르면 되묻는 AI**: 사진이나 글만으로 안전조치를 확인하지 못한 큰 위험은 "현장에서 확인해 주세요" 목록으로 물어보고, 답에 따라 다시 판정합니다. 판정은 화면에서 직접 고칠 수 있습니다.
- **휴대폰에 맞춘 화면**: 휴대폰 카메라로 바로 찍어 올릴 수 있습니다.
- **바로 쓰는 엑셀 보고서**: 인쇄해서 서명하고 3년 동안 보관하는 위험성평가 기록으로 쓸 수 있습니다.

<details>
<summary><b>⏱️ AI 사용 횟수 안내</b> (눌러서 펼치기)</summary>

<br>

무료 AI를 모든 사용자가 함께 써서, 앱 전체로 하루 약 500번·1분에 15번까지만 쓸 수 있어요.
그래서 앱이 **한 사람당 하루 10번**, 앱 전체 1분에 12번·하루 450번에서 먼저 멈추고 안내해요.

- 체험 한 번(체크리스트 + 위험 평가)에 보통 AI를 2~4번 써요. 같은 내용으로 다시 누르면 횟수가 늘지 않아요.
- 횟수는 매일 **한국 시간 오후 5시**(4~10월은 오후 4시)에 다시 채워져요. 막히면 "예시로 체험하기"를 눌러 주세요.
- 처음 열 때 "앱이 깨어나는 중" 화면이 1~2분 나올 수 있어요.

</details>

## 💻 내 컴퓨터에서 실행하기

```bash
# 1. 내려받기
git clone https://github.com/lmy0830-commits/Safety-ai-helper.git
cd Safety-ai-helper

# 2. 필요한 프로그램 설치
pip install -r requirements.txt

# 3. AI 키 넣기: .env.example을 .env로 복사한 뒤 AI_API_KEY에 Gemini 키를 붙여넣기
cp .env.example .env

# 4. 실행 (브라우저에서 http://localhost:8501 이 열립니다)
streamlit run app.py
```

Gemini 키는 [Google AI Studio](https://aistudio.google.com/apikey)에서 무료로 받을 수 있습니다. 키가 없어도 "예시로 체험하기"는 동작합니다.

## 🛠️ 기술 구성

| 구성 | 사용 기술 |
|---|---|
| 화면 | Streamlit (Python) |
| AI | Google Gemini (무료 구간) |
| 법령 자료 | 법제처 국가법령정보 Open API + 저장해 둔 공개 자료 |
| 보고서 | openpyxl (엑셀) |
| 배포 | Streamlit Community Cloud |

## 🗺️ 진행 상황

- [x] 팀 구성 및 저장소 생성
- [x] 주제 초안 작성 (산업안전 분야, 후보 8개 도출)
- [x] 주제 확정: 사업장 위험성평가 도우미
- [x] 프로젝트 계획서 v2 작성 (역할, 일정, 홍보 계획)
- [x] 첫 배포 완료 (11/13), 현장 위험 평가 기능 동작
- [x] 1주차: 데이터 형식 합의, 테스트 업종 3개(건설업·제조업·시설관리(조경))와 법령·재해유형 정리
- [x] AI 체크리스트 생성 (11/15, 시험용 화면)
- [x] 2주차: 정보 입력 화면, 체크리스트 화면 연결, 엑셀 보고서 시작
- [ ] 핵심 기능 개발과 첫 공개 (11/30 목표)
- [ ] 테스트 및 개선, 홍보 (12/1~12/14)
- [ ] 최종 발표 및 제출 (12/16)

## 👥 만든 사람들

4명이 역할 하나씩 맡습니다.

| 역할 | 하는 일 | 담당 폴더 |
|---|---|---|
| ① PM·도메인·발표 | 무엇을 만들지 정하고 결과가 맞는지 판단, 법령·기준 자료 정리, 최종 발표 | `docs/`, `설정/`, `data/` |
| ② AI·배포 (화면 총괄) | 체크리스트 생성과 위험 판정 AI, 프롬프트 작성과 정확도 개선, 인터넷 공개(배포) | `ai/`, `app.py` |
| ③ 화면 | 정보 입력·점검 등 사용자가 쓰는 단계별 화면 | `pages/` |
| ④ 보고서·홍보 | 엑셀 보고서, 홍보, 발표자료 | `report/`, `보고서양식/`, `docs/04_홍보` |

<details>
<summary><b>📂 폴더 안내</b> (눌러서 펼치기)</summary>

<br>

| 폴더 | 내용 |
|---|---|
| `app.py`, `pages/` | 화면 (메인 화면, 단계별 화면) |
| `ai/`, `ai/프롬프트/` | AI 코드와 AI에게 주는 지시문 |
| `report/` | 엑셀 보고서 만드는 코드 |
| `보고서양식/` | 엑셀 위험성평가표 틀 |
| `설정/` | 업종, 주요 작업, 판정 기준 |
| `data/` | 참고하는 공개 자료 |
| `테스트자료/` | 테스트 사진, 샘플 결과, 정답표 |
| `docs/` | 기획·회의록, 자료조사, 테스트 기록, 홍보, 발표 |

폴더마다 README에 담당자와 주의사항이 적혀 있습니다. `pages`, `ai`, `report`는 프로그램이 이름으로 찾기 때문에 영어로 둡니다.

</details>

## ⚠️ 주의

이 도구의 결과는 **참고용 초안**이며 법적 판단을 대신하지 않습니다. AI 결과는 사진 화질과 각도에 따라 정확도가 떨어질 수 있으니 최종 판단은 사업주와 전문가의 확인이 필요합니다. 공개된 자료만 사용하며, 회사 내부 자료나 개인정보는 사용하지 않습니다.

## 📄 라이선스

[MIT 라이선스](LICENSE)로 공개합니다. 누구나 자유롭게 쓰고 고치고 나눌 수 있으며, 다시 나눌 때는 저작권 표시(© 2026 Safety-ai-helper 팀)와 라이선스 문구를 함께 남겨 주세요. 법령 원문과 테스트 사진 등 다른 곳에서 가져온 공개 자료는 각 자료의 원래 이용 조건(예: 공공누리)을 따릅니다.
