"""
手牌胜率计算器（Equity Calculator）
===================================
基于蒙特卡洛模拟的手牌对范围胜率计算工具。
移植自 poker-equity-calculator 项目（TypeScript → Python）。

支持的输入格式：
- 具体手牌: "AsKh", "TdTc"
- 范围: "QQ+", "AKs", "ATo+", "88-TT", "QQ+,AKs"
- 公共牌: "AhKd2c"（可选）
"""

from tools.registry import register_tool

import random
from itertools import combinations

# ── 常量 ──────────────────────────────────────────────────────

RANKS = "23456789TJQKA"
SUITS = "shdc"
RANK_MAP = {c: i for i, c in enumerate(RANKS)}       # '2'->0 ... 'A'->12
RANK_VALUES = {c: i + 2 for i, c in enumerate(RANKS)} # '2'->2 ... 'A'->14
SUIT_SYMBOLS = {"s": "♠", "h": "♥", "d": "♦", "c": "♣"}
HAND_RANK_NAMES = {
    1: "高牌", 2: "一对", 3: "两对", 4: "三条",
    5: "顺子", 6: "同花", 7: "葫芦", 8: "四条",
    9: "同花顺", 10: "皇家同花顺",
}


# ── 牌面工具 ──────────────────────────────────────────────────

def _card(rank_char: str, suit_char: str) -> tuple:
    """创建牌 -> (rank_value, suit_char)"""
    return (RANK_VALUES[rank_char.upper()], suit_char.lower())


def parse_card(s: str) -> tuple:
    """解析 'As' -> (14, 's')"""
    return _card(s[0], s[1])


def card_str(card: tuple) -> str:
    """(14, 's') -> 'A♠'"""
    rank_char = RANKS[card[0] - 2]
    return f"{rank_char}{SUIT_SYMBOLS[card[1]]}"


def card_key(card: tuple) -> str:
    """(14, 's') -> 'As' 用于去重"""
    return f"{RANKS[card[0] - 2]}{card[1]}"


def create_deck() -> list:
    """创建一副完整的 52 张牌"""
    return [(RANK_VALUES[r], s) for r in RANKS for s in SUITS]


# ── 手牌评估器 ────────────────────────────────────────────────

def _check_straight(sorted_values: list):
    """检查是否为顺子，返回最大牌点数或 None / 'wheel'"""
    unique = sorted(set(sorted_values), reverse=True)
    if len(unique) < 5:
        return None
    # 常规顺子
    if unique[0] - unique[4] == 4 and len(unique) >= 5:
        return unique[0]
    # Wheel: A-2-3-4-5
    if set([14, 5, 4, 3, 2]).issubset(set(unique)):
        return "wheel"
    return None


def _evaluate_5cards(cards: list) -> tuple:
    """
    评估 5 张牌，返回可比较的元组 (rank, *kickers)。
    rank: 1=高牌 ... 10=皇家同花顺
    """
    values = sorted([c[0] for c in cards], reverse=True)
    suits = [c[1] for c in cards]

    is_flush = len(set(suits)) == 1
    is_straight = _check_straight(values)

    # 统计点数
    from collections import Counter
    counter = Counter(values)
    # 按 (数量降序, 点数降序) 排列
    groups = sorted(counter.items(), key=lambda x: (x[1], x[0]), reverse=True)
    counts = [g[1] for g in groups]
    kickers = [g[0] for g in groups]

    # 皇家同花顺
    if is_flush and is_straight and is_straight != "wheel" and values[0] == 14 and values[4] == 10:
        return (10, 14)

    # 同花顺
    if is_flush and is_straight:
        high = 5 if is_straight == "wheel" else is_straight
        return (9, high)

    # 四条
    if counts[0] == 4:
        return (8,) + tuple(kickers)

    # 葫芦
    if counts[0] == 3 and counts[1] == 2:
        return (7,) + tuple(kickers)

    # 同花
    if is_flush:
        return (6,) + tuple(values)

    # 顺子
    if is_straight:
        high = 5 if is_straight == "wheel" else is_straight
        return (5, high)

    # 三条
    if counts[0] == 3:
        return (4,) + tuple(kickers)

    # 两对
    if counts[0] == 2 and counts[1] == 2:
        return (3,) + tuple(kickers)

    # 一对
    if counts[0] == 2:
        return (2,) + tuple(kickers)

    # 高牌
    return (1,) + tuple(values)


def evaluate_hand(cards: list) -> tuple:
    """
    从 5-7 张牌中找出最佳 5 张组合并评估。
    返回可比较的元组（越大越好）。
    """
    best = None
    for combo in combinations(cards, 5):
        value = _evaluate_5cards(list(combo))
        if best is None or value > best:
            best = value
    return best


# ── 范围解析器 ────────────────────────────────────────────────

def _parse_range_part(part: str) -> list:
    """
    解析单个范围部分，返回标准化手牌列表。
    如 'QQ+' -> ['QQ', 'KK', 'AA']
    如 'ATs' -> ['ATs']
    """
    import re
    part = part.strip()
    if not part:
        return []

    # 对子+: QQ+
    m = re.match(r'^([2-9TJQKA])\1\+$', part, re.I)
    if m:
        r = m.group(1).upper()
        idx = RANKS.index(r)
        return [f"{RANKS[i]}{RANKS[i]}" for i in range(idx, 13)]

    # 对子范围: 88-TT
    m = re.match(r'^([2-9TJQKA])\1-([2-9TJQKA])\2$', part, re.I)
    if m:
        r1, r2 = m.group(1).upper(), m.group(2).upper()
        i1, i2 = RANKS.index(r1), RANKS.index(r2)
        lo, hi = min(i1, i2), max(i1, i2)
        return [f"{RANKS[i]}{RANKS[i]}" for i in range(lo, hi + 1)]

    # 非对子+: ATs+, ATo+, AK+
    m = re.match(r'^([2-9TJQKA])([2-9TJQKA])([so])?\+$', part, re.I)
    if m:
        r1, r2 = m.group(1).upper(), m.group(2).upper()
        suited = m.group(3)
        if suited:
            suited = suited.lower()
        # 确保 r1 > r2
        if RANK_VALUES[r1] < RANK_VALUES[r2]:
            r1, r2 = r2, r1
        r1_idx = RANKS.index(r1)
        r2_idx = RANKS.index(r2)
        results = []
        for i in range(r2_idx, r1_idx):
            hand = f"{r1}{RANKS[i]}"
            if suited is None:
                results.extend([f"{hand}s", f"{hand}o"])
            else:
                results.append(f"{hand}{suited}")
        return results

    # 非对子范围: ATs-AJs, KQo-KTo
    m = re.match(
        r'^([2-9TJQKA])([2-9TJQKA])([so])?-([2-9TJQKA])([2-9TJQKA])([so])?$',
        part, re.I
    )
    if m:
        r1a, r2a = m.group(1).upper(), m.group(2).upper()
        suited_a = m.group(3)
        r1b, r2b = m.group(4).upper(), m.group(5).upper()
        suited_b = m.group(6)
        # 标准化
        if RANK_VALUES[r1a] < RANK_VALUES[r2a]:
            r1a, r2a = r2a, r1a
        if RANK_VALUES[r1b] < RANK_VALUES[r2b]:
            r1b, r2b = r2b, r1b
        if r1a != r1b:
            return []
        suited = (suited_a or suited_b or "").lower()
        i_a, i_b = RANKS.index(r2a), RANKS.index(r2b)
        lo, hi = min(i_a, i_b), max(i_a, i_b)
        results = []
        for i in range(lo, hi + 1):
            hand = f"{r1a}{RANKS[i]}"
            if not suited:
                results.extend([f"{hand}s", f"{hand}o"])
            else:
                results.append(f"{hand}{suited}")
        return results

    # 单一手牌: AA, AKs, AKo, AK
    m = re.match(r'^([2-9TJQKA])([2-9TJQKA])([so])?$', part, re.I)
    if m:
        r1, r2 = m.group(1).upper(), m.group(2).upper()
        suited = m.group(3)
        if suited:
            suited = suited.lower()
        if r1 == r2:
            return [f"{r1}{r2}"]
        if RANK_VALUES[r1] < RANK_VALUES[r2]:
            r1, r2 = r2, r1
        hand = f"{r1}{r2}"
        if suited is None:
            return [f"{hand}s", f"{hand}o"]
        return [f"{hand}{suited}"]

    return []


def parse_range(range_str: str) -> set:
    """解析完整范围字符串（逗号/空格分隔），返回标准化手牌集合"""
    import re
    result = set()
    parts = re.split(r'[,\s]+', range_str.strip())
    for part in parts:
        for hand in _parse_range_part(part):
            result.add(hand)
    return result


def _get_hand_combos(hand: str, dead: set) -> list:
    """
    将标准化手牌（如 'AKs'）展开为具体组合列表。
    dead: 已使用牌的 key 集合。
    """
    import re
    m = re.match(r'^([2-9TJQKA])([2-9TJQKA])([so])?$', hand, re.I)
    if not m:
        return []

    r1, r2 = m.group(1).upper(), m.group(2).upper()
    suited = m.group(3)
    if suited:
        suited = suited.lower()
    v1, v2 = RANK_VALUES[r1], RANK_VALUES[r2]
    combos = []

    if r1 == r2:
        # 对子：6 种组合
        for i in range(len(SUITS)):
            for j in range(i + 1, len(SUITS)):
                c1, c2 = (v1, SUITS[i]), (v1, SUITS[j])
                if card_key(c1) not in dead and card_key(c2) not in dead:
                    combos.append((c1, c2))
    elif suited == "s":
        # 同花：4 种组合
        for s in SUITS:
            c1, c2 = (v1, s), (v2, s)
            if card_key(c1) not in dead and card_key(c2) not in dead:
                combos.append((c1, c2))
    else:
        # 杂色：12 种组合
        for s1 in SUITS:
            for s2 in SUITS:
                if s1 != s2:
                    c1, c2 = (v1, s1), (v2, s2)
                    if card_key(c1) not in dead and card_key(c2) not in dead:
                        combos.append((c1, c2))
    return combos


def expand_range(range_set: set, dead: set = None) -> list:
    """将范围集合展开为所有具体手牌组合"""
    if dead is None:
        dead = set()
    result = []
    for hand in range_set:
        result.extend(_get_hand_combos(hand, dead))
    return result


def parse_specific_hand(hand_str: str) -> tuple:
    """解析具体手牌如 'AsKh' -> ((14,'s'), (13,'h')) 或 None"""
    s = hand_str.replace(" ", "")
    if len(s) != 4:
        return None
    try:
        c1 = parse_card(s[:2])
        c2 = parse_card(s[2:])
        return (c1, c2)
    except (KeyError, IndexError):
        return None


def is_specific_hand(s: str) -> bool:
    """判断是否为具体花色手牌（如 'AsKh'）"""
    return parse_specific_hand(s) is not None


# ── 蒙特卡洛胜率计算 ──────────────────────────────────────────

def parse_board(board_str: str) -> list:
    """解析公共牌字符串 'AhKd2c' -> [(14,'h'), (13,'d'), (2,'c')]"""
    if not board_str or not board_str.strip():
        return []
    s = board_str.replace(" ", "")
    cards = []
    for i in range(0, len(s), 2):
        try:
            cards.append(parse_card(s[i:i + 2]))
        except (KeyError, IndexError):
            pass
    return cards


@register_tool({
    "type": "function",
    "function": {
        "name": "calculate_equity",
        "description": (
            "计算手牌对范围的胜率（基于蒙特卡洛模拟）。"
            "当学员想知道自己的手牌对抗对手范围有多少胜率时使用。"
            "支持具体手牌（如 AsKh）和范围表示法（如 QQ+, AKs, 88-TT）。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "hero_hand": {
                    "type": "string",
                    "description": (
                        "玩家的手牌。可以是具体花色如 'AsKh'，"
                        "也可以是类型如 'AKo'（A-K杂色）、'AKs'（A-K同花）、'AA'（对子）"
                    ),
                },
                "villain_range": {
                    "type": "string",
                    "description": (
                        "对手的范围。支持格式：'QQ+'（QQ及以上对子）、"
                        "'ATs+'（AT同花及以上）、'88-TT'（88到TT的对子）、"
                        "'QQ+,AKs'（逗号分隔多个范围）"
                    ),
                },
                "board": {
                    "type": "string",
                    "description": (
                        "公共牌（可选）。如 'AhKd2c' 表示翻牌面。"
                        "留空表示翻前全下计算。"
                    ),
                },
            },
            "required": ["hero_hand", "villain_range"],
        },
    },
})
def calculate_equity(hero_hand: str, villain_range: str,
                     board: str = "", simulations: int = 100000) -> str:
    """
    计算手牌对范围的胜率。

    参数:
        hero_hand: 玩家手牌，如 "AsKh" 或 "AKo"
        villain_range: 对手范围，如 "QQ+,AKs" 或 "JJ"
        board: 公共牌，如 "AhKd2c"（可选）
        simulations: 模拟次数（默认 100,000）

    返回:
        格式化的胜率结果字符串
    """
    # 解析公共牌
    board_cards = parse_board(board)
    board_dead = {card_key(c) for c in board_cards}

    # 解析玩家手牌
    if is_specific_hand(hero_hand):
        hero_combos = [parse_specific_hand(hero_hand)]
    else:
        hero_range = parse_range(hero_hand)
        if not hero_range:
            return f"❌ 无法解析手牌: {hero_hand}"
        hero_combos = expand_range(hero_range, board_dead)

    if not hero_combos:
        return f"❌ 手牌 {hero_hand} 没有可用组合"

    # 解析对手范围
    villain_range_set = parse_range(villain_range)
    if not villain_range_set:
        return f"❌ 无法解析范围: {villain_range}"
    villain_combos = expand_range(villain_range_set, board_dead)
    if not villain_combos:
        return f"❌ 范围 {villain_range} 没有可用组合"

    # 蒙特卡洛模拟
    wins = 0
    ties = 0
    valid_sims = 0
    cards_to_deal = 5 - len(board_cards)

    for _ in range(simulations):
        # 随机选取英雄手牌
        hero = random.choice(hero_combos)
        used = board_dead | {card_key(hero[0]), card_key(hero[1])}

        # 过滤合法的对手组合并随机选取
        # 优化：先随机选，不合法就重试
        villain = None
        for _retry in range(20):
            v = random.choice(villain_combos)
            vk0, vk1 = card_key(v[0]), card_key(v[1])
            if vk0 not in used and vk1 not in used:
                villain = v
                break
        if villain is None:
            continue

        used.add(card_key(villain[0]))
        used.add(card_key(villain[1]))

        # 创建剩余牌组并随机发牌
        remaining = [c for c in create_deck() if card_key(c) not in used]
        deal = random.sample(remaining, cards_to_deal)
        full_board = board_cards + deal

        # 评估双方手牌
        hero_value = evaluate_hand(list(hero) + full_board)
        villain_value = evaluate_hand(list(villain) + full_board)

        if hero_value > villain_value:
            wins += 1
        elif hero_value == villain_value:
            ties += 1

        valid_sims += 1

    if valid_sims == 0:
        return "❌ 无法完成任何有效模拟，请检查手牌范围是否冲突"

    win_pct = (wins / valid_sims) * 100
    tie_pct = (ties / valid_sims) * 100
    lose_pct = 100 - win_pct - tie_pct
    equity = win_pct + tie_pct / 2

    # 格式化输出
    lines = [
        f"♠ 胜率分析结果",
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"你的手牌: {hero_hand}",
        f"对手范围: {villain_range}",
    ]
    if board:
        lines.append(f"公共牌:   {board}")
    lines.extend([
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"胜率:  {win_pct:.1f}%",
        f"平局:  {tie_pct:.1f}%",
        f"负率:  {lose_pct:.1f}%",
        f"总EQ:  {equity:.1f}%",
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"模拟次数: {valid_sims:,}",
    ])

    return "\n".join(lines)


