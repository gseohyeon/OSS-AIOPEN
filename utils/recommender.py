from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Iterable

import pandas as pd


PREFERENCE_LABELS = [
    "매콤하게",
    "안 맵게",
    "국물",
    "면",
    "밥",
    "고기",
    "가볍게",
    "든든하게",
    "따뜻하게",
    "시원하게",
    "채소 위주",
]


@dataclass
class RecommendationResult:
    rows: pd.DataFrame
    relaxed: list[str]


def load_foods(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    numeric_cols = [
        "price_level",
        "spicy",
        "soup",
        "rice",
        "noodles",
        "meat",
        "vegetarian_friendly",
    ]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
    return df


def _apply_preference_score(row: pd.Series, pref: str) -> tuple[float, str | None]:
    if pref == "매콤하게":
        if row["spicy"] >= 1:
            return 3.0, "매콤한 메뉴"
        return -0.8, None
    if pref == "안 맵게":
        if row["spicy"] == 0:
            return 3.0, "맵지 않은 메뉴"
        if row["spicy"] >= 2:
            return -2.0, None
        return -0.5, None
    if pref == "국물":
        return (2.7, "국물 메뉴") if row["soup"] == 1 else (-0.5, None)
    if pref == "면":
        return (2.7, "면 메뉴") if row["noodles"] == 1 else (-0.4, None)
    if pref == "밥":
        return (2.4, "밥 메뉴") if row["rice"] == 1 else (-0.3, None)
    if pref == "고기":
        return (2.4, "고기가 포함된 메뉴") if row["meat"] == 1 else (-0.3, None)
    if pref == "가볍게":
        if row["heaviness"] == "light":
            return 3.0, "가볍게 먹기 좋은 메뉴"
        if row["heaviness"] == "heavy":
            return -1.2, None
        return 0.6, None
    if pref == "든든하게":
        if row["heaviness"] == "heavy":
            return 3.0, "든든한 메뉴"
        if row["heaviness"] == "normal":
            return 1.0, "적당히 든든한 메뉴"
        return -0.5, None
    if pref == "따뜻하게":
        return (2.0, "따뜻하게 먹는 메뉴") if row["temperature"] == "hot" else (-0.2, None)
    if pref == "시원하게":
        return (2.0, "차갑거나 시원하게 먹는 메뉴") if row["temperature"] == "cold" else (-0.2, None)
    if pref == "채소 위주":
        if row["vegetarian_friendly"] == 1:
            return 2.6, "채소 위주로 고르기 쉬운 메뉴"
        if row["meat"] == 1:
            return -0.6, None
        return 0.4, None
    return 0.0, None


def _score_candidates(
    df: pd.DataFrame,
    preferences: Iterable[str],
    history: Iterable[str],
    surprise: int,
    seed: int | None,
) -> pd.DataFrame:
    rng = random.Random(seed)
    history_set = set(history)
    scored = []

    for _, row in df.iterrows():
        score = 10.0
        reasons: list[str] = []

        for pref in preferences:
            delta, reason = _apply_preference_score(row, pref)
            score += delta
            if reason:
                reasons.append(reason)

        if row["name"] in history_set:
            score -= 2.5

        # surprise 0이면 거의 점수순, 100이면 상위권 안에서 다양성이 커진다.
        score += rng.uniform(0, max(0, min(surprise, 100)) / 100 * 4.0)

        if not reasons:
            reasons.append("조건을 크게 타지 않는 무난한 후보")

        scored.append((score, " · ".join(dict.fromkeys(reasons))))

    out = df.copy()
    out["score"] = [x[0] for x in scored]
    out["reason"] = [x[1] for x in scored]
    return out.sort_values(["score", "name"], ascending=[False, True]).reset_index(drop=True)


def recommend_foods(
    foods: pd.DataFrame,
    categories: list[str] | None = None,
    preferences: list[str] | None = None,
    max_price_level: int | None = None,
    excluded_foods: list[str] | None = None,
    history: list[str] | None = None,
    surprise: int = 35,
    count: int = 3,
    seed: int | None = None,
) -> RecommendationResult:
    categories = categories or []
    preferences = preferences or []
    excluded_foods = excluded_foods or []
    history = history or []
    relaxed: list[str] = []

    candidates = foods.copy()

    if categories:
        candidates = candidates[candidates["category"].isin(categories)]

    if excluded_foods:
        candidates = candidates[~candidates["name"].isin(excluded_foods)]

    if max_price_level is not None:
        budget_filtered = candidates[candidates["price_level"] <= max_price_level]
        if not budget_filtered.empty:
            candidates = budget_filtered
        else:
            relaxed.append("예산 조건")

    # 너무 강한 필터 때문에 후보가 사라지면 카테고리 제한만 완화한다.
    if candidates.empty and categories:
        candidates = foods.copy()
        if excluded_foods:
            candidates = candidates[~candidates["name"].isin(excluded_foods)]
        if max_price_level is not None:
            candidates = candidates[candidates["price_level"] <= max_price_level]
        relaxed.append("음식 종류 조건")

    if candidates.empty:
        candidates = foods.copy()
        relaxed.append("전체 필터")

    scored = _score_candidates(candidates, preferences, history, surprise, seed)

    # 최상위권 중에서 한 메뉴만 계속 나오지 않도록, 상위 풀에서 추출한다.
    pool_size = min(max(count * 4, count), len(scored))
    pool = scored.head(pool_size).copy()
    weights = [max(float(s), 0.1) ** 2 for s in pool["score"]]
    rng = random.Random(seed)

    # 1순위는 조건 점수가 가장 높은 메뉴를 고정한다.
    # 2~3순위만 상위 후보 안에서 랜덤성을 적용해 결과가 너무 단조롭지 않게 한다.
    chosen_indices: list[int] = [0] if len(pool) else []
    available = list(range(1, len(pool)))
    available_weights = weights[1:]

    while available and len(chosen_indices) < min(count, len(pool)):
        selected = rng.choices(available, weights=available_weights, k=1)[0]
        chosen_indices.append(selected)
        pos = available.index(selected)
        available.pop(pos)
        available_weights.pop(pos)

    result = pool.iloc[chosen_indices].sort_values("score", ascending=False).reset_index(drop=True)
    return RecommendationResult(rows=result, relaxed=relaxed)


def price_label(level: int) -> str:
    return {1: "가성비", 2: "보통", 3: "조금 비쌈"}.get(int(level), "정보 없음")
