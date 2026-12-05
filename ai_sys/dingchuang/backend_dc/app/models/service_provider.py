"""服务商档案模型（基础资料）。

服务类型用中文名称逗号分隔存储，前端多选后提交：
亚马逊技术服务商,营业执照,地址服务商,财税服务商,商标服务商,VAT服务商,EPR服务商
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

SERVICE_TYPES = [
    "亚马逊技术服务商",
    "营业执照",
    "地址服务商",
    "财税服务商",
    "商标服务商",
    "VAT服务商",
    "EPR服务商",
]

SETTLE_TYPES = ["月结", "票到", "款到", "单次结算"]


class ServiceProvider(Base):
    """服务商档案。"""

    __tablename__ = "basic_service_providers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, comment="服务商编码 SP+5位")
    name: Mapped[str] = mapped_column(String(128), index=True, comment="服务商名称")
    types: Mapped[str] = mapped_column(String(256), default="", comment="服务类型，中文逗号分隔")
    account: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="收款账号（手工填写）")
    wechat: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="微信名备注")
    contact_person: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="联系人")
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="联系电话")
    email: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="邮箱")
    tax_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="税号")
    address: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="地址")
    settle_type: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="结算方式")
    payment_days: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="账期天数")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
