"""
底池赔率计算器
==============
帮助学员快速计算底池赔率、所需胜率和 EV。
"""

from tools.registry import register_tool


@register_tool({
    "type": "function",
    "function": {
        "name": "calculate_pot_odds",
        "description": "计算底池赔率和所需最低胜率。当学员提到具体的底池大小和下注金额时使用。",
        "parameters": {
            "type": "object",
            "properties": {
                "pot_size": {"type": "number", "description": "当前底池大小（bb 或具体金额）"},
                "bet_to_call": {"type": "number", "description": "需要跟注的金额"}
            },
            "required": ["pot_size", "bet_to_call"]
        }
    }
})
def calculate_pot_odds(pot_size: float, bet_to_call: float) -> str:
    """
    计算底池赔率和所需最低胜率。

    参数:
        pot_size: 当前底池大小（不含待跟注的金额）
        bet_to_call: 需要跟注的金额

    返回:
        格式化的计算结果字符串
    """
    if bet_to_call <= 0:
        return "跟注金额必须大于 0"

    total_pot = pot_size + bet_to_call
    pot_odds = bet_to_call / total_pot
    pot_odds_pct = pot_odds * 100

    # 赔率表示法（x:1）
    odds_ratio = (total_pot - bet_to_call) / bet_to_call

    result = (
        f"📊 底池赔率计算结果：\n"
        f"  底池大小: {pot_size}\n"
        f"  需跟注: {bet_to_call}\n"
        f"  跟注后总底池: {total_pot}\n"
        f"  底池赔率: {pot_odds_pct:.1f}%（即 {odds_ratio:.1f}:1）\n"
        f"  所需最低胜率: {pot_odds_pct:.1f}%\n"
        f"  解读: 你的手牌只要有超过 {pot_odds_pct:.1f}% 的胜率，跟注就是+EV的"
    )
    return result


@register_tool({
    "type": "function",
    "function": {
        "name": "calculate_ev",
        "description": "计算一个扑克决策的期望值(EV)。当需要判断某个决策是否盈利时使用。",
        "parameters": {
            "type": "object",
            "properties": {
                "win_probability": {"type": "number", "description": "赢的概率，0到1之间，例如 0.45 表示 45%"},
                "pot_if_win": {"type": "number", "description": "赢了能拿到的底池大小"},
                "cost": {"type": "number", "description": "这个决策的成本（跟注/下注金额）"}
            },
            "required": ["win_probability", "pot_if_win", "cost"]
        }
    }
})
def calculate_ev(win_probability: float, pot_if_win: float,
                 cost: float) -> str:
    """
    计算一个决策的期望值 (EV)。

    参数:
        win_probability: 赢的概率（0-1 之间）
        pot_if_win: 赢了能拿到的底池
        cost: 这个决策的成本（跟注/下注金额）

    返回:
        格式化的 EV 计算结果
    """
    ev = (win_probability * pot_if_win) - ((1 - win_probability) * cost)

    result = (
        f"📊 EV 计算结果：\n"
        f"  胜率: {win_probability * 100:.1f}%\n"
        f"  赢时收益: +{pot_if_win}\n"
        f"  输时损失: -{cost}\n"
        f"  EV = ({win_probability:.2f} × {pot_if_win}) - ({1 - win_probability:.2f} × {cost})\n"
        f"  EV = {ev:+.2f}\n"
        f"  结论: {'✅ 正EV，长期盈利的决策' if ev > 0 else '❌ 负EV，长期亏损的决策' if ev < 0 else '⚖️ EV为零，盈亏平衡'}"
    )
    return result


@register_tool({
    "type": "function",
    "function": {
        "name": "calculate_spr",
        "description": "计算SPR（筹码与底池比），并给出对应的策略建议。当学员提到筹码深度和底池时使用。",
        "parameters": {
            "type": "object",
            "properties": {
                "effective_stack": {"type": "number", "description": "有效筹码深度"},
                "pot_size": {"type": "number", "description": "当前底池大小"}
            },
            "required": ["effective_stack", "pot_size"]
        }
    }
})
def calculate_spr(effective_stack: float, pot_size: float) -> str:
    """
    计算 SPR（筹码与底池比）。

    参数:
        effective_stack: 有效筹码深度
        pot_size: 当前底池大小

    返回:
        SPR 值和策略建议
    """
    if pot_size <= 0:
        return "底池大小必须大于 0"

    spr = effective_stack / pot_size

    if spr <= 2:
        advice = "极低 SPR → 准备全压。顶对以上通常可以全压，诈唬频率应该很低。"
    elif spr <= 4:
        advice = "低 SPR → 大牌有利。超对/顶对顶踢脚通常是全压牌力，减少慢打。"
    elif spr <= 8:
        advice = "中等 SPR → 平衡打法。需要考虑位置和对手类型，既能做大价值也有诈唬空间。"
    elif spr <= 15:
        advice = "高 SPR → 谨慎出击。单对类手牌要小心，多考虑赔率补牌和隐含赔率。"
    else:
        advice = "极高 SPR → 隐含赔率主导。适合打投机手牌（小对子、同花连牌），大牌失去一些价值。"

    result = (
        f"📊 SPR 计算结果：\n"
        f"  有效筹码: {effective_stack}\n"
        f"  底池大小: {pot_size}\n"
        f"  SPR = {spr:.1f}\n"
        f"  策略建议: {advice}"
    )
    return result


