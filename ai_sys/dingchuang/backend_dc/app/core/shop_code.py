"""店铺业务编码 shop_code 生成。

规则集中登记在 SHOP_CODE_RULES：平台 -> (shop_name) -> code
新增平台必须在这里显式登记，否则创建店铺会抛 ShopCodeRuleMissingError，
报错自带「可复制给 AI」的修复提示词。
"""
from __future__ import annotations

import re
from typing import Callable

RuleFn = Callable[[str], str]

# 平台取值（与 app.models.shop / app.schemas.shop 的 PLATFORM 保持一致）
PLATFORM_AMAZON = "amazon"
PLATFORM_TIKTOK = "tiktok"
PLATFORM_WALMART = "walmart"

# ---- 规则表：新增平台在这里加一行 ---------------------------------
# 约定：小写前缀 + 下划线 + 规范化后的店铺名，全局唯一。
SHOP_CODE_RULES: dict[str, RuleFn] = {
    PLATFORM_AMAZON: lambda name: f"amz_{_normalize(name)}",
    # PLATFORM_TIKTOK: lambda name: f"tk_{_normalize(name)}",
    # PLATFORM_WALMART: lambda name: f"wm_{_normalize(name)}",
}
# --------------------------------------------------------------------

_RULE_IMPL_HINT = {
    "amazon":  "lambda name: f\"amz_{_normalize(name)}\"",
    "tiktok":  "lambda name: f\"tk_{_normalize(name)}\"",
    "walmart": "lambda name: f\"wm_{_normalize(name)}\"",
}


def _normalize(name: str) -> str:
    """店铺名 → 编码片段：去首尾空格、空白转下划线、只留字母数字下划线短横线。
    中文保留（MySQL utf8mb4 支持），如「主店铺_zhouyi」→「主店铺_zhouyi」。"""
    s = re.sub(r"\s+", "_", (name or "").strip())
    s = re.sub(r"[^\w\u4e00-\u9fff-]", "", s)
    return s.strip("_") or "unnamed"


class ShopCodeRuleMissingError(ValueError):
    """平台未登记 shop_code 规则。报错本身即修复工单，可直接复制给 AI。"""

    def __init__(self, platform: str, shop_name: str):
        self.platform = platform
        self.shop_name = shop_name
        self.supported = sorted(SHOP_CODE_RULES)
        super().__init__(self.human_text())

    def human_text(self) -> str:
        return (
            f"平台 {self.platform!r} 还没有配置店铺编码（shop_code）生成规则，"
            f"无法为店铺 {self.shop_name!r} 生成主表 ID，已拒绝创建（未写入数据库）。"
        )

    def ai_prompt(self) -> str:
        """整段可复制给 AI：问题、位置、要做什么、验证方法一次说清。"""
        hint = _RULE_IMPL_HINT.get(
            self.platform, f"lambda name: f\"{self.platform[:3]}_\" + _normalize(name)"
        )
        example_prefix = "amz_"
        return f"""我要补充店铺业务编码（shop_code）的 ID 生成规则，报错码 SHOP_CODE_RULE_MISSING。

【问题现场】
- 平台 platform = {self.platform!r}，店铺名 shop_name = {self.shop_name!r}
- 系统当前只为这些平台登记了规则：{", ".join(self.supported)}
- 因为 {self.platform!r} 没有规则，POST /shops 拒绝了这次创建，没有写库。

【我要的目标】
给 {self.platform!r} 增加一条规则：输入店铺名 → 输出全局唯一的 shop_code，
前缀风格对齐现有规则（小写平台缩写 + 下划线），例如 amazon 用的是 amz_。

【请按这几步改，走 git worktree 分支，别碰运行目录】
1. 打开 app/core/shop_code.py
2. 在 SHOP_CODE_RULES 字典里新增一行，参考实现：
       "{self.platform}": {hint},
3. 同时在同文件的 _RULE_IMPL_HINT 字典里加同样的一条，供报错文案提示用。
4. 如果 app/models/shop.py 和 app/schemas/shop.py 里的 PLATFORM 枚举还没有 {self.platform!r}，一并补上。
5. 建表补列：.venv/bin/python -m app.db.init_db（幂等，不碰现有数据）
6. 验证：调用 POST /shops，传 platform={self.platform!r}，确认返回的 shop_code 形如
   {example_prefix}xxx，且重复店铺名会报 SHOP_CODE_CONFLICT。

【约束】
- 不要改数据库自增主键 id，也不要动 seller_id（那是平台卖家标识，紫鸟采集要用）。
- shop_code 必须唯一，重复时返回 409，不要把重复行写进去。
- 报错要保持可复制：human_text / ai_prompt 两个方法不要删。"""

    def as_detail(self) -> dict:
        """给 HTTPException(detail=...) 用，前端可直接渲染。"""
        return {
            "code": "SHOP_CODE_RULE_MISSING",
            "message": self.human_text(),
            "platform": self.platform,
            "shop_name": self.shop_name,
            "supported_platforms": self.supported,
            "human_text": self.human_text(),
            "ai_prompt": self.ai_prompt(),
        }


class ShopCodeConflictError(ValueError):
    def __init__(self, code: str):
        self.code_value = code
        super().__init__(f"店铺编码 {code!r} 已存在，请改店铺名后重试")

    def as_detail(self) -> dict:
        return {
            "code": "SHOP_CODE_CONFLICT",
            "message": str(self),
            "shop_code": self.code_value,
            "hint": "shop_code = 前缀 + 店铺名，同名店铺会算出同一个编码；换一个店铺名即可。",
        }


def generate_shop_code(platform: str, shop_name: str) -> str:
    """按平台规则生成 shop_code。未登记平台抛 ShopCodeRuleMissingError。"""
    rule = SHOP_CODE_RULES.get(platform)
    if rule is None:
        raise ShopCodeRuleMissingError(platform, shop_name)
    code = rule(shop_name)
    if not code or not isinstance(code, str):
        raise ValueError(f"平台 {platform!r} 的规则返回了空编码，请检查 SHOP_CODE_RULES")
    if len(code) > 64:
        raise ValueError(f"生成的 shop_code 超过 64 字符：{code!r}")
    return code
