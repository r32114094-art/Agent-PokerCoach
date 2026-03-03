"""
手牌范围分析器
==============
根据位置和动作分析对手可能的手牌范围。
基于 GTO 标准范围的简化版本。
"""

from tools.registry import register_tool

# GTO 标准翻前范围（简化版，百分比表示该位置的开池范围宽度）
PREFLOP_RANGES = {
    "UTG": {
        "open": "AA-66, AKo-AJo, KQo, AKs-A9s, KQs-KJs, QJs, JTs, T9s（约 15% 的手牌）",
        "3bet_vs_open": "AA-QQ, AKs, AKo（约 4%，以价值为主）",
        "call_open": "JJ-77, AQo, AJs-ATs, KQs, QJs, JTs（约 8%）",
    },
    "MP": {
        "open": "AA-55, AKo-ATo, KQo-KJo, QJo, AKs-A7s, KQs-KTs, QJs-QTs, JTs, T9s, 98s（约 18%）",
        "3bet_vs_open": "AA-QQ, AKs, AKo（约 5%）",
        "call_open": "JJ-66, AQo-AJo, AJs-A9s, KQs-KTs, QJs, JTs, T9s（约 10%）",
    },
    "CO": {
        "open": "AA-44, AKo-A8o, KQo-KTo, QJo-QTo, JTo, AKs-A2s, KQs-K8s, QJs-Q9s, JTs-J9s, T9s-T8s, 98s-97s, 87s, 76s（约 25%）",
        "3bet_vs_open": "AA-TT, AKs-AJs, AKo-AQo, KQs（约 7%）",
        "call_open": "99-55, AJo-ATo, KQo, A9s-A2s, KJs-K9s, QJs-Q9s, JTs-J9s, T9s, 98s（约 13%）",
    },
    "BTN": {
        "open": "AA-22, AKo-A2o, KQo-K7o, QJo-Q8o, JTo-J8o, T9o-T8o, 98o, AKs-A2s, KQs-K2s, QJs-Q5s, JTs-J7s, T9s-T7s, 98s-96s, 87s-85s, 76s-75s, 65s-64s, 54s（约 40%）",
        "3bet_vs_open": "AA-JJ, AKs-ATs, AKo-AJo, KQs, A5s-A4s（约 9%，含部分诈唬）",
        "call_open": "TT-22, ATo-A7o, KQo-KTo, QJo, ATs-A2s, KJs-K6s, QJs-Q8s, JTs-J8s, T9s-T8s, 98s-97s, 87s-86s, 76s, 65s（约 20%）",
    },
    "SB": {
        "open": "AA-22, AKo-A5o, KQo-K9o, QJo-QTo, JTo, AKs-A2s, KQs-K5s, QJs-Q7s, JTs-J8s, T9s-T8s, 98s-97s, 87s-86s, 76s-75s, 65s, 54s（约 35%，对BB开池）",
        "3bet_vs_open": "AA-QQ, AKs-AJs, AKo, KQs, A5s-A4s（约 8%）",
        "call_open": "极少——SB 通常倾向 3bet 或弃牌策略",
    },
    "BB": {
        "open": "N/A（BB 不主动开池）",
        "3bet_vs_open": "AA-TT, AKs-ATs, AKo-AQo, KQs, A5s-A3s, KJs（约 10%，范围因对手位置变化大）",
        "call_open": "范围很宽，取决于对手位置和下注大小。通常 BB 会用有利底池赔率防守 40-60% 的手牌",
    },
}


@register_tool({
    "type": "function",
    "function": {
        "name": "analyze_range",
        "description": (
            "分析特定位置和动作下的 GTO 标准手牌范围。"
            "当学员问某个位置的开池/3bet/跟注范围时使用。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "position": {
                    "type": "string",
                    "description": "玩家位置: UTG, MP, CO, BTN, SB, BB",
                    "enum": ["UTG", "MP", "CO", "BTN", "SB", "BB"]
                },
                "action": {
                    "type": "string",
                    "description": "动作类型: open(开池), 3bet, call(跟注)",
                    "enum": ["open", "3bet", "call"]
                }
            },
            "required": ["position", "action"]
        }
    }
})
def analyze_range(position: str, action: str) -> str:
    """
    分析特定位置和动作下的 GTO 标准手牌范围。

    参数:
        position: 玩家位置（UTG/MP/CO/BTN/SB/BB）
        action: 动作类型（open/3bet/call 等）

    返回:
        该位置和动作对应的范围描述
    """
    position = position.upper().strip()
    action = action.lower().strip()

    # 标准化动作名称
    action_map = {
        "open": "open",
        "raise": "open",
        "开池": "open",
        "open raise": "open",
        "3bet": "3bet_vs_open",
        "3-bet": "3bet_vs_open",
        "三注": "3bet_vs_open",
        "call": "call_open",
        "跟注": "call_open",
        "cold call": "call_open",
    }
    action_key = action_map.get(action, action)

    if position not in PREFLOP_RANGES:
        return f"未知位置: {position}。可用位置: UTG, MP, CO, BTN, SB, BB"

    pos_data = PREFLOP_RANGES[position]
    if action_key not in pos_data:
        available = ", ".join(pos_data.keys())
        return f"{position} 位置没有 '{action}' 的数据。可用动作: {available}"

    range_desc = pos_data[action_key]

    result = (
        f"🃏 范围分析结果：\n"
        f"  位置: {position}\n"
        f"  动作: {action}\n"
        f"  GTO 标准范围: {range_desc}\n"
        f"  注意: 这是 GTO 基准范围，实战中应根据对手倾向和场景灵活调整"
    )
    return result


