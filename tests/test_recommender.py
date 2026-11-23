import unittest
from pathlib import Path

from utils.recommender import load_foods, recommend_foods


ROOT = Path(__file__).resolve().parents[1]
FOODS = load_foods(str(ROOT / "data" / "foods.csv"))


class RecommenderTests(unittest.TestCase):
    def test_returns_three_recommendations(self):
        result = recommend_foods(FOODS, preferences=["든든하게"], count=3, seed=1)
        self.assertEqual(len(result.rows), 3)

    def test_excluded_food_is_not_returned(self):
        result = recommend_foods(FOODS, excluded_foods=["제육볶음"], count=10, seed=2)
        self.assertNotIn("제육볶음", result.rows["name"].tolist())

    def test_budget_filter(self):
        result = recommend_foods(FOODS, max_price_level=1, count=10, seed=3)
        self.assertTrue((result.rows["price_level"] <= 1).all())

    def test_category_filter(self):
        result = recommend_foods(FOODS, categories=["일식"], count=5, seed=4)
        self.assertTrue((result.rows["category"] == "일식").all())


if __name__ == "__main__":
    unittest.main()
