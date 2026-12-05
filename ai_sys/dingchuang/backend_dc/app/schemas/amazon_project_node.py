"""亚马逊类目（按项目末级）schema。"""

from datetime import datetime

from pydantic import BaseModel, Field


class CategoryPathCandidate(BaseModel):
    """项目在某站点下的一条类目路径及 ASIN 数。"""

    path: str
    asin_count: int = 0
    dirty: bool = Field(default=False, description="路径无法解析（如混入的 JSON 串）")


class ProjectSiteLinkOut(BaseModel):
    """一个站点下的一条类目榜单链接（项目 × 站点 × 类目）。"""

    node_id: str
    url: str
    category_name: str | None = None
    category_path: str | None = None
    path_source: str | None = None
    path_lang: str | None = None
    is_precise: bool = Field(default=False, description="精准类目：该产品真正所属的末级类目")
    updated_at: datetime | None = None
    updated_by: str | None = None


class ProjectSiteOut(BaseModel):
    """一个末级项目在一个站点的维护行（links 为多个类目）。"""

    market: str
    category_path: str | None = Field(default=None, description="参考路径（众数）")
    levels: list[str] = Field(default_factory=list)
    category_small: str | None = None
    category_name: str | None = Field(default=None, description="末级类目名（插件采集写入）")
    path_source: str | None = Field(default=None, description="路径来源：tree/title/name-only/manual")
    asin_count: int = 0
    best_bsr: int | None = None
    candidates: list[CategoryPathCandidate] = Field(default_factory=list)
    url: str | None = None
    node_id: str | None = None
    updated_at: datetime | None = None
    updated_by: str | None = None
    links: list[ProjectSiteLinkOut] = Field(
        default_factory=list,
        description="该站点下已采的类目链接（一个项目一个站点可以有多个类目）",
    )
    link_count: int = 0


class ProjectBrief(BaseModel):
    id: int
    name: str
    parent_id: int | None = None
    parent_name: str | None = None
    status: str | None = None
    is_leaf: bool = True


class ProjectDetailOut(BaseModel):
    """选中项目的详情：头部统计 + 站点维护行。"""

    project: ProjectBrief
    site_count: int = 0
    filled_count: int = 0
    link_count: int = Field(default=0, description="已采类目链接总条数")
    asin_count: int = 0
    candidate_count: int = 0
    sites: list[ProjectSiteOut] = Field(default_factory=list)


class ProjectLeafStat(BaseModel):
    """左树上一个末级项目的计数。"""

    id: int
    name: str
    status: str | None = None
    site_count: int = 0
    filled_count: int = 0
    asin_count: int = 0
    path_count: int = 0
    markets: list[str] = Field(default_factory=list, description="该项目有 ASIN 的站点集合")
    filled_markets: list[str] = Field(default_factory=list, description="已配链接的站点集合")


class ProjectGroupOut(BaseModel):
    id: int
    name: str
    status: str | None = None
    leaves: list[ProjectLeafStat] = Field(default_factory=list)
    site_count: int = 0
    filled_count: int = 0
    asin_count: int = 0
    markets: list[str] = Field(default_factory=list, description="组内所有末级站点的并集")
    filled_markets: list[str] = Field(default_factory=list)


class ProjectTreeOut(BaseModel):
    leaf_total: int = 0
    site_total: int = 0
    filled_total: int = 0
    asin_total: int = 0
    unassigned_asin: int = Field(default=0, description="没有归到任何项目的 ASIN 数")
    groups: list[ProjectGroupOut] = Field(default_factory=list)


class ProjectNodeItem(BaseModel):
    """一条待保存的链接；url 传空表示删除。

    插件采集时会带上从页面读到的 node_id / 类目名 / 类目路径；
    ERP 页面手工维护只传 url，其余留空即可。
    """

    project_id: int
    market: str
    url: str | None = None
    list_type: str = "bsr"
    node_id: str | None = Field(default=None, description="亚马逊节点 id，不传则从 url 解析")
    category_path: str | None = Field(default=None, description="页面读到的类目路径（冒号分隔），优先于 ASIN 众数")
    category_name: str | None = Field(default=None, description="末级类目名")
    path_source: str | None = Field(default=None, description="tree/heading/title/slug/name-only/manual")
    path_lang: str | None = Field(default=None, description="路径语言 en/de/ja")
    is_precise: bool | None = Field(
        default=None,
        description="精准类目：true 是 / false 否；不传表示保持原值（只改链接时不冲掉标记）",
    )


class ProjectNodeItemResult(BaseModel):
    project_id: int
    market: str
    list_type: str = "bsr"
    status: str = Field(description="created 新建 / updated 覆盖 / unchanged 无变化 / cleared 清空 / invalid 未通过")
    category_name: str | None = None
    category_path: str | None = None
    path_levels: int = 0
    node_id: str | None = None
    url: str | None = None
    is_precise: bool = False
    reason: str | None = None


class ProjectNodeSaveIn(BaseModel):
    items: list[ProjectNodeItem] = Field(default_factory=list)


class ProjectNodeSaveResult(BaseModel):
    saved: int = 0
    cleared: int = 0
    errors: list[str] = Field(default_factory=list)
    items: list[ProjectNodeItemResult] = Field(default_factory=list, description="逐条结果，插件面板用")


class NodeOwnerOut(BaseModel):
    is_precise: bool = Field(default=False, description="精准类目：该产品真正所属的末级类目")
    """某站点某个节点 id 已挂在哪些项目下（插件面板打开时提示用）。"""

    project_id: int
    project_path: str
    url: str | None = None
    category_path: str | None = None
    category_name: str | None = None
    updated_at: datetime | None = None


class NodeLookupOut(BaseModel):
    found: bool = False
    market: str = ""
    node_id: str = ""
    owners: list[NodeOwnerOut] = Field(default_factory=list)


class ProjectAutoMatchIn(BaseModel):
    project_id: int | None = Field(default=None, description="只跑某个项目，空表示全部末级项目")
    market: str | None = Field(default=None, description="只跑某个站点")
    only_unfilled: bool = True
    limit: int = Field(default=12, ge=1, le=100)


class ProjectAutoMatchItem(BaseModel):
    project_id: int
    project_name: str
    market: str
    category_path: str | None = None
    status: str = Field(
        description="matched 末级命中 / partial 只到上级 / missed 未命中 / "
        "blocked 站点被拦 / skipped 超出本次上限 / nopath 没有可用参考路径"
    )
    node_id: str | None = None
    url: str | None = None
    matched_name: str | None = None
    matched_level: int | None = None
    levels_total: int = 0
    reason: str | None = None


class ProjectAutoMatchResult(BaseModel):
    tried: int = 0
    matched: int = 0
    partial: int = 0
    missed: int = 0
    blocked_markets: list[str] = Field(default_factory=list)
    items: list[ProjectAutoMatchItem] = Field(default_factory=list)


class UnassignedRow(BaseModel):
    market: str
    category_path: str
    asin_count: int = 0
    dirty: bool = False


class UnassignedOut(BaseModel):
    total: int = 0
    rows: list[UnassignedRow] = Field(default_factory=list)


class MarketMetaOut(BaseModel):
    """站点维表一行：站点代码 → 站组（区域）+ 国家中文名。"""

    market: str
    country_cn: str
    region_name: str
    currency: str | None = None
    home_url: str | None = None
    sort: int = 0


class MarketsOut(BaseModel):
    regions: list[str] = Field(default_factory=list)
    markets: list[MarketMetaOut] = Field(default_factory=list)
