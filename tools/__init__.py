"""
工具包初始化
============
自动导入所有工具模块，触发 @register_tool 装饰器完成注册。
"""

# 导入所有工具模块，使装饰器自动注册
from tools import pot_odds         # noqa: F401
from tools import range_analyzer   # noqa: F401
from tools import equity_calculator  # noqa: F401
from tools import knowledge_base   # noqa: F401
