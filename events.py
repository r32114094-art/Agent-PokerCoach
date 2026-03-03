"""
事件日志系统
============
结构化记录 Agent 执行过程中的每一步动作，
支持可视化调试和执行路径回放。
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class EventType(Enum):
    """Agent 执行过程中的事件类型"""
    AGENT_START = "agent_start"       # Agent 开始处理用户消息
    THINKING = "thinking"             # LLM 的思考过程（决策推理）
    LLM_CALL = "llm_call"            # 调用 LLM
    LLM_RESPONSE = "llm_response"    # LLM 返回（决定调用工具或直接回答）
    TOOL_CALL = "tool_call"          # 调用工具
    TOOL_RESULT = "tool_result"      # 工具返回结果
    TOOL_ERROR = "tool_error"        # 工具执行出错
    AGENT_END = "agent_end"          # Agent 完成，生成最终回答
    ERROR = "error"                  # 执行过程中出错


# 事件类型对应的 emoji，用于调试面板展示
EVENT_ICONS = {
    EventType.AGENT_START: "🚀",
    EventType.THINKING: "💭",
    EventType.LLM_CALL: "🧠",
    EventType.LLM_RESPONSE: "💬",
    EventType.TOOL_CALL: "🔧",
    EventType.TOOL_RESULT: "📦",
    EventType.TOOL_ERROR: "⚠️",
    EventType.AGENT_END: "✅",
    EventType.ERROR: "❌",
}


@dataclass
class AgentEvent:
    """单个 Agent 事件"""
    type: EventType
    data: dict = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)

    def to_markdown(self) -> str:
        """将事件格式化为 Markdown，用于调试面板展示"""
        icon = EVENT_ICONS.get(self.type, "•")
        time_str = self.timestamp.strftime("%H:%M:%S")

        if self.type == EventType.AGENT_START:
            msg = self.data.get("user_message", "")
            preview = msg[:50] + "..." if len(msg) > 50 else msg
            return f"{icon} `{time_str}` Agent 开始处理：{preview}"

        elif self.type == EventType.THINKING:
            thought = self.data.get("content", "")
            preview = thought[:120] + "..." if len(thought) > 120 else thought
            return f"{icon} `{time_str}` 思考：{preview}"

        elif self.type == EventType.LLM_CALL:
            round_num = self.data.get("round", "?")
            return f"{icon} `{time_str}` 第 {round_num} 轮 LLM 推理"

        elif self.type == EventType.LLM_RESPONSE:
            action = self.data.get("action", "unknown")
            if action == "tool_calls":
                tool_names = self.data.get("tool_names", [])
                return f"{icon} `{time_str}` LLM 决定调用工具: {', '.join(tool_names)}"
            else:
                return f"{icon} `{time_str}` LLM 直接生成回答"

        elif self.type == EventType.TOOL_CALL:
            name = self.data.get("tool_name", "?")
            args = self.data.get("arguments", {})
            args_preview = {}
            for k, v in args.items():
                s = str(v)
                args_preview[k] = s[:60] + "..." if len(s) > 60 else s
            return f"{icon} `{time_str}` 调用 `{name}`({args_preview})"

        elif self.type == EventType.TOOL_RESULT:
            name = self.data.get("tool_name", "?")
            result = self.data.get("result_preview", "")
            duration = self.data.get("duration_ms", 0)
            return f"{icon} `{time_str}` `{name}` 返回（{duration}ms）：{result[:100]}"

        elif self.type == EventType.TOOL_ERROR:
            name = self.data.get("tool_name", "?")
            error = self.data.get("error", "未知错误")
            return f"{icon} `{time_str}` `{name}` 出错：{error[:100]}"

        elif self.type == EventType.AGENT_END:
            total = self.data.get("total_duration_ms", 0)
            tool_count = self.data.get("tool_call_count", 0)
            rounds = self.data.get("total_rounds", 0)
            return (
                f"{icon} `{time_str}` 完成 | "
                f"{rounds} 轮推理 | {tool_count} 次工具调用 | 总耗时 {total}ms"
            )

        elif self.type == EventType.ERROR:
            error = self.data.get("error", "未知错误")
            return f"{icon} `{time_str}` 错误: {error}"

        return f"• `{time_str}` {self.type.value}: {self.data}"
