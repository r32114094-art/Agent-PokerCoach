"""
工具自动注册
============
通过装饰器 @register_tool 自动收集所有工具的定义和执行函数，
新增工具时只需在工具文件里加装饰器，无需改动 agent.py。
"""

import asyncio
import inspect
from dataclasses import dataclass
from typing import Callable


@dataclass
class ToolEntry:
    """注册表中的一条工具记录"""
    name: str                  # 工具名称
    definition: dict           # OpenAI Function Calling JSON Schema
    executor: Callable         # 执行函数
    is_async: bool             # 是否为异步函数


# 全局注册表
TOOL_REGISTRY: dict[str, ToolEntry] = {}


def register_tool(definition: dict, is_async: bool = False):
    """
    装饰器：自动注册工具函数。

    用法：
        @register_tool(TOOL_DEF)
        def my_tool(arg1, arg2):
            ...

        @register_tool(TOOL_DEF, is_async=True)
        async def my_async_tool(arg1, arg2):
            ...
    """
    def decorator(func):
        name = definition["function"]["name"]
        # 自动检测是否为异步函数
        actual_async = is_async or inspect.iscoroutinefunction(func)
        TOOL_REGISTRY[name] = ToolEntry(
            name=name,
            definition=definition,
            executor=func,
            is_async=actual_async,
        )
        return func
    return decorator


def get_all_tool_definitions() -> list[dict]:
    """获取所有已注册工具的 OpenAI JSON Schema 定义列表"""
    return [entry.definition for entry in TOOL_REGISTRY.values()]


async def execute_tool(name: str, arguments: dict, **extra_kwargs) -> str:
    """
    执行指定工具，带异常捕获和错误恢复。

    工具出错时返回结构化错误信息（而非抛异常），
    让 LLM 能看到错误并自行修正参数重试。

    参数:
        name: 工具名称
        arguments: LLM 传入的参数字典
        **extra_kwargs: 额外参数（如 api_key），会合并到 arguments 中

    返回:
        工具执行结果字符串，或错误信息
    """
    entry = TOOL_REGISTRY.get(name)
    if entry is None:
        return f"❌ 未知工具: {name}。可用工具: {', '.join(TOOL_REGISTRY.keys())}"

    # 合并额外参数
    merged_args = {**arguments, **extra_kwargs}

    # 只传入函数签名中定义的参数
    sig = inspect.signature(entry.executor)
    valid_args = {}
    for param_name in sig.parameters:
        if param_name in merged_args:
            valid_args[param_name] = merged_args[param_name]

    try:
        if entry.is_async:
            return await entry.executor(**valid_args)
        else:
            return entry.executor(**valid_args)
    except TypeError as e:
        return (
            f"❌ 工具 {name} 参数错误: {e}\n"
            f"请检查参数类型和名称是否正确，然后重试。"
        )
    except Exception as e:
        return (
            f"❌ 工具 {name} 执行出错: {type(e).__name__}: {e}\n"
            f"你可以尝试修改参数后重新调用。"
        )
