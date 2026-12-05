"""地址主数据模型：基础地址 + 地址使用记录。

基础地址（basic_addresses）= 一条可复用的地址资料，含中英文地址与服务商。
地址使用记录（basic_address_usages）= 业务记录，只存 company_id + address_id + 序号，
公司名称/地址简称不冗余；详细信息（中文/英文）由读接口按规则实时拼接：
    地址1 + " " + 序号 + 地址2
删除基础地址或公司主体前，必须校验是否仍被使用记录引用。
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

COUNTRY_MAINLAND = "mainland"
COUNTRY_HONGKONG = "hongkong"
COUNTRIES = [COUNTRY_MAINLAND, COUNTRY_HONGKONG]


class BasicAddress(Base):
    """基础地址：地址简称 / 服务商 / 国家 / 城市 / 地区 / 中英文地址1、2。"""

    __tablename__ = "basic_addresses"
    __table_args__ = (
        Index("ix_basic_addresses_agent", "agent"),
        Index("ix_basic_addresses_service_provider", "service_provider_id"),
        Index("ix_basic_addresses_country_city", "country", "city"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    address_short: Mapped[str] = mapped_column(String(128), index=True, comment="地址简称")
    agent: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="服务商（兼容旧数据，以 service_provider_id 为准）")
    service_provider_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="服务商 ID → basic_service_providers.id"
    )
    country: Mapped[str] = mapped_column(
        String(16), index=True, comment="国家 mainland/hongkong"
    )
    city: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="城市")
    district: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="地区")
    address1: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="地址1（中文）")
    address2: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="地址2（中文）")
    address1_en: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="地址1（英文）"
    )
    address2_en: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="地址2（英文）"
    )

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AddressUsage(Base):
    """地址使用记录：只存 company_id + address_id + 序号。"""

    __tablename__ = "basic_address_usages"
    __table_args__ = (
        Index("ix_address_usages_company", "company_id"),
        Index("ix_address_usages_address", "address_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(comment="公司主体 ID → basic_companies.id")
    address_id: Mapped[int] = mapped_column(comment="基础地址 ID → basic_addresses.id")
    seq: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="序号（01/A/3）")
    is_default: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="0", comment="是否默认地址（同公司唯一）"
    )
    status: Mapped[str] = mapped_column(
        String(16), default="active", server_default="active", comment="生效状态 active/invalid"
    )

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
