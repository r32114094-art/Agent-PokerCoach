# 🃏 星球扑克教练 Agent —— 项目说明文档

---

## 一、项目概述

**星球扑克教练 Agent** 是一个基于 ReAct（Reasoning and Acting）架构的智能扑克教练系统。

它通过 OpenAI Function Calling 机制，让 LLM 自主决定何时调用计算工具、何时检索知识库、何时直接回答，模拟一个真实教练的思维过程。

**核心定位**：不是简单的"ChatGPT 套壳"，而是一个具备**领域工具链**、**知识检索**、**状态管理**和**可观测性**的完整 Agent 系统。

---

## 二、发展历程

### 阶段 1：原型验证（v0.1）

最初版本是一个简单的 LLM + Prompt 系统：
- 使用 OpenAI API 直接对话
- 通过 Prompt Engineering 赋予教练人格
- 无工具调用能力，完全依赖 LLM 通用知识

**问题**：LLM 的扑克知识有限且不准确，无法进行精确计算。

### 阶段 2：工具链集成（v0.2）

引入 OpenAI Function Calling，让 Agent 具备了精确计算能力：
- `calculate_pot_odds`：底池赔率计算
- `calculate_ev`：期望值（EV）分析
- `calculate_spr`：筹码底池比（SPR）策略建议
- `analyze_range`：GTO 翻前范围查询

**问题**：工具都是规则计算，无法回答"如何应对 tilt"这类策略/心态问题。

### 阶段 3：知识库检索（v0.3）

集成 PageIndex 树搜索，接入星球知识库：
- `search_knowledge_base`：基于语义的树结构检索
- 支持从知识库文章中提取与问题相关的段落
- 让教练的回答"有据可依"

**问题**：知识库搜索只返回文章标题和页码，缺少精确胜率数据。

### 阶段 4：胜率计算器（v0.4）

移植 poker-equity-calculator 项目（TypeScript → Python）：
- `calculate_equity`：基于蒙特卡洛模拟的手牌对范围胜率计算
- 支持具体手牌（AsKh）和范围表示法（QQ+, AKs, 88-TT）
- 支持翻前和翻后（指定公共牌）计算

**问题**：架构使用了 Skill Pipeline（技能管线），新增场景需要手写流程，不够灵活。

### 阶段 5：架构重构（v1.0）—— 当前版本

彻底移除 Skill Pipeline，重构为纯 ReAct Agent：

| 改动 | 说明 |
|------|------|
| 删除 `classifier.py` | 不再需要问题分类器 |
| 删除 `skills.py` | 不再需要预定义技能管线 |
| 新增 `tools/registry.py` | 装饰器自动注册，新增工具零改动 |
| 新增 `session.py` | AgentSession 会话管理，支持多用户 |
| 新增 `events.py` | 事件日志系统，执行过程完全可观测 |
| 重构 `agent.py` | 纯 ReAct 循环 + async generator 流式输出 |
| 重构 `main.py` | Gradio UI + 实时调试面板 |

额外增强：
- **对话记忆摘要**：长对话自动总结旧历史，不丢失关键上下文
- **工具错误恢复**：工具出错不崩溃，LLM 可自行修正参数重试
- **思考过程可视化**：调试面板展示 LLM 的决策推理
- **防幻觉机制**：代码级过滤，防止 LLM 编造虚假引用

---

## 三、当前架构

```
扑克教练Agent/
├── config.py                  ← 配置文件（API 密钥、模型、路径）
├── agent.py                   ← Agent 核心 ReAct 循环（async generator）
├── session.py                 ← 会话状态管理（AgentSession）
├── events.py                  ← 事件日志系统（AgentEvent）
├── main.py                    ← Gradio UI 入口 + 实时调试面板
├── prompts/
│   └── coach_prompt.py        ← 教练人格 Prompt
└── tools/
    ├── __init__.py             ← 自动导入触发工具注册
    ├── registry.py             ← @register_tool 装饰器
    ├── knowledge_base.py       ← 知识库搜索（PageIndex 树搜索）
    ├── pot_odds.py             ← 赔率/EV/SPR 计算
    ├── range_analyzer.py       ← GTO 翻前范围分析
    └── equity_calculator.py    ← 蒙特卡洛胜率计算
```

### 数据流

```
用户提问
  │
  ▼
AgentSession（记录历史 + 摘要）
  │
  ▼
agent_chat()  ←── ReAct 循环 ──┐
  │                              │
  │  LLM 推理（GPT-4.1）         │
  │  ├── 直接回答 → 返回         │
  │  └── 调用工具 ↓              │
  │                              │
  │  execute_tool()              │
  │  ├── 赔率计算（同步）         │
  │  ├── 范围分析（同步）         │
  │  ├── 胜率计算（同步）         │
  │  └── 知识库搜索（异步）       │
  │                              │
  │  结果返回给 LLM ─────────────┘
  │
  ▼
AgentEvent 事件流（yield 每一步）
  │
  ▼
Gradio UI（实时调试面板 + 逐字输出）
```

---

## 四、核心设计模式

### 4.1 装饰器自动注册

```python
# 新增工具只需 3 步：
# 1. 写函数 + 加装饰器
@register_tool({
    "type": "function",
    "function": {
        "name": "my_tool",
        "description": "工具描述",
        "parameters": { ... }
    }
})
def my_tool(arg1, arg2):
    return "结果"

# 2. 在 tools/__init__.py 加一行 import
# 3. 完毕。不需要改 agent.py
```

### 4.2 会话管理 + 对话摘要

```python
# AgentSession 封装每个用户的完整状态
session = AgentSession()
session.history    # 对话历史（OpenAI message 格式）
session.summary    # 旧对话的摘要（超过 20 轮自动生成）
session.events     # 执行事件日志（用于调试面板）
```

当对话历史超过 `MAX_HISTORY_TURNS`（默认 20 轮），系统会：
1. 用 LLM 将旧历史总结为摘要
2. 截断旧消息，只保留最近的历史
3. 将摘要附加到 system prompt 中

### 4.3 事件驱动的可观测性

```python
# 每个关键步骤都会产生 AgentEvent
EventType.AGENT_START    # 🚀 开始处理
EventType.THINKING       # 💭 LLM 思考过程
EventType.LLM_CALL       # 🧠 调用 LLM
EventType.LLM_RESPONSE   # 💬 LLM 返回
EventType.TOOL_CALL      # 🔧 调用工具
EventType.TOOL_RESULT    # 📦 工具结果
EventType.TOOL_ERROR     # ⚠️ 工具出错
EventType.AGENT_END      # ✅ 完成
```

### 4.4 防幻觉机制

双层防护：
1. **Prompt 层**：明确告诉 LLM "没调用知识库就不要写参考来源"
2. **代码层**：检查本轮是否调用了 `search_knowledge_base`，如果没有则自动删除回答中的"参考来源"行

---

## 五、工具清单

| 工具名 | 类型 | 说明 | 输入示例 |
|--------|------|------|---------|
| `calculate_pot_odds` | 同步 | 底池赔率 + 所需最低胜率 | pot=30, bet=20 |
| `calculate_ev` | 同步 | 期望值计算 | win_prob=0.45, pot=50, cost=20 |
| `calculate_spr` | 同步 | 筹码底池比 + 策略建议 | stack=100, pot=20 |
| `analyze_range` | 同步 | GTO 翻前范围查询 | position=BTN, action=open |
| `calculate_equity` | 同步 | 蒙特卡洛胜率计算 | hero=AKo, villain=QQ+,AKs |
| `search_knowledge_base` | 异步 | PageIndex 树搜索知识库 | query="如何应对 tilt" |

---

## 六、模型分工

| 模型 | 配置项 | 用途 | 选择理由 |
|------|--------|------|---------|
| GPT-4.1 | `AGENT_MODEL` | Agent 推理 + 工具决策 + 最终回答 | 推理能力强，工具调用准确 |
| GPT-4.1-mini | `TREE_SEARCH_MODEL` | PageIndex 树节点定位 | 简单路由任务，降低成本 |
| GPT-4.1-mini | `SUMMARY_MODEL` | 对话历史摘要 | 摘要任务不需要强推理 |

---

## 七、运行方式

```powershell
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置 API 密钥（在 config.py 中或设环境变量）

# 3. 启动
python main.py

# 4. 浏览器打开 http://localhost:7861
```

---

## 八、测试场景

| # | 问题 | 预期行为 |
|---|------|---------|
| 1 | "你好" | 直接回答，0 次工具调用 |
| 2 | "底池 30bb，对手下注 20bb" | 调用 `calculate_pot_odds` |
| 3 | "BTN 开池范围？" | 调用 `analyze_range` |
| 4 | "AKo 对 QQ+ 的胜率？" | 调用 `calculate_equity` |
| 5 | "如何应对 tilt？" | 调用 `search_knowledge_base` |
| 6 | 故意传错参数 | 工具报错，LLM 修正后重试 |
| 7 | 连续对话 20+ 轮 | 自动摘要旧历史 |
