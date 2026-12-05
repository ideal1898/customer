from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

# 物流单状态：0=已取消 1=待发货 2=已发货 3=运输中 4=已签收 5=异常
SHIPMENT_STATUSES: dict[int, str] = {
    0: "已取消",
    1: "待发货",
    2: "已发货",
    3: "运输中",
    4: "已签收",
    5: "异常",
}


class LogisticsProvider(Base):
    """物流商档案：快递/空运/海运/海外仓等合作方，手工维护。"""

    __tablename__ = "logistics_providers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True, comment="物流商名称")
    code: Mapped[str | None] = mapped_column(
        String(32), nullable=True, index=True, comment="物流商编码，手工填写，可留空"
    )
    provider_type: Mapped[str] = mapped_column(
        String(32), default="快递", comment="类型，自由填写：快递/空运/海运/铁运/卡航/海外仓/其他"
    )
    contact_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="联系人")
    contact_phone: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="联系电话")
    contact_email: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="联系邮箱")
    address: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="地址")
    settlement_cycle: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="结算周期，如 月结30天 / 预付 / 现结"
    )
    currency: Mapped[str] = mapped_column(String(8), default="CNY", comment="结算币种")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    channels: Mapped[list["LogisticsChannel"]] = relationship(back_populates="provider")


class LogisticsChannel(Base):
    """物流渠道：挂在物流商下面的具体渠道（如 美国专线-普货）。"""

    __tablename__ = "logistics_channels"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), index=True, comment="渠道名称")
    code: Mapped[str | None] = mapped_column(
        String(32), nullable=True, index=True, comment="渠道编码，手工填写，可留空"
    )
    provider_id: Mapped[int] = mapped_column(
        ForeignKey("logistics_providers.id"), index=True, comment="所属物流商"
    )
    transport_mode: Mapped[str] = mapped_column(
        String(32), default="空运", comment="运输方式，自由填写：空运/海运/快递/铁运/卡航/陆运"
    )
    charge_mode: Mapped[str] = mapped_column(
        String(16), default="weight", comment="计费方式：weight=按重量 volume=按体积重 piece=按件"
    )
    volume_divisor: Mapped[int | None] = mapped_column(
        nullable=True, comment="体积重系数，如 6000 或 8000，按体积重计费时使用"
    )
    aging_days: Mapped[int | None] = mapped_column(nullable=True, comment="参考时效（天）")
    destination: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="可达目的地，如 美国/欧洲/全球"
    )
    track_url: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="轨迹查询网址")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    provider: Mapped[LogisticsProvider] = relationship(back_populates="channels")


class LogisticsShipment(Base):
    """物流单：发货头信息台账，单号系统生成，状态人工推进。"""

    __tablename__ = "logistics_shipments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    shipment_no: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, comment="物流单号，系统生成"
    )
    tracking_no: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True, comment="物流商运单号/追踪号"
    )
    ref_no: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True, comment="关联业务单号（ERP 订单号/采购单号）"
    )
    provider_id: Mapped[int | None] = mapped_column(
        ForeignKey("logistics_providers.id"), nullable=True, index=True, comment="物流商"
    )
    channel_id: Mapped[int | None] = mapped_column(
        ForeignKey("logistics_channels.id"), nullable=True, index=True, comment="物流渠道"
    )
    destination_country: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="目的国家/地区"
    )
    receiver_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="收件人")
    receiver_phone: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="收件电话")
    receiver_address: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="收件地址"
    )
    weight: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 3), nullable=True, comment="计费重量（kg）"
    )
    volume: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4), nullable=True, comment="体积（m³）"
    )
    freight_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), comment="运费金额"
    )
    currency: Mapped[str] = mapped_column(String(8), default="CNY", comment="币种")
    status: Mapped[int] = mapped_column(default=1, index=True, comment="0=已取消 1=待发货 2=已发货 3=运输中 4=已签收 5=异常")
    ship_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="发货时间")
    eta_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="预计到达日期")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class FreightTemplate(Base):
    """运费模板：一个计费口径 + 多条区间规则。"""

    __tablename__ = "logistics_fee_templates"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True, comment="模板名称")
    provider_id: Mapped[int | None] = mapped_column(
        ForeignKey("logistics_providers.id"), nullable=True, index=True, comment="适用物流商"
    )
    channel_id: Mapped[int | None] = mapped_column(
        ForeignKey("logistics_channels.id"), nullable=True, index=True, comment="适用物流渠道"
    )
    charge_mode: Mapped[str] = mapped_column(
        String(16), default="weight", comment="计费方式：weight=按重量 volume=按体积重 piece=按件"
    )
    charge_unit: Mapped[str] = mapped_column(
        String(8), default="kg", comment="计费单位：kg / g / cbm / 件"
    )
    currency: Mapped[str] = mapped_column(String(8), default="CNY", comment="币种")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    rules: Mapped[list["FreightTemplateRule"]] = relationship(
        back_populates="template",
        cascade="all, delete-orphan",
        order_by="FreightTemplateRule.sort",
    )


class FreightTemplateRule(Base):
    """运费模板区间规则：区间内按「首重 + 续重」计费，再叠加挂号费与最低收费。"""

    __tablename__ = "logistics_fee_templates_rules"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    template_id: Mapped[int] = mapped_column(
        ForeignKey("logistics_fee_templates.id"), index=True, comment="所属模板"
    )
    sort: Mapped[int] = mapped_column(default=0, comment="排序")
    min_value: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), default=Decimal("0"), comment="区间下限（含）"
    )
    max_value: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 3), nullable=True, comment="区间上限（含），留空表示无上限"
    )
    first_value: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), default=Decimal("1"), comment="首重/首件数量"
    )
    first_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), comment="首重/首件价格"
    )
    step_value: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), default=Decimal("1"), comment="续重/续件单位"
    )
    step_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), comment="续重/续件单价"
    )
    registration_fee: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), comment="挂号费/操作费"
    )
    min_charge: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), comment="最低收费"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")

    template: Mapped[FreightTemplate] = relationship(back_populates="rules")
