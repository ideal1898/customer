"""亚马逊类目共用助手。

旧口径（market + category_path）的类目 API 已随 amz_browse_node 表一起下线，
链接统一走 amazon_project_node（amz_bsr_link，项目 × 站点口径）。
本文件只保留节点解析与路径拆分：amazon_bsr_link / amazon_project_node 复用，口径一致。
"""

import re

# 类目路径层级分隔符：导入文件里半角、全角冒号混用，两种都认
PATH_SEP = re.compile(r"[:：]")

# 亚马逊榜单链接里的节点 id：?node=123456 / /gp/bestsellers/kitchen/123456 / /zgbs/...
NODE_PATTERNS = (
    re.compile(r"[?&]node=(\d{4,})"),
    re.compile(r"/gp/bestsellers/(?:[^/?#]+/)?(\d{4,})"),
    re.compile(r"/zgbs/(?:[^/?#]+/)?(\d{4,})"),
)


def split_path(path: str | None) -> list[str]:
    """把类目路径拆成层级数组，空段丢弃。"""
    if not path:
        return []
    return [part.strip() for part in PATH_SEP.split(path) if part and part.strip()]


def parse_node(url: str | None) -> str | None:
    """从榜单链接里解析亚马逊节点 id；纯数字直接当 node。"""
    text = (url or "").strip()
    if not text:
        return None
    if text.isdigit():
        return text
    for pattern in NODE_PATTERNS:
        matched = pattern.search(text)
        if matched:
            return matched.group(1)
    return None
