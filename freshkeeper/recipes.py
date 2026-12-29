"""离线家常菜谱库与"今天吃什么"推荐。

推荐逻辑优先考虑消耗临期食材，同时尽量保证材料齐全、做法简单。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import List, Optional, Tuple

from .expiry import EXPIRED, STATUS_WEIGHT, active_items, status_of
from .models import Item


@dataclass(frozen=True)
class Recipe:
    name: str
    ingredients: Tuple[str, ...]
    steps: str
    minutes: int
    tags: Tuple[str, ...] = ()


@dataclass
class Suggestion:
    recipe: Recipe
    matched: List[str]
    missing: List[str]
    urgent_items: List[Item]
    score: float


RECIPES: Tuple[Recipe, ...] = (
    Recipe("西红柿炒蛋", ("西红柿", "鸡蛋"), "西红柿切块、蛋液炒散，先炒蛋再炒番茄，加少许糖和盐翻匀。", 12, ("家常", "下饭")),
    Recipe("青椒土豆丝", ("土豆", "青椒"), "土豆切细丝泡水去淀粉，热油大火快炒，出锅前烹醋。", 15, ("素菜", "快手")),
    Recipe("蒜蓉西兰花", ("西兰花", "蒜"), "西兰花焯水 1 分钟，蒜末爆香后大火翻炒，盐调味。", 10, ("素菜", "清淡")),
    Recipe("番茄鸡蛋面", ("西红柿", "鸡蛋", "面条"), "番茄炒出汁加水煮开，下面条和打散的蛋花，撒葱花。", 15, ("主食", "一人食")),
    Recipe("蛋炒饭", ("鸡蛋", "米饭"), "隔夜饭打散，先炒蛋再下饭，大火炒至粒粒分明，加葱花。", 10, ("主食", "快手")),
    Recipe("白菜豆腐汤", ("白菜", "豆腐"), "白菜帮先炒软，加水与豆腐块煮 8 分钟，盐和白胡椒调味。", 18, ("汤羹", "清淡")),
    Recipe("紫菜蛋花汤", ("紫菜", "鸡蛋"), "水开后关小火淋入蛋液，放紫菜、盐和香油即可。", 8, ("汤羹", "快手")),
    Recipe("清炒时蔬", ("青菜", "蒜"), "蒜末爆香，下青菜大火快炒，加盐即起锅。", 8, ("素菜", "快手")),
    Recipe("香菇青菜", ("香菇", "青菜"), "香菇切片炒香，下青菜同炒，少许蚝油提味。", 12, ("素菜", "清淡")),
    Recipe("手撕包菜", ("包菜", "蒜"), "包菜手撕成块，干辣椒与蒜爆香，大火快炒烹醋。", 12, ("素菜", "下饭")),
    Recipe("蒜蓉茄子", ("茄子", "蒜"), "茄子蒸软或煎软，铺蒜蓉淋热油，加生抽和香油。", 18, ("素菜", "少油")),
    Recipe("凉拌黄瓜", ("黄瓜", "蒜"), "黄瓜拍碎切段，加蒜末、生抽、醋、香油拌匀冷藏 10 分钟。", 10, ("凉菜", "快手")),
    Recipe("凉拌西红柿", ("西红柿",), "西红柿切块撒白糖，静置 5 分钟出汁即可。", 5, ("凉菜", "快手")),
    Recipe("韭菜炒蛋", ("韭菜", "鸡蛋"), "鸡蛋炒散盛出，韭菜快炒断生后回锅，盐调味。", 10, ("家常", "下饭")),
    Recipe("肉末豆腐", ("猪肉", "豆腐"), "肉末炒香加生抽，下豆腐块轻推，勾薄芡撒葱花。", 18, ("家常", "下饭")),
    Recipe("土豆炖牛肉", ("土豆", "牛肉"), "牛肉焯水后加姜片炖 40 分钟，放土豆块再炖 15 分钟收汁。", 60, ("硬菜", "炖煮")),
    Recipe("萝卜炖牛腩", ("白萝卜", "牛腩"), "牛腩焯水炖 50 分钟，加萝卜块继续炖至透明，盐调味。", 70, ("硬菜", "炖煮")),
    Recipe("冬瓜排骨汤", ("冬瓜", "排骨"), "排骨焯水加姜片煮 30 分钟，下冬瓜片再煮 10 分钟。", 45, ("汤羹", "清淡")),
    Recipe("可乐鸡翅", ("鸡翅", "可乐"), "鸡翅两面煎金黄，倒可乐与生抽焖煮收汁。", 30, ("硬菜", "下饭")),
    Recipe("虾仁蒸蛋", ("虾仁", "鸡蛋"), "蛋液加 1.5 倍温水过筛，蒸 8 分钟后摆虾仁再蒸 3 分钟。", 20, ("清淡", "高蛋白")),
    Recipe("蒜蓉粉丝蒸虾", ("虾", "粉丝", "蒜"), "粉丝泡软垫底，虾开背铺蒜蓉，蒸 6 分钟淋热油。", 20, ("硬菜", "高蛋白")),
    Recipe("葱油拌面", ("面条", "葱"), "小葱慢炸至焦香，加生抽老抽熬汁，拌入煮好的面条。", 18, ("主食", "一人食")),
    Recipe("皮蛋瘦肉粥", ("皮蛋", "猪肉", "大米"), "米加水煮开转小火，加肉丝和皮蛋丁煮 20 分钟，撒葱花。", 35, ("主食", "早餐")),
    Recipe("黄瓜拌木耳", ("黄瓜", "木耳"), "木耳泡发焯水，与黄瓜片加蒜末、醋、生抽拌匀。", 15, ("凉菜", "清淡")),
    Recipe("鸡蛋蔬菜卷饼", ("鸡蛋", "面饼", "生菜"), "面饼加热，摊蛋皮、放生菜，卷起即可，适合早餐。", 12, ("主食", "早餐")),
    Recipe("水果酸奶杯", ("酸奶", "水果"), "酸奶倒入杯中，铺上切块水果，可加少许燕麦。", 5, ("早餐", "免开火")),
)


def _names_match(a: str, b: str) -> bool:
    """食材名匹配：完全相等或较短一方是另一方的一部分。"""
    a, b = a.strip(), b.strip()
    if not a or not b:
        return False
    if a == b:
        return True
    short, long = (a, b) if len(a) <= len(b) else (b, a)
    return len(short) >= 2 and short in long


def _find_matching(item: Item, ingredient: str) -> bool:
    return _names_match(item.name, ingredient) or _names_match(ingredient, item.name)


def suggest_recipes(
    items: List[Item],
    today: Optional[date] = None,
    limit: int = 5,
    recipes: Tuple[Recipe, ...] = RECIPES,
) -> List[Suggestion]:
    """按"先用掉快过期的食材 + 尽量材料齐全"给出菜谱建议。"""
    usable = [item for item in active_items(items) if status_of(item, today) != EXPIRED]
    suggestions: List[Suggestion] = []

    for recipe in recipes:
        matched_ingredients: List[str] = []
        missing: List[str] = []
        urgent: List[Item] = []
        urgency_score = 0.0

        for ingredient in recipe.ingredients:
            hits = [item for item in usable if _find_matching(item, ingredient)]
            if hits:
                matched_ingredients.append(ingredient)
                for item in hits:
                    status = status_of(item, today)
                    weight = STATUS_WEIGHT.get(status, 1)
                    urgency_score += weight
                    if weight >= 5 and item not in urgent:
                        urgent.append(item)
            else:
                missing.append(ingredient)

        coverage = len(matched_ingredients) / max(1, len(recipe.ingredients))
        if coverage < 0.6 or len(missing) > 1:
            continue

        score = urgency_score + coverage * 4 - len(missing) * 1.5
        suggestions.append(Suggestion(
            recipe=recipe, matched=matched_ingredients, missing=missing,
            urgent_items=urgent, score=round(score, 2),
        ))

    suggestions.sort(key=lambda s: (
        -s.score, -len(s.matched), s.recipe.minutes, s.recipe.name,
    ))
    return suggestions[:max(0, limit)]


def format_suggestions(suggestions: List[Suggestion]) -> str:
    lines = ["今天吃什么（优先消耗临期食材）"]
    if not suggestions:
        lines.append("  库存信息还不足，先添加几样食材吧。")
        return "\n".join(lines)

    for idx, sug in enumerate(suggestions, 1):
        recipe = sug.recipe
        lines.append(f"  {idx}. {recipe.name}（约 {recipe.minutes} 分钟）")
        lines.append(f"     已有：{'、'.join(sug.matched)}")
        if sug.missing:
            lines.append(f"     还缺：{'、'.join(sug.missing)}")
        if sug.urgent_items:
            names = "、".join(
                f"{item.name}({item.days_left()}天)" for item in sug.urgent_items
            )
            lines.append(f"     优先消耗：{names}")
        lines.append(f"     做法：{recipe.steps}")
    return "\n".join(lines)
