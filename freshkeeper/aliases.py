"""食材别名与拼音首字母检索（纯标准库，零第三方依赖）。

目的：降低 334 种预设食材与日常库存的查找成本。
支持「土豆 / 马铃薯 / 洋芋」「西红柿 / 番茄」互相匹配，以及输入首字母（td、xhs、nn）。
"""

from __future__ import annotations

from typing import Dict, Iterable, Set, Tuple

# 常见别名 / 地方叫法：规范名 -> 别名列表
ALIASES: Dict[str, Tuple[str, ...]] = {
    "土豆": ("马铃薯", "洋芋", "山药蛋", "地蛋"),
    "西红柿": ("番茄", "圣女果", "洋柿子"),
    "红薯": ("地瓜", "番薯", "甘薯", "山芋"),
    "玉米": ("苞米", "棒子", "苞谷", "玉蜀黍"),
    "黄瓜": ("青瓜", "胡瓜"),
    "茄子": ("矮瓜", "落苏"),
    "菠萝": ("凤梨", "黄梨"),
    "草莓": ("士多啤梨", "红莓"),
    "香菜": ("芫荽", "胡荽"),
    "青菜": ("小白菜", "油菜", "上海青", "不结球白菜"),
    "白菜": ("大白菜", "结球白菜", "黄芽白"),
    "包菜": ("卷心菜", "圆白菜", "甘蓝", "高丽菜"),
    "西兰花": ("绿花菜", "青花菜"),
    "菜花": ("花椰菜", "白花菜"),
    "胡萝卜": ("红萝卜", "甘笋"),
    "白萝卜": ("莱菔", "萝卜"),
    "南瓜": ("金瓜", "倭瓜", "饭瓜"),
    "冬瓜": ("白瓜", "水瓜"),
    "苦瓜": ("凉瓜", "癞葡萄"),
    "丝瓜": ("水瓜", "胜瓜"),
    "青椒": ("柿子椒", "菜椒", "灯笼椒"),
    "辣椒": ("尖椒", "朝天椒", "小米辣"),
    "豆腐": ("水豆腐", "白豆腐", "豆花"),
    "牛奶": ("鲜奶", "纯牛奶", "牛乳"),
    "酸奶": ("优酪乳", "酸乳", "优格"),
    "鸡蛋": ("土鸡蛋", "蛋", "鲜蛋"),
    "猪肉": ("五花肉", "瘦肉", "里脊", "猪排"),
    "牛肉": ("牛腩", "牛腱", "肥牛"),
    "鸡肉": ("鸡胸肉", "鸡腿肉", "鸡翅"),
    "虾": ("基围虾", "大虾", "虾仁"),
    "大米": ("米", "粳米", "白米"),
    "面条": ("挂面", "拉面", "手擀面"),
    "面包": ("吐司", "切片面包"),
    "米饭": ("白饭", "饭"),
    "苹果": ("红富士", "青苹果"),
    "香蕉": ("甘蕉", "蕉子"),
    "橘子": ("桔子", "蜜橘", "柑橘"),
    "橙子": ("柳橙", "甜橙"),
    "柚子": ("文旦", "香栾"),
    "梨": ("雪梨", "鸭梨", "香梨"),
    "桃": ("桃子", "水蜜桃", "黄桃"),
    "葡萄": ("提子", "蒲桃"),
    "西瓜": ("寒瓜", "夏瓜"),
    "花生": ("落花生", "长生果"),
    "芝麻": ("胡麻", "脂麻"),
    "食用油": ("植物油", "花生油", "菜籽油", "色拉油"),
    "酱油": ("生抽", "老抽", "豉油"),
    "蚝油": ("牡蛎油", "蚝豉油"),
    "醋": ("陈醋", "米醋", "香醋"),
    "蒜": ("大蒜", "蒜头", "蒜瓣"),
    "姜": ("生姜", "老姜"),
    "葱": ("小葱", "香葱", "青葱"),
    "木耳": ("黑木耳", "云耳"),
    "银耳": ("白木耳", "雪耳"),
    "蘑菇": ("口蘑", "白蘑菇", "双孢菇"),
    "香菇": ("冬菇", "花菇"),
    "金针菇": ("益智菇", "朴菇"),
    "平菇": ("蚝菇", "侧耳"),
    "菠菜": ("红根菜", "波斯菜"),
    "芹菜": ("西芹", "药芹"),
    "莴笋": ("莴苣", "青笋"),
    "芦笋": ("石刁柏", "龙须菜"),
    "豆角": ("四季豆", "豇豆", "扁豆"),
    "毛豆": ("青豆", "大豆荚"),
    "豌豆": ("青豌豆", "荷兰豆"),
    "莲藕": ("藕", "莲菜"),
    "芋头": ("芋艿", "香芋", "芋"),
    "山药": ("淮山", "薯蓣"),
    "芒果": ("杧果", "芒果"),
    "火龙果": ("红龙果", "仙蜜果"),
    "猕猴桃": ("奇异果", "猕猴梨"),
    "榴莲": ("猫山王", "榴梿"),
    "山竹": ("莽吉柿", "凤果"),
    "荔枝": ("荔果", "丹荔"),
    "龙眼": ("桂圆", "福眼"),
    "核桃": ("胡桃", "羌桃"),
    "腰果": ("鸡腰果", "介寿果"),
    "杏仁": ("扁桃仁", "巴旦木"),
    "矿泉水": ("饮用水", "纯净水"),
}

# 拼音首字母表：按声母分组，覆盖 presets / categories / 全部别名用字。
INITIAL_CHARS: Dict[str, str] = {
    "a": "矮鹌",
    "b": "不便八冰包卜孢巴扁白百瓣棒柏波焙薄苞荸菠蒡饼鲍贝",
    "c": "侧彩糙草蚕醋餐菜葱",
    "ch": "产抽翅肠茶橙赤车陈鹑朝纯豉长",
    "d": "丹冬冻净刁大地多旦点淡灯淀蛋豆带",
    "e": "耳鹅",
    "f": "凤富方番肥腐粉福蜂饭",
    "g": "工干挂擀果柑枸格根桂瓜甘菇骨谷高蛤橄糕肝",
    "h": "哈寒海核荷红烘胡花淮黄黑猴蚝患火葫蒿馄",
    "j": "介加吉姜尖季坚基荚茎茭桔筋精粳菌蕉豇酱荠鸡鲫饺卷椒浆甲结脊腱芥苣酒金韭橘角",
    "k": "克咖口可开苦葵矿空",
    "l": "丽乐兰冷凉力厘拉料李栗梨柳栾榴榄淋炼腊癞芦荔莱莲萝落螺类粮绿老辣酪里铃零龙鲈蛎蜊喱梿笼藜蓝",
    "m": "墨密木末牡猕猫芒莽莓苗芒蔓蘑蜜馒麦麻米杧檬毛美面马魔",
    "n": "南女奶嫩柠糯腩艿牛",
    "o": "藕",
    "p": "品啤培平排朴杷枇泡片苹葡蒲螃皮",
    "q": "全其千巧切翘奇青泉淇禽秋杞枪荞芹茄荽球羌",
    "r": "乳仁热然肉软",
    "s": "三丝司斯四松桑笋素速酸蒜苏色蔬",
    "sh": "上参双圣士山扇手柿树生瘦石砂食薯熟菔葚蜀黍寿沙水胜",
    "t": "他体吐天头态提汤甜条桃糖苔萄蹄腿饨土茼调",
    "w": "丸五倭午味围文无物王豌威娃",
    "x": "仙咸夏小希杏心胸辛线香鲜虾蟹西雪苋须鳕",
    "y": "与云优叶夷意异椰柚芽药益盐眼燕洋液用油羽腌腰芋芸芫莴蓣薏衣越饮饯鸭鹰鱼鱿圆樱银羊玉",
    "z": "嘴子孜杂枣渍脂籽紫闸",
    "zh": "主制张整枝植楂榨汁智种章竹脂针闸猪芝",
}

CHAR_INITIALS: Dict[str, str] = {
    ch: initial for initial, chars in INITIAL_CHARS.items() for ch in chars
}

# 常见多音字 / 习惯简拼的备选首字母（例如「西红柿」常输 xhs 而非 xhsh）
ALT_INITIALS: Dict[str, str] = {"柿": "s", "薯": "s", "参": "c", "长": "z", "朝": "z"}


def initials(text: str) -> str:
    """提取中文拼音首字母；拉丁字母与数字原样保留（小写）。"""
    out = []
    for ch in str(text or "").lower():
        if ch in CHAR_INITIALS:
            out.append(CHAR_INITIALS[ch])
        elif ch.isascii() and ch.isalnum():
            out.append(ch)
    return "".join(out)


def initial_variants(text: str) -> Set[str]:
    """生成常见简拼变体（处理多音字/习惯省写）。"""
    chars = list(str(text or "").lower())
    out = {"".join(CHAR_INITIALS.get(c, c if c.isascii() and c.isalnum() else "") for c in chars)}
    for idx, ch in enumerate(chars):
        if ch in ALT_INITIALS:
            alt = chars[:]
            alt[idx] = ALT_INITIALS[ch]
            out.add("".join(CHAR_INITIALS.get(c, c if c.isascii() and c.isalnum() else "") for c in alt))
    return {v for v in out if v}


def canonical_name(name: str) -> str:
    """把别名归一到规范名；未命中别名时原样返回。"""
    clean = str(name or "").strip()
    for canonical, aliases in ALIASES.items():
        if clean == canonical or clean in aliases:
            return canonical
    return clean


def terms_for(name: str) -> Set[str]:
    """返回一个名称可匹配的全部关键词（原名、规范名、别名及其首字母）。"""
    clean = str(name or "").strip()
    if not clean:
        return set()
    base = canonical_name(clean)
    raw = {clean.lower(), base.lower()}
    raw.update(a.lower() for a in ALIASES.get(base, ()))
    out = set(raw)
    for term in raw:
        out.update(initial_variants(term))
    return out


def matches(query: str, name: str) -> bool:
    """判断查询词是否命中食材名（支持别名、子串、拼音首字母）。"""
    q = str(query or "").strip().lower()
    if not q:
        return True
    qi_variants = initial_variants(q)
    for term in terms_for(name):
        if q in term or any(qi in term for qi in qi_variants):
            return True
    # 中文子串直接匹配（如「小青菜」匹配「青菜」）
    if q in str(name or "").lower():
        return True
    return False


def match_any(query: str, names: Iterable[str]) -> bool:
    return any(matches(query, n) for n in names)


def coverage_report() -> Dict[str, list]:
    """检查预设、分类与别名中的汉字是否都有拼音首字母（用于测试与维护）。"""
    from .categories import CATEGORY_GROUPS
    from .models import CATEGORIES
    from .presets import CATEGORY_DEFAULTS, DATA as PRESET_DATA

    groups_text = ""
    for group in CATEGORY_GROUPS:
        groups_text += "".join(group) if isinstance(group, str) else "".join("".join(x) for x in group)
    vocab = "".join(PRESET_DATA.keys()) + "".join(CATEGORY_DEFAULTS.keys()) + "".join(CATEGORIES) + groups_text
    vocab += "".join(ALIASES.keys()) + "".join("".join(v) for v in ALIASES.values())
    chars = {ch for ch in vocab if "\u4e00" <= ch <= "\u9fff"}
    return {"missing": sorted(chars - set(CHAR_INITIALS)), "total": len(chars)}
