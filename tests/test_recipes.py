"""菜谱匹配与临期优先推荐测试。"""

import unittest
from datetime import date

from freshkeeper import recipes
from tests.helpers import make_item

TODAY = date(2026, 12, 29)


class RecipeTests(unittest.TestCase):
    def test_names_match(self):
        self.assertTrue(recipes._names_match("西红柿", "西红柿炒蛋"))
        self.assertTrue(recipes._names_match("鸡蛋", "鸡蛋"))
        self.assertFalse(recipes._names_match("蒜", "大蒜"))
        self.assertFalse(recipes._names_match("", "鸡蛋"))

    def test_suggest_prioritizes_expiring_ingredients(self):
        items = [
            make_item(name="青菜", days_left=0, price=4),
            make_item(name="西红柿", days_left=10, price=8),
            make_item(name="鸡蛋", days_left=20, price=12),
            make_item(name="蒜", days_left=60, price=2),
        ]
        result = recipes.suggest_recipes(items, TODAY, limit=3)
        self.assertTrue(result)
        self.assertEqual(result[0].recipe.name, "清炒时蔬")
        self.assertEqual(result[0].urgent_items[0].name, "青菜")

    def test_excludes_expired_items(self):
        items = [
            make_item(name="青菜", days_left=-3),
            make_item(name="蒜", days_left=30),
        ]
        result = recipes.suggest_recipes(items, TODAY, limit=10)
        for sug in result:
            self.assertNotIn("青菜", sug.matched)
            self.assertNotIn("青菜", [i.name for i in sug.urgent_items])

    def test_excludes_consumed_items(self):
        items = [
            make_item(name="西红柿", days_left=1, consumed_at=TODAY),
            make_item(name="鸡蛋", days_left=10),
        ]
        result = recipes.suggest_recipes(items, TODAY, limit=10)
        for sug in result:
            self.assertNotIn("西红柿", sug.matched)

    def test_missing_ingredients_reported(self):
        items = [make_item(name="西红柿", days_left=2)]
        result = recipes.suggest_recipes(items, TODAY, limit=10)
        self.assertTrue(result)
        self.assertEqual(result[0].recipe.name, "凉拌西红柿")
        self.assertEqual(result[0].missing, [])

    def test_limit_and_empty(self):
        self.assertEqual(recipes.suggest_recipes([], TODAY), [])
        items = [make_item(name="西红柿", days_left=1), make_item(name="鸡蛋", days_left=10)]
        self.assertEqual(len(recipes.suggest_recipes(items, TODAY, limit=2)), 2)
        self.assertEqual(recipes.suggest_recipes(items, TODAY, limit=0), [])

    def test_recipe_library_integrity(self):
        self.assertGreaterEqual(len(recipes.RECIPES), 20)
        names = [r.name for r in recipes.RECIPES]
        self.assertEqual(len(names), len(set(names)))
        for recipe in recipes.RECIPES:
            self.assertTrue(recipe.ingredients)
            self.assertTrue(recipe.steps)
            self.assertGreater(recipe.minutes, 0)

    def test_format_suggestions(self):
        items = [make_item(name="西红柿", days_left=1), make_item(name="鸡蛋", days_left=10)]
        text = recipes.format_suggestions(recipes.suggest_recipes(items, TODAY, limit=2))
        self.assertIn("今天吃什么", text)
        self.assertIn("西红柿炒蛋", text)
        self.assertIn("优先消耗", text)
        self.assertIn("库存信息还不足", recipes.format_suggestions([]))


if __name__ == "__main__":
    unittest.main()
