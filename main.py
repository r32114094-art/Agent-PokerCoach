"""
扑克教练 Agent —— Gradio UI 入口
================================
提供一个可交互的对话界面，支持文字提问和图片上传分析。
包含调试面板，**实时**展示 Agent 的执行路径和工具调用过程。
"""

import asyncio
import gradio as gr

from agent import agent_chat
from session import AgentSession
from events import AgentEvent


# 当前会话实例
current_session = AgentSession()


async def respond(message, image, gradio_history):
    """处理用户消息，流式逐字输出 Agent 回答，实时更新调试面板"""
    global current_session

    if not message and not image:
        debug_md = current_session.get_debug_markdown()
        yield "", None, gradio_history, debug_md
        return

    # 构建用户消息显示
    display_msg = message or ""
    if image:
        display_msg = f"📷 [已上传图片] {display_msg}"

    # 立即显示用户消息 + 思考中占位
    gradio_history.append({"role": "user", "content": display_msg})
    gradio_history.append({"role": "assistant", "content": "🤔 思考中..."})
    yield "", None, gradio_history, current_session.get_debug_markdown()

    # 调用 Agent：async generator 模式，实时刷新调试面板
    final_answer = ""
    async for item in agent_chat(
        session=current_session,
        user_message=message,
        image_path=image,
    ):
        if isinstance(item, AgentEvent):
            # 每产生一个事件，立即刷新调试面板
            debug_md = current_session.get_debug_markdown()
            yield "", None, gradio_history, debug_md
        else:
            # item 是最终回答字符串
            final_answer = item

    # 流式逐字输出最终回答
    debug_md = current_session.get_debug_markdown()
    partial = ""
    for char in final_answer:
        partial += char
        gradio_history[-1] = {"role": "assistant", "content": partial}
        yield "", None, gradio_history, debug_md
        await asyncio.sleep(0.01)


def clear_history():
    """清空对话历史和调试日志"""
    global current_session
    current_session.clear()
    return [], "*已清空，等待新对话*"


# ── 构建 Gradio UI ──────────────────────────────────────────

with gr.Blocks(title="🃏 星球扑克教练") as app:
    gr.Markdown(
        """
        # 🃏 星球扑克教练
        基于 **ReAct Agent + PageIndex** 的智能扑克教练。
        支持文字提问和**图片上传分析**（Solver 截图、HUD 数据、牌桌截图等）。
        """
    )

    with gr.Row():
        # 左侧：对话区域
        with gr.Column(scale=7):
            chatbot = gr.Chatbot(label="对话", height=600)

            with gr.Row():
                msg = gr.Textbox(
                    label="你的问题",
                    placeholder="输入你的扑克问题...",
                    scale=7,
                    show_label=False,
                )
                image_input = gr.Image(
                    label="上传截图",
                    type="filepath",
                    scale=2,
                )
                send_btn = gr.Button("发送", variant="primary", scale=1)

            with gr.Row():
                clear_btn = gr.Button("🗑️ 清空对话")

        # 右侧：调试面板（始终可见）
        with gr.Column(scale=3):
            gr.Markdown("### 🔍 执行过程")
            debug_panel = gr.Markdown(
                value="*等待第一次对话...*",
                label="调试面板",
            )

    # 事件绑定
    msg.submit(
        respond,
        [msg, image_input, chatbot],
        [msg, image_input, chatbot, debug_panel],
    )
    send_btn.click(
        respond,
        [msg, image_input, chatbot],
        [msg, image_input, chatbot, debug_panel],
    )
    clear_btn.click(
        clear_history,
        outputs=[chatbot, debug_panel],
    )


if __name__ == "__main__":
    app.launch(
        server_name="127.0.0.1",
        server_port=7861,
        share=False,
    )
