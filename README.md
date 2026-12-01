# OSS-DataBOTS
오픈소스소프트웨어 데이터봇 활동저장소
# OSS-AIOPEN
오픈소스소프트웨어 AI오픈 활동저장소

## 팀원

| 학번 | 이름 |
|---|---|
| 20262688 | 김서현 |
| 20261264 | 김시훈 |
| 20261282 | 홍현택 |
| 20261256 | 박정인 |
| 20261302 | 최유찬 |

## 저장소 구성

- `README.md` : 팀 소개 및 저장소 안내
- `members` : 각 팀원의 개인 활동 기록
- `meeting` : 팀 회의 및 공동 활동 기록

## 활동 방법

각 팀원은 자신의 활동 내용을 직접 Markdown 파일에 작성합니다.

활동을 진행한 후에는 자신의 GitHub 계정으로 직접 Commit하여 기록을 남깁니다.

# 🍽️ 점메추봇

오늘 무엇을 먹을지 고민하는 사용자를 위해 조건에 맞는 메뉴를 추천하고, 공공데이터포털의 무료 API를 이용해 음식 영양정보와 지역 음식점 정보를 제공하는 Python + Streamlit 프로젝트입니다.

## 핵심 특징

- 외부 API가 없어도 메뉴 추천 기능 작동
- 음식 종류, 예산, 최근 먹은 메뉴, 오늘 당기는 느낌 반영
- 같은 메뉴 반복을 줄이는 세션 추천 기록
- 공공데이터포털 식품영양성분 데이터 연동
- 행정안전부 일반음식점 데이터 연동
- 유료 지도/카카오 API 사용하지 않음
- API 오류가 발생해도 핵심 추천 기능은 유지

## 프로젝트 구조

```text
jummechu_bot/
├─ app.py
├─ requirements.txt
├─ README.md
├─ data/
│  └─ foods.csv
├─ utils/
│  ├─ __init__.py
│  ├─ recommender.py
│  └─ public_data_api.py
├─ docs/
│  ├─ API_RESEARCH.md
│  ├─ API_SETUP.md
│  ├─ COLLAB_GUIDE.md
│  ├─ TEST_NORMAL_TEMPLATE.md
│  └─ TEST_ERROR_TEMPLATE.md
├─ tests/
│  ├─ test_recommender.py
│  └─ test_public_data_api.py
└─ .streamlit/
   └─ secrets.toml.example
```

## Windows에서 실행하기

VS Code에서 프로젝트 폴더를 연 뒤 터미널에서 실행합니다.

```powershell
py -m venv .venv
py -m pip install -r requirements.txt
py -m streamlit run app.py
```

PowerShell 실행 정책 때문에 가상환경 `activate`가 막혀도, 필요한 패키지를 설치한 Python으로 Streamlit을 실행하면 됩니다.

## 공공데이터 API 연결

API가 없어도 메뉴 추천은 작동합니다.

영양정보와 음식점 조회까지 사용하려면 `docs/API_SETUP.md`를 참고하여 공공데이터포털 일반 인증키를 설정합니다.

```toml
# .streamlit/secrets.toml
PUBLIC_DATA_SERVICE_KEY = "발급받은_일반인증키"
```

실제 `secrets.toml` 파일은 GitHub에 올리지 않습니다.

## 사용하는 공공데이터

### 전국통합식품영양성분정보표준데이터

추천 메뉴의 열량, 탄수화물, 단백질, 지방, 당류, 나트륨 등을 조회합니다.

### 행정안전부_식품_일반음식점 조회서비스

도로명주소 또는 업소명으로 일반음식점 정보를 조회합니다.

## 추천 로직

1. 사용자가 선택한 카테고리와 예산으로 후보를 줄입니다.
2. `매콤하게`, `국물`, `면`, `든든하게` 등 조건에 따라 점수를 더하거나 뺍니다.
3. 최근 먹은 메뉴와 이번 실행에서 이미 추천된 메뉴의 우선순위를 낮춥니다.
4. 상위 후보 안에서 사용자가 설정한 랜덤성을 적용하여 최종 3개를 제안합니다.
5. 추천 결과의 영양정보는 공공데이터포털에서 추가 조회할 수 있습니다.

## 테스트

```powershell
py -m unittest discover -s tests -v
```

테스터는 `docs/TEST_NORMAL_TEMPLATE.md`, `docs/TEST_ERROR_TEMPLATE.md`를 이용해 결과를 Markdown으로 기록할 수 있습니다.

## 프로젝트 상태

점메추봇의 주요 기능 구현과 테스트를 완료하였으며,
최종 발표를 위한 시연 준비를 진행하였습니다.
