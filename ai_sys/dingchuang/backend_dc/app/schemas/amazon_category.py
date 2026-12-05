"""亚马逊类目 schema：类目路径统计结果 + 榜单链接维护。"""

from datetime import date, datetime

from pydantic import BaseModel, Field


class CategoryLinkItem(BaseModel):
    """一条待保存的类目链接；url 传空表示删除该映射。"""

    market: str
    category_path: str
    url: str | None = None


class CategoryLinkSaveIn(BaseModel):
    items: list[CategoryLinkItem] = Field(default_factory=list)


class CategoryLinkSaveResult(BaseModel):
    saved: int = 0
    cleared: int = 0
    errors: list[str] = Field(default_factory=list)


class CategoryPathOut(BaseModel):
    """一条 (站点, 类目路径) 的统计行。"""

    market: str
    category_path: str
    levels: list[str] = Field(default_factory=list, description="类目路径按层级拆开")
    category_small: str | None = Field(default=None, description="路径末级类目名")
    asin_count: int = 0
    bsr_count: int = Field(default=0, description="有小类BSR 的商品数")
    best_bsr: int | None = None
    worst_bsr: int | None = None
    latest_date: date | None = None
    url: str | None = None
    node_id: str | None = None
    updated_at: datetime | None = None
    updated_by: str | None = None
    project_id: int | None = Field(default=None, description="归属新品项目 id")
    project_path: str | None = Field(default=None, description="归属新品项目展示路径")
    link_only: bool = Field(
        default=False, description="只在链接表里存在、商品快照里没有这个类目（插件采集的）"
    )
    path_source: str | None = Field(default=None, description="路径来源，name-only 表示只记了末级")
    path_levels: int = Field(default=0, description="路径层级数，1 表示待补全")


class CategoryMarketGroup(BaseModel):
    """按站点分组的类目列表。"""

    market: str
    category_count: int = 0
    filled_count: int = 0
    asin_count: int = 0
    items: list[CategoryPathOut] = Field(default_factory=list)


class CategoryPage(BaseModel):
    total: int = 0
    filled: int = 0
    unclassified: int = Field(default=0, description="没有类目路径、无法归类的商品数")
    groups: list[CategoryMarketGroup] = Field(default_factory=list)


class CategoryProjectIn(BaseModel):
    """把一条类目改挂到某个新品项目（project_id 传 null 表示取消挂靠）。"""

    market: str
    category_path: str
    project_id: int | None = None


class CategoryProjectResult(BaseModel):
    ok: bool = False
    market: str | None = None
    category_path: str | None = None
    project_id: int | None = None
    project_path: str | None = None
    message: str | None = None


class AutoMatchIn(BaseModel):
    """自动匹配入参。"""

    market: str | None = Field(default=None, description="只跑某个站点，空表示全部")
    only_unfilled: bool = Field(default=True, description="只补还没配链接的类目")
    limit: int = Field(default=40, ge=1, le=200, description="本次最多尝试多少条")


class AutoMatchItem(BaseModel):
    """单条类目的匹配结果。"""

    market: str
    category_path: str
    status: str = Field(description="matched 完全命中 / partial 只命中上级 / missed 未命中 / blocked 站点被拦 / skipped 超出本次上限")
    node_id: str | None = None
    url: str | None = None
    matched_name: str | None = None
    matched_level: int | None = None
    levels_total: int = 0
    reason: str | None = None


class AutoMatchResult(BaseModel):
    tried: int = 0
    matched: int = 0
    partial: int = 0
    missed: int = 0
    blocked_markets: list[str] = Field(default_factory=list)
    items: list[AutoMatchItem] = Field(default_factory=list)
