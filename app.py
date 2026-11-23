from __future__ import annotations

import os
from pathlib import Path
import secrets

import pandas as pd
import streamlit as st

from utils.public_data_api import (
    PublicDataAPIError,
    search_nutrition,
    search_restaurants,
)
from utils.recommender import PREFERENCE_LABELS, load_foods, price_label, recommend_foods


BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "foods.csv"

st.set_page_config(
    page_title="점메추봇",
    page_icon="🍽️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {max-width: 1120px; padding-top: 2rem;}
    .small-note {opacity: .75; font-size: .92rem;}
    .recommend-card {
        padding: 1.15rem 1.2rem;
        border: 1px solid rgba(128,128,128,.25);
        border-radius: 14px;
        margin-bottom: .7rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def get_foods() -> pd.DataFrame:
    return load_foods(str(DATA_PATH))


def get_public_data_key() -> str:
    env_key = os.getenv("PUBLIC_DATA_SERVICE_KEY", "").strip()
    try:
        secret_key = str(st.secrets.get("PUBLIC_DATA_SERVICE_KEY", "")).strip()
    except Exception:
        secret_key = ""
    return secret_key or env_key


def init_state() -> None:
    st.session_state.setdefault("recommendations", None)
    st.session_state.setdefault("recommendation_history", [])
    st.session_state.setdefault("last_filters", {})


init_state()
foods = get_foods()
api_key = get_public_data_key()

st.title("🍽️ 점메추봇")
st.caption("조건 기반 메뉴 추천 + 공공데이터포털 영양정보/음식점 조회 팀 프로젝트")

with st.sidebar:
    st.header("프로젝트 상태")
    st.write("✅ 음식 추천: API 없이 사용 가능")
    if api_key:
        st.write("✅ 공공데이터 API: 인증키 설정됨")
    else:
        st.write("➖ 공공데이터 API: 인증키 미설정")
    st.caption("API 키가 없어도 메뉴 추천은 정상 작동합니다.")
    st.divider()
    st.write("추천 데이터")
    st.metric("등록 메뉴", f"{len(foods)}개")
    st.metric("음식 분류", f"{foods['category'].nunique()}개")

recommend_tab, nutrition_tab, restaurant_tab, info_tab = st.tabs(
    ["🎯 메뉴 추천", "🥗 영양정보", "🏪 음식점 조회", "🧪 프로젝트 정보"]
)

with recommend_tab:
    st.subheader("오늘의 조건")
    st.write("조건을 너무 많이 고를 필요는 없습니다. 1~3개 정도면 충분합니다.")

    categories = sorted(foods["category"].dropna().unique().tolist())
    food_names = sorted(foods["name"].dropna().unique().tolist())

    with st.form("recommend_form"):
        col1, col2 = st.columns(2)
        with col1:
            selected_categories = st.multiselect(
                "먹고 싶은 종류",
                options=categories,
                placeholder="안 고르면 전체 음식에서 추천",
            )
            preferences = st.multiselect(
                "오늘 당기는 느낌",
                options=PREFERENCE_LABELS,
                placeholder="예: 매콤하게, 국물, 든든하게",
            )
            excluded = st.multiselect(
                "최근 먹어서 오늘은 빼고 싶은 메뉴",
                options=food_names,
            )

        with col2:
            budget_text = st.selectbox(
                "예산 느낌",
                ["상관없음", "가성비 위주", "보통 가격까지", "조금 비싸도 괜찮음"],
                index=0,
            )
            surprise = st.slider(
                "랜덤성",
                min_value=0,
                max_value=100,
                value=35,
                help="낮으면 조건 점수가 높은 메뉴가 자주 나오고, 높으면 상위 후보 안에서 다양하게 추천합니다.",
            )
            avoid_session_history = st.checkbox(
                "이번 실행에서 이미 추천받은 메뉴는 덜 추천하기",
                value=True,
            )

        submitted = st.form_submit_button("🍴 오늘 뭐 먹지?", use_container_width=True)

    budget_map = {
        "상관없음": None,
        "가성비 위주": 1,
        "보통 가격까지": 2,
        "조금 비싸도 괜찮음": 3,
    }

    if submitted:
        seed = secrets.randbelow(2**31 - 1)
        result = recommend_foods(
            foods,
            categories=selected_categories,
            preferences=preferences,
            max_price_level=budget_map[budget_text],
            excluded_foods=excluded,
            history=st.session_state.recommendation_history if avoid_session_history else [],
            surprise=surprise,
            count=3,
            seed=seed,
        )
        st.session_state.recommendations = result
        st.session_state.last_filters = {
            "categories": selected_categories,
            "preferences": preferences,
            "budget": budget_text,
            "excluded": excluded,
            "surprise": surprise,
        }
        if not result.rows.empty:
            st.session_state.recommendation_history.extend(result.rows["name"].tolist())
            st.session_state.recommendation_history = st.session_state.recommendation_history[-12:]

    result = st.session_state.recommendations
    if result is None:
        st.info("조건을 고른 뒤 **오늘 뭐 먹지?** 버튼을 눌러보세요.")
    else:
        if result.relaxed:
            st.warning("후보가 너무 적어서 다음 조건을 일부 완화했어요: " + ", ".join(result.relaxed))

        rows = result.rows
        if not rows.empty:
            top = rows.iloc[0]
            st.divider()
            st.subheader("오늘의 1픽")
            st.markdown(
                f"""
                <div class="recommend-card">
                    <h2 style="margin:0 0 .35rem 0;">🍽️ {top['name']}</h2>
                    <div>{top['category']} · {price_label(top['price_level'])}</div>
                    <p style="margin:.65rem 0 0 0;">추천 이유: {top['reason']}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if len(rows) > 1:
                st.write("**다른 후보**")
                alt_cols = st.columns(len(rows) - 1)
                for idx, (_, row) in enumerate(rows.iloc[1:].iterrows()):
                    with alt_cols[idx]:
                        st.markdown(f"### {row['name']}")
                        st.caption(f"{row['category']} · {price_label(row['price_level'])}")
                        st.write(row["reason"])

            st.caption("추천받은 메뉴의 실제 영양성분이 궁금하면 **영양정보** 탭에서 공공데이터를 조회할 수 있습니다.")

            with st.expander("추천 기준 자세히 보기"):
                st.write("선택한 조건과 음식 데이터의 태그를 점수화한 뒤, 상위 후보 안에서 랜덤성을 적용합니다.")
                st.json(st.session_state.last_filters)

with nutrition_tab:
    st.subheader("공공데이터 영양정보 조회")
    st.write("공공데이터포털의 전국 통합 식품영양성분 표준데이터에서 음식명으로 영양정보를 조회합니다.")

    current = st.session_state.recommendations
    default_food = ""
    if current is not None and not current.rows.empty:
        default_food = str(current.rows.iloc[0].get("search_keyword") or current.rows.iloc[0]["name"])

    if not api_key:
        st.warning("공공데이터포털 인증키가 설정되지 않았습니다. `docs/API_SETUP.md`를 참고해 키를 넣어 주세요.")
        st.code('.streamlit/secrets.toml\nPUBLIC_DATA_SERVICE_KEY = "발급받은_일반인증키"', language="toml")
    else:
        with st.form("nutrition_form"):
            food_query = st.text_input(
                "음식명",
                value=default_food,
                placeholder="예: 김치찌개, 비빔밥, 짬뽕",
            )
            nutrition_clicked = st.form_submit_button("🥗 영양정보 조회", use_container_width=True)

        if nutrition_clicked:
            try:
                items = search_nutrition(api_key, food_query, size=10)
                if not items:
                    st.warning("일치하는 영양정보를 찾지 못했습니다. 음식명을 조금 다르게 입력해 보세요.")
                else:
                    rows = [
                        {
                            "식품명": x.food_name,
                            "분류": x.category,
                            "기준량": x.serving_size,
                            "열량(kcal)": x.energy_kcal,
                            "탄수화물(g)": x.carbohydrate_g,
                            "단백질(g)": x.protein_g,
                            "지방(g)": x.fat_g,
                            "당류(g)": x.sugar_g,
                            "나트륨(mg)": x.sodium_mg,
                            "업체/제조사": x.manufacturer,
                            "출처": x.source,
                        }
                        for x in items
                    ]
                    st.success(f"'{food_query}' 관련 영양정보 {len(rows)}건을 찾았습니다.")
                    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
                    st.caption("같은 음식이라도 조리법·제품·기준량에 따라 영양성분 값이 다를 수 있습니다.")
            except PublicDataAPIError as exc:
                st.error(str(exc))

with restaurant_tab:
    st.subheader("공공데이터 일반음식점 조회")
    st.write("유료 지도 API 대신 행정안전부 일반음식점 공공데이터에서 도로명주소나 업소명으로 음식점을 검색합니다.")
    st.caption("거리순 검색은 아니며, 지역명을 주소에 포함한 음식점 목록을 확인하는 기능입니다.")

    if not api_key:
        st.warning("공공데이터포털 인증키를 설정하면 이 기능을 사용할 수 있습니다.")
    else:
        with st.form("restaurant_form"):
            col1, col2 = st.columns(2)
            with col1:
                address_keyword = st.text_input(
                    "도로명주소에 포함될 지역어",
                    placeholder="예: 구로구, 경인로, 마포구",
                )
            with col2:
                business_name = st.text_input(
                    "음식점 이름 (선택)",
                    placeholder="예: 김밥, 국밥",
                )
            restaurant_clicked = st.form_submit_button("🏪 음식점 조회", use_container_width=True)

        if restaurant_clicked:
            try:
                items = search_restaurants(
                    api_key,
                    address_keyword=address_keyword,
                    business_name=business_name,
                    size=50,
                )
                if not items:
                    st.warning("검색 결과가 없습니다. '구로구'처럼 더 넓은 지역어로 다시 검색해 보세요.")
                else:
                    rows = [
                        {
                            "음식점": x.name,
                            "도로명주소": x.road_address,
                            "지번주소": x.lot_address,
                            "영업상태": x.status,
                            "업태": x.business_type,
                            "전화": x.phone,
                            "인허가일": x.permit_date,
                        }
                        for x in items
                    ]
                    df = pd.DataFrame(rows)
                    st.success(f"검색 결과 {len(df)}건을 불러왔습니다.")
                    st.dataframe(df, use_container_width=True, hide_index=True)
            except PublicDataAPIError as exc:
                st.error(str(exc))

with info_tab:
    st.subheader("프로젝트 설계")
    st.markdown(
        """
        **핵심 원칙**

        1. 핵심 메뉴 추천은 로컬 CSV로 동작하여 API 장애가 있어도 시연할 수 있습니다.
        2. 외부 데이터는 무료 공공데이터포털 API만 사용합니다.
        3. 추천 메뉴의 영양정보는 전국 통합 식품영양성분 표준데이터로 조회합니다.
        4. 음식점 검색은 행정안전부 일반음식점 조회서비스를 사용하며, 주소/업소명 기반 검색입니다.
        5. 최근 메뉴 제외, 음식 종류, 식감/상황, 예산 조건을 점수화해 추천합니다.
        """
    )

    st.write("**현재 세션 추천 기록**")
    if st.session_state.recommendation_history:
        st.write(" → ".join(st.session_state.recommendation_history[-12:]))
    else:
        st.caption("아직 추천 기록이 없습니다.")

    with st.expander("팀 테스트 포인트"):
        st.markdown(
            """
            - 정상 테스트: 조건 선택 → 추천 결과 3개 출력 여부
            - 정상 테스트: 최근 먹은 메뉴가 제외되는지 확인
            - 정상 테스트: 공공데이터 인증키 입력 후 영양정보 조회
            - 정상 테스트: `구로구` 같은 주소 키워드로 음식점 조회
            - 예외 테스트: 조건을 하나도 고르지 않아도 추천되는지 확인
            - 예외 테스트: 존재하지 않는 음식명/지역명 검색
            - 예외 테스트: 잘못된 또는 만료된 공공데이터 인증키
            - 예외 테스트: 검색 결과가 0건인 경우 앱이 종료되지 않는지 확인
            """
        )
