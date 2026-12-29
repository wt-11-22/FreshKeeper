"""食物分类图鉴：分类分组、一一对应的图片与来源署名。

分类体系参考《中国居民膳食指南（2022）》与中国营养学会「食物营养成分查询平台」
的食物分类，并结合家庭冰箱/采购场景细分。每个分类有且仅有一张专属图片，
图片文件在 webui/categories/ 下随应用离线分发（HTTP 路径 /assets/categories/）。

图片来源：
- TheMealDB 食材图（https://www.themealdb.com/），按站点服务条款署名；
- Twemoji（https://github.com/jdecked/twemoji，CC-BY-4.0）用于极少数无实拍的分类。
"""

from __future__ import annotations

from typing import Dict, Tuple

# 分组 -> 该组下的分类（顺序即前端展示顺序）
CATEGORY_GROUPS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("蔬菜", (
        "蔬菜", "叶菜类", "花菜类", "根茎类", "瓜茄类", "鲜豆类", "菌菇类",
        "葱姜蒜", "芽菜水生", "卷心菜类", "薯芋类", "南瓜冬瓜",
    )),
    ("水果", (
        "水果", "仁果类", "核果类", "浆果类", "柑橘类", "热带水果", "瓜果类", "干果蜜饯",
    )),
    ("肉禽蛋", (
        "肉蛋", "猪肉", "牛肉", "羊肉", "禽肉", "蛋类", "加工肉",
    )),
    ("水产", (
        "水产", "鱼类", "虾蟹类", "贝类", "软体水产",
    )),
    ("乳豆坚果", (
        "乳品", "液态奶", "酸奶", "奶酪", "豆制品", "杂豆类", "坚果种子",
    )),
    ("谷薯主食", (
        "主食", "谷物米面", "全谷杂粮", "面食", "面包烘焙",
    )),
    ("调味油脂", (
        "调味", "酱料", "香辛料", "食用油", "糖与蜂蜜", "腌渍菜",
    )),
    ("冷冻与其他", (
        "冷冻", "冷冻甜品", "冷冻蔬菜", "饮品", "酒类", "零食甜点", "其他",
    )),
)

# 分类 -> (图片文件名, 图片来源说明)
# 组合图写作 ("collage", ("IngredientA", "IngredientB", ...))；
# 单张实拍写作 ("mealdb", "Ingredient_Name")；
# 开源矢量写作 ("twemoji", "codepoint")。
IMAGE_SOURCES: Dict[str, Tuple[str, object]] = {
    # 蔬菜
    "蔬菜": ("collage", ("Spinach", "Carrots", "Tomato")),
    "叶菜类": ("mealdb", "Spinach"),
    "花菜类": ("mealdb", "Broccoli"),
    "根茎类": ("mealdb", "Carrots"),
    "瓜茄类": ("mealdb", "Tomato"),
    "鲜豆类": ("mealdb", "Green_Beans"),
    "菌菇类": ("mealdb", "Mushrooms"),
    "葱姜蒜": ("mealdb", "Garlic"),
    "芽菜水生": ("mealdb", "Bean_Sprouts"),
    "卷心菜类": ("mealdb", "Cabbage"),
    "薯芋类": ("mealdb", "Sweet_Potatoes"),
    "南瓜冬瓜": ("mealdb", "Pumpkin"),
    # 水果
    "水果": ("collage", ("Apples", "Banana", "Strawberries")),
    "仁果类": ("mealdb", "Apples"),
    "核果类": ("mealdb", "Peaches"),
    "浆果类": ("mealdb", "Strawberries"),
    "柑橘类": ("mealdb", "Orange"),
    "热带水果": ("mealdb", "Mango"),
    "瓜果类": ("twemoji", "1f349"),  # 西瓜
    "干果蜜饯": ("mealdb", "Raisins"),
    # 肉禽蛋
    "肉蛋": ("collage", ("Beef", "Chicken", "Eggs")),
    "猪肉": ("mealdb", "Pork"),
    "牛肉": ("mealdb", "Beef"),
    "羊肉": ("mealdb", "Lamb"),
    "禽肉": ("mealdb", "Chicken"),
    "蛋类": ("mealdb", "Eggs"),
    "加工肉": ("mealdb", "Bacon"),
    # 水产
    "水产": ("collage", ("Salmon", "Prawns", "Mussels")),
    "鱼类": ("mealdb", "Salmon"),
    "虾蟹类": ("mealdb", "Prawns"),
    "贝类": ("mealdb", "Mussels"),
    "软体水产": ("mealdb", "Squid"),
    # 乳豆坚果
    "乳品": ("collage", ("Milk", "Yogurt", "Cheese")),
    "液态奶": ("mealdb", "Milk"),
    "酸奶": ("mealdb", "Yogurt"),
    "奶酪": ("mealdb", "Cheese"),
    "豆制品": ("mealdb", "Tofu"),
    "杂豆类": ("mealdb", "Chickpeas"),
    "坚果种子": ("mealdb", "Almonds"),
    # 谷薯主食
    "主食": ("collage", ("Rice", "Bread", "Spaghetti")),
    "谷物米面": ("mealdb", "Rice"),
    "全谷杂粮": ("mealdb", "Rolled_Oats"),
    "面食": ("mealdb", "Spaghetti"),
    "面包烘焙": ("mealdb", "Bread"),
    # 调味油脂
    "调味": ("collage", ("Soy_Sauce", "Cinnamon", "Olive_Oil")),
    "酱料": ("mealdb", "Soy_Sauce"),
    "香辛料": ("mealdb", "Cinnamon"),
    "食用油": ("mealdb", "Olive_Oil"),
    "糖与蜂蜜": ("mealdb", "Honey"),
    "腌渍菜": ("mealdb", "Dill_Pickles"),
    # 冷冻与其他
    "冷冻": ("collage", ("Ice_Cream", "Frozen_Peas")),
    "冷冻甜品": ("mealdb", "Ice_Cream"),
    "冷冻蔬菜": ("mealdb", "Frozen_Peas"),
    "饮品": ("mealdb", "Orange_Juice"),
    "酒类": ("mealdb", "Red_Wine"),
    "零食甜点": ("mealdb", "Pretzels"),
    "其他": ("twemoji", "1f9fa"),  # 购物篮
}

# 用于导出与测试的文件名 slug（与英文语义一致，便于排查图片是否对应）
CATEGORY_SLUGS: Dict[str, str] = {
    "蔬菜": "vegetables", "叶菜类": "leafy-greens", "花菜类": "brassicas",
    "根茎类": "root-vegetables", "瓜茄类": "fruiting-vegetables", "鲜豆类": "fresh-beans",
    "菌菇类": "mushrooms", "葱姜蒜": "alliums", "芽菜水生": "sprouts",
    "卷心菜类": "cabbages", "薯芋类": "tubers", "南瓜冬瓜": "squash",
    "水果": "fruits", "仁果类": "pome-fruits", "核果类": "stone-fruits",
    "浆果类": "berries", "柑橘类": "citrus", "热带水果": "tropical-fruits",
    "瓜果类": "melons", "干果蜜饯": "dried-fruits",
    "肉蛋": "meat-and-eggs", "猪肉": "pork", "牛肉": "beef", "羊肉": "lamb",
    "禽肉": "poultry", "蛋类": "eggs", "加工肉": "processed-meat",
    "水产": "seafood", "鱼类": "fish", "虾蟹类": "shrimp-and-crab",
    "贝类": "shellfish", "软体水产": "mollusks",
    "乳品": "dairy", "液态奶": "milk", "酸奶": "yogurt", "奶酪": "cheese",
    "豆制品": "soy-products", "杂豆类": "legumes", "坚果种子": "nuts-and-seeds",
    "主食": "staples", "谷物米面": "grains", "全谷杂粮": "whole-grains",
    "面食": "noodles-and-pasta", "面包烘焙": "bread-and-bakery",
    "调味": "seasonings", "酱料": "sauces", "香辛料": "spices",
    "食用油": "cooking-oil", "糖与蜂蜜": "sugar-and-honey", "腌渍菜": "pickles",
    "冷冻": "frozen", "冷冻甜品": "frozen-desserts", "冷冻蔬菜": "frozen-vegetables",
    "饮品": "beverages", "酒类": "alcohol", "零食甜点": "snacks", "其他": "other",
}

# 分类 -> 图片文件名（相对 webui/assets/categories/），文件名带可读英文 slug
CATEGORY_IMAGES: Dict[str, str] = {
    category: f"{index:02d}-{CATEGORY_SLUGS[category]}.{'svg' if source[0] in ('collage', 'twemoji') else 'png'}"
    for index, (category, source) in enumerate(IMAGE_SOURCES.items(), start=1)
}


def all_categories() -> Tuple[str, ...]:
    """按分组顺序展开所有分类。"""
    return tuple(c for _, cats in CATEGORY_GROUPS for c in cats)


def category_image(category: str) -> str:
    """返回分类对应的图片文件名；未知分类回退到「其他」。"""
    return CATEGORY_IMAGES.get(category, CATEGORY_IMAGES["其他"])


def image_url(category: str) -> str:
    """返回前端可访问的相对路径。"""
    return "assets/categories/" + category_image(category)


def category_group(category: str) -> str:
    """返回分类所属分组。"""
    for group, cats in CATEGORY_GROUPS:
        if category in cats:
            return group
    return "其他"


def validate_catalog() -> None:
    """校验分类、分组与图片的一一对应关系。"""
    flat = all_categories()
    if len(flat) != len(set(flat)):
        raise ValueError("分类存在重复")
    if set(flat) != set(IMAGE_SOURCES) or set(flat) != set(CATEGORY_SLUGS):
        raise ValueError("分类、图片来源与文件名 slug 不一致")
    if len(set(CATEGORY_IMAGES.values())) != len(flat):
        raise ValueError("图片文件名不唯一，无法保证一一对应")
