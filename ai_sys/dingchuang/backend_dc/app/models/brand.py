"""商标主数据模型：basic_brands（45 字段版）。

统一承载 US/EU/UK/CA/CN 五个法域的商标；业务唯一键 (jurisdiction, application_no)，
同键重复采集走幂等 upsert。数据来自各国商标局详情页只读采集 + 人工确认；
也支持基础资料「商标列表」手工 CRUD。字段口径与 output/trademark_basic_brands_schema.sql 一致。
"""

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Index, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

JURISDICTIONS = ("US", "EU", "UK", "CA", "CN")
JURISDICTION_LABELS = {
    "US": "美国", "EU": "欧盟", "UK": "英国", "CA": "加拿大", "CN": "中国",
}
BRAND_STATUS_ACTIVE = "active"


class Brand(Base):
    """商标：一行 = 一个法域的一个商标（按申请号唯一）。"""

    __tablename__ = "basic_brands"
    __table_args__ = (
        UniqueConstraint("jurisdiction", "application_no", name="uk_jurisdiction_app"),
        Index("idx_name", "name"),
        Index("idx_owner_name", "owner_name"),
        Index("idx_nice_classes", "nice_classes"),
        Index("idx_expiry_date", "expiry_date"),
        Index("idx_jurisdiction_status", "jurisdiction", "status_text"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    jurisdiction: Mapped[str] = mapped_column(String(8), nullable=False, default="US", comment="法域代码 US/EU/UK/CA/CN")
    office: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="商标局 USPTO/EUIPO/UKIPO/CIPO/CNIPA")
    name: Mapped[str] = mapped_column(String(64), nullable=False, comment="品牌/商标名称")
    application_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="申请号/序列号（唯一键组成）")
    registration_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="注册号")
    wordmark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="商标文字/名称")
    mark_type: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="商标类型")
    mark_literal: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="商标字面元素")
    vienna_code: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="维也纳分类码")
    basis: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="申请基础")
    application_reference: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="申请人参考号")
    nice_classes: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="尼斯大类，逗号分隔")
    goods_services: Mapped[str | None] = mapped_column(Text, nullable=True, comment="商品/服务描述全文")
    status_text: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="法律状态文本")
    status_live: Mapped[bool | None] = mapped_column(Boolean, nullable=True, comment="是否存活")
    status_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="状态生效日")
    case_status: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="案件状态说明")
    tm5_status: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="TM5 标准状态")
    owner_name: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="持有人标准名")
    owner_name_raw: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="持有人原始名")
    owner_id: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="持有人ID")
    owner_country: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="持有人所属国家代码")
    owner_address: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="持有人地址")
    owner_entity_type: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="持有人实体类型")
    owners_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="全部持有人原始JSON")
    agent_name: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="代理人名称")
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="代理人ID")
    agent_address: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="代理人地址")
    agent_email: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="代理人邮箱")
    filing_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="申请日")
    registration_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="注册日")
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="公告日")
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="到期日/续展日（临期计算）")
    source: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="数据来源 plugin/manual")
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="来源页面URL")
    collected_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="插件采集时间")
    synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="确认写入ERP时间")
    code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="品牌编码（手工）")
    logo_url: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="商标图样地址")
    sort: Mapped[int] = mapped_column(default=0, comment="排序")
    status: Mapped[str] = mapped_column(String(16), default=BRAND_STATUS_ACTIVE, comment="启用状态 active/disabled")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
