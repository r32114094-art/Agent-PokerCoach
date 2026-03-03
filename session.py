"""
会话管理
========
AgentSession 封装每个用户会话的完整状态，
替代原来散落在全局变量中的 chat_history。
"""

import uuid
import openai
from events import AgentEvent, EventType


class AgentSession:
    """
    单个用户会话的状态容器。

    包含：
    - 对话历史（OpenAI message 格式）
    - 对话摘要（截断旧历史前自动生成）
    - 事件日志（用于调试面板）
    """

    def __init__(self, session_id: str = None):
        self.session_id = session_id or str(uuid.uuid4())[:8]
        self.history: list[dict] = []     # OpenAI message 格式
        self.summary: str = ""            # 旧对话的摘要
        self.events: list[AgentEvent] = []

    def add_message(self, role: str, content: str):
        """添加一条对话消息到历史"""
        self.history.append({"role": role, "content": content})

    def add_event(self, event: AgentEvent):
        """记录一个执行事件"""
        self.events.append(event)

    async def trim_history(self, max_turns: int, api_key: str,
                           model: str = "gpt-4.1-mini"):
        """
        裁剪对话历史。截断前先让 LLM 生成摘要，保留关键上下文。

        参数:
            max_turns: 保留的最大轮数（一轮 = user + assistant）
            api_key: OpenAI API 密钥
            model: 用于生成摘要的模型（用便宜的模型）
        """
        max_messages = max_turns * 2
        if len(self.history) <= max_messages:
            return

        # 需要截断的旧消息
        old_messages = self.history[:-max_messages]

        # 用 LLM 生成摘要
        summary_prompt = (
            "请用 2-3 句话简洁总结以下对话的核心内容，"
            "保留关键信息（手牌、位置、对手类型、筹码量等）：\n\n"
        )
        for msg in old_messages:
            role_label = "学员" if msg["role"] == "user" else "教练"
            content = msg.get("content", "")
            if isinstance(content, str):
                summary_prompt += f"{role_label}：{content[:200]}\n"

        try:
            client = openai.AsyncOpenAI(api_key=api_key)
            response = await client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": summary_prompt}],
                temperature=0,
                max_tokens=200,
            )
            new_summary = response.choices[0].message.content.strip()

            # 合并新旧摘要
            if self.summary:
                self.summary = f"{self.summary}\n{new_summary}"
            else:
                self.summary = new_summary
        except Exception:
            # 摘要失败不影响主流程
            pass

        # 截断历史
        self.history = self.history[-max_messages:]

    def get_debug_markdown(self) -> str:
        """将所有事件格式化为 Markdown，用于调试面板"""
        if not self.events:
            return "*尚无执行记录*"
        lines = [event.to_markdown() for event in self.events]
        return "\n\n".join(lines)

    def clear(self):
        """清空会话的所有状态"""
        self.history.clear()
        self.summary = ""
        self.events.clear()
