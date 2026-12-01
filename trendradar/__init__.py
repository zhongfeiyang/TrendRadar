# coding=utf-8
"""
TrendRadar - 热点新闻聚合与分析工具

使用方式:
  python -m trendradar        # 模块执行
  trendradar                  # 安装后执行
"""

def __getattr__(name):
    if name == "AppContext":
        from trendradar.context import AppContext
        return AppContext
    raise AttributeError(name)

__version__ = "6.12.0"
__all__ = ["AppContext", "__version__"]
