"""
Agent 核心逻辑
==============
基于 OpenAI Function Calling 的 ReAct Agent 主循环。
LLM 自主决定何时调用哪个工具，循环直到生成最终回答。

架构亮点：
- 通过 tools.registry 自动发现所有已注册工具，新增工具零改动
- 通过 AgentSession 管理会话状态，支持多用户并发
- 通过 AgentEvent 记录每一步执行过程，支持可视化调试
- async generator 模式，支持流式刷新调试面板
- 对话摘要：长对话自动总结旧历史，保留关键上下文
- 工具错误恢复：工具出错不会崩溃，LLM 可自行修正重试
- 思考过程可视化：捕获 LLM 的决策推理，展示在调试面板
"""

import json
import time
import base64
import openai

from config import (
    OPENAI_API_KEY, AGENT_MODEL, SUMMARY_MODEL,
    TREE_SEARCH_MODEL, TREE_CACHE_FILE,
    TEMPERATURE, MAX_TOOL_ROUNDS, MAX_HISTORY_TURNS,
)
from prompts.coach_prompt import COACH_SYSTEM_PROMPT
from session import AgentSession
from events import AgentEvent, EventType

# 导入 tools 包，触发所有 @register_tool 装饰器
import tools  # noqa: F401
from tools.registry import get_all_tool_definitions, execute_tool


async def agent_chat(session: AgentSession, user_message: str,
                     image_path: str = None):
    """
    Agent 入口：async generator 模式的 ReAct 循环。

    每产生一个事件就 yield 一次，让 UI 可以实时刷新调试面板。
    最后一次 yield 返回最终回答文本。

    用法:
        async for event_or_answer in agent_chat(session, message):
            if isinstance(event_or_answer, AgentEvent):
                # 更新调试面板
            else:
                # event_or_answer 是最终回答字符串
    """
    start_time = time.time()
    tool_call_count = 0

    # 记录开始事件
    event = AgentEvent(
        type=EventType.AGENT_START,
        data={"user_message": user_message, "has_image": bool(image_path)},
    )
    session.add_event(event)
    yield event

    # ── 构建消息列表 ──
    system_content = COACH_SYSTEM_PROMPT

    # 如果有旧对话摘要，附加到 system prompt
    if session.summary:
        system_content += f"\n\n【之前的对话摘要】\n{session.summary}"

    messages = [{"role": "system", "content": system_content}]
    messages.extend(session.history)

    # 处理用户消息（支持图片）
    if image_path:
        with open(image_path, "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode("utf-8")
        user_content = [
            {"type": "text", "text": user_message or "请分析这张图片"},
            {"type": "image_url", "image_url": {
                "url": f"data:image/png;base64,{img_b64}"
            }}
        ]
        messages.append({"role": "user", "content": user_content})
    else:
        messages.append({"role": "user", "content": user_message})

    # ── ReAct 主循环 ──
    client = openai.AsyncOpenAI(api_key=OPENAI_API_KEY)
    all_tools = get_all_tool_definitions()

    for round_num in range(1, MAX_TOOL_ROUNDS + 1):
        # 记录 LLM 调用事件
        event = AgentEvent(
            type=EventType.LLM_CALL,
            data={"round": round_num},
        )
        session.add_event(event)
        yield event

        response = await client.chat.completions.create(
            model=AGENT_MODEL,
            messages=messages,
            tools=all_tools,
            tool_choice="auto",
            temperature=TEMPERATURE,
        )

        choice = response.choices[0]

        if choice.finish_reason == "tool_calls":
            # 捕获 LLM 的思考过程（如果有 content 字段）
            if choice.message.content:
                event = AgentEvent(
                    type=EventType.THINKING,
                    data={"content": choice.message.content},
                )
                session.add_event(event)
                yield event

            # LLM 决定调用工具
            tool_names = [tc.function.name for tc in choice.message.tool_calls]
            event = AgentEvent(
                type=EventType.LLM_RESPONSE,
                data={"action": "tool_calls", "tool_names": tool_names},
            )
            session.add_event(event)
            yield event

            messages.append(choice.message)

            for tool_call in choice.message.tool_calls:
                func_name = tool_call.function.name
                func_args = json.loads(tool_call.function.arguments)

                # 记录工具调用事件
                event = AgentEvent(
                    type=EventType.TOOL_CALL,
                    data={"tool_name": func_name, "arguments": func_args},
                )
                session.add_event(event)
                yield event

                # 执行工具（registry 内部已有异常捕获）
                tool_start = time.time()
                result = await execute_tool(
                    func_name, func_args,
                    api_key=OPENAI_API_KEY,
                    cache_file=TREE_CACHE_FILE,
                    model=TREE_SEARCH_MODEL,
                )
                tool_duration = int((time.time() - tool_start) * 1000)
                tool_call_count += 1

                # 判断是正常结果还是错误
                is_error = str(result).startswith("❌")
                if is_error:
                    event = AgentEvent(
                        type=EventType.TOOL_ERROR,
                        data={
                            "tool_name": func_name,
                            "error": str(result)[:200],
                            "duration_ms": tool_duration,
                        },
                    )
                else:
                    event = AgentEvent(
                        type=EventType.TOOL_RESULT,
                        data={
                            "tool_name": func_name,
                            "result_preview": str(result)[:200],
                            "duration_ms": tool_duration,
                        },
                    )
                session.add_event(event)
                yield event

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": str(result),
                })
        else:
            # LLM 直接回答
            answer = choice.message.content

            # 代码级防幻觉：没有调用知识库则强制移除虚构的参考来源
            used_kb = any(
                e.type == EventType.TOOL_CALL
                and e.data.get("tool_name") == "search_knowledge_base"
                for e in session.events
            )
            if not used_kb:
                lines = answer.split("\n")
                answer = "\n".join(
                    line for line in lines
                    if "参考来源" not in line and "参考文章" not in line
                )

            event = AgentEvent(
                type=EventType.LLM_RESPONSE,
                data={"action": "final_answer"},
            )
            session.add_event(event)
            yield event

            # 记录完成事件
            total_ms = int((time.time() - start_time) * 1000)
            event = AgentEvent(
                type=EventType.AGENT_END,
                data={
                    "total_duration_ms": total_ms,
                    "tool_call_count": tool_call_count,
                    "total_rounds": round_num,
                },
            )
            session.add_event(event)
            yield event

            # 更新对话历史
            session.add_message("user", user_message)
            session.add_message("assistant", answer)

            # 自动裁剪（含摘要）
            await session.trim_history(
                MAX_HISTORY_TURNS, OPENAI_API_KEY, SUMMARY_MODEL
            )

            # 最后 yield 回答文本
            yield answer
            return

    # 超过最大轮次
    error_msg = "抱歉，我在分析过程中遇到了问题，请重新提问。"
    event = AgentEvent(
        type=EventType.ERROR,
        data={"error": f"超过最大工具调用轮次({MAX_TOOL_ROUNDS})"},
    )
    session.add_event(event)
    yield event
    yield error_msg
