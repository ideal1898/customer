"""亚马逊 BSR 链接采集的入参/出参 schema（浏览器插件链路）。

历史说明：待认领队列下线后，入队（BsrLinkIngestIn/Result）、列表（BsrLinkPage）、
认领（BsrLinkClaimIn/Result）三组 schema 已随之删除。
"""

from datetime import datetime

from pydantic import BaseModel, Field


# ---------------- 插件登录 ----------------

class BsrPluginLoginIn(BaseModel):
    """插件用 ERP 账号登录，换一个长效 token（默认 30 天）。"""

    username: str = Field(min_length=1, max_length=64, description="ERP 账号")
    password: str = Field(min_length=1, max_length=128, description="ERP 密码")


class BsrPluginLoginOut(BaseModel):
    token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="有效期（秒）")
    username: str
    display_name: str | None = None


# ---------------- 插件直接配置类目链接 ----------------

class BsrCategoryLevel(BaseModel):
    """类目树的一层，插件从页面读到的原始层级。"""

    name: str = Field(description="该层类目名（页面语言）")
    node_id: str | None = Field(default=None, description="该层节点 id，拿不到就为空")


class BsrConfigInItem(BaseModel):
    market: str = Field(description="站点代码 US/DE/JP…")
    category_path: str = Field(
        default="", description="冒号分隔的类目全路径，与导入文件同格式；留空表示只按末级类目归档"
    )
    category_name: str | None = Field(
        default=None, max_length=120, description="末级类目名（必填，路径为空时用它归档）"
    )
    url: str = Field(description="榜单链接")
    node_id: str | None = Field(default=None, description="末级节点 id")
    list_type: str = Field(default="bsr", description="bsr / new")
    levels: list[BsrCategoryLevel] = Field(default_factory=list, description="层级明细，供审计")
    path_source: str | None = Field(
        default=None, description="dom/breadcrumb/title/slug/name-only/manual"
    )
    path_lang: str | None = Field(default=None, description="路径语言，如 en/de/ja")
    project_id: int | None = Field(default=None, description="归属新品项目 id，可为空")
    bind_project: bool = Field(
        default=False,
        description="是否按本次请求改写项目归属；false 时保持库里原值（老流程兼容）",
    )
    is_precise: bool | None = Field(
        default=None,
        description="精准类目：true 是 / false 否；不传表示保持原值",
    )


class BsrConfigIn(BaseModel):
    items: list[BsrConfigInItem] = Field(default_factory=list)
    source: str = Field(default="zniao-plugin")


class BsrConfigItemResult(BaseModel):
    is_precise: bool = False
    market: str
    category_path: str
    status: str = Field(
        description="created 新建 / updated 覆盖 / path_completed 补全路径 / unchanged 无变化 / "
        "pending 未绑定末级项目 / invalid 不可用"
    )
    node_id: str | None = None
    reason: str | None = None
    project_id: int | None = None
    project_path: str | None = None
    path_levels: int = 0


class BsrConfigResult(BaseModel):
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    invalid: int = 0
    items: list[BsrConfigItemResult] = Field(default_factory=list)


# ---------------- 插件回显：某条类目在 ERP 里的现状 ----------------

class BsrCategorySpecOut(BaseModel):
    """插件面板打开时回显：这条类目在 ERP 里是否已有、路径几级、挂在哪个项目。"""

    found: bool = False
    market: str
    category_path: str | None = None
    category_name: str | None = None
    node_id: str | None = None
    url: str | None = None
    path_source: str | None = None
    path_lang: str | None = None
    path_levels: int = 0
    project_id: int | None = None
    project_path: str | None = None
    is_precise: bool = False
    updated_at: datetime | None = None
