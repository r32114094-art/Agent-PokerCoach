"""
知识库搜索工具
==============
基于 PageIndex 的树搜索，从星球知识库中检索与问题相关的内容。
这是 Agent 最核心的工具——让教练的回答有据可依。
"""

from tools.registry import register_tool

import json
import os
import openai
import pageindex.utils as utils
from pageindex import PageIndexClient

# 全局缓存
_tree = None
_node_map = None


def _load_tree(cache_file):
    """加载树结构（带缓存）"""
    global _tree, _node_map
    if _tree is not None:
        return _tree, _node_map

    if not os.path.exists(cache_file):
        raise FileNotFoundError(
            f"树结构缓存文件不存在: {cache_file}\n"
            "请先运行 cookbook/pageindex_RAG_simple_demo.py 生成缓存。"
        )

    with open(cache_file, "r", encoding="utf-8") as f:
        _tree = json.load(f)
    _node_map = utils.create_node_mapping(_tree)
    return _tree, _node_map


@register_tool({
    "type": "function",
    "function": {
        "name": "search_knowledge_base",
        "description": (
            "在星球扑克知识库中搜索相关内容。"
            "适用于：扑克策略问题、心态管理、学习方法、GTO理论、"
            "具体文章内容查询等。返回相关文章的标题、页码和原文。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "搜索问题，例如：'如何应对tilt' 或 'GTO和剥削策略的区别'"
                }
            },
            "required": ["query"]
        }
    }
})
async def search_knowledge_base(query: str, api_key: str, cache_file: str,
                                 model: str = "gpt-4.1-mini") -> str:
    """
    在星球知识库中搜索与问题相关的内容。

    流程：
    1. 加载 PageIndex 树结构
    2. 将树结构（只含标题和摘要）+ 问题发给 LLM
    3. LLM 推理出哪些节点可能包含答案
    4. 提取这些节点的原文，返回给 Agent

    参数:
        query: 用户的搜索问题
        api_key: OpenAI API 密钥
        cache_file: 树结构缓存文件路径
        model: 树搜索用的 LLM 模型

    返回:
        格式化的搜索结果字符串，包含命中节点的标题、页码和原文
    """
    tree, node_map = _load_tree(cache_file)

    # 构建树搜索 Prompt
    tree_without_text = utils.remove_fields(tree.copy(), fields=['text'])
    search_prompt = f"""
你将获得一个问题和一个文档的树状结构。
每个节点包含节点 ID、节点标题和相应的摘要。
你的任务是找到所有可能包含问题答案的节点。

问题: {query}

文档树结构：
{json.dumps(tree_without_text, indent=2, ensure_ascii=False)}

请以以下 JSON 格式回复：
{{
    "thinking": "<你关于哪些节点与问题相关的思考过程>",
    "node_list": ["node_id_1", "node_id_2", ..., "node_id_n"]
}}
直接返回最终的 JSON 结构。不要输出其他任何内容。
"""

    # 调用 LLM 进行树搜索
    client = openai.AsyncOpenAI(api_key=api_key)
    response = await client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": search_prompt}],
        temperature=0,
    )

    result_text = response.choices[0].message.content.strip()
    result_json = json.loads(result_text)
    node_list = result_json.get("node_list", [])

    if not node_list:
        return "未在知识库中找到与该问题直接相关的内容。"

    # 格式化搜索结果
    output_parts = []
    for nid in node_list:
        if nid in node_map:
            node = node_map[nid]
            title = node.get("title", "未知")
            text = node.get("text", "")
            # 截取原文，避免返回过长
            if len(text) > 1500:
                text = text[:1500] + "..."
            output_parts.append(
                f"### 📄 {title}\n{text}"
            )

    return "\n\n---\n\n".join(output_parts)

