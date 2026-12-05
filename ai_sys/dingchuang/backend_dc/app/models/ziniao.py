"""紫鸟浏览器源数据本地表（api_ziniao_*）。

数据由紫鸟开放平台接口同步落地，按业务唯一键 upsert，重复同步不产生重复行。
字段命名保留紫鸟原始语义，枚举值以数字/原始字符存储，展示层再翻译。
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ZiniaoDevice(Base):
    """设备清单：/erp/ip/page"""

    __tablename__ = "api_ziniao_devices"
    __table_args__ = (
        UniqueConstraint("proxy_id", name="uq_ziniao_device_proxy"),
        Index("ix_ziniao_device_ip", "ip"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    proxy_id: Mapped[str] = mapped_column(String(32), comment="紫鸟设备ID")
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="设备IP")
    proxy_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="设备名称")
    proxy_type: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="代理类型 0站群 1云平台 2自有 3VPS 4虚拟机 5本地")
    ptype: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="协议 0HTTP 1HTTPS 2SOCKS5")
    port: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="端口")
    region_cloud_id: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="套餐ID")
    delflag: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="回收站 0正常 2回收站")
    is_renewal: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="自动续费 0关闭 1开启")
    expiry: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="过期时间")
    create_time: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="紫鸟创建时间")
    synced_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="同步时间")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class ZiniaoDevicePrice(Base):
    """已购设备价格：/erp/proxy/purchased_package_info"""

    __tablename__ = "api_ziniao_device_prices"
    __table_args__ = (
        UniqueConstraint("proxy_id", "region_cloud_id", name="uq_ziniao_price_proxy_pkg"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    proxy_id: Mapped[str] = mapped_column(String(32), comment="设备ID")
    proxy_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="设备名称")
    region_cloud_id: Mapped[str] = mapped_column(String(64), comment="套餐ID")
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True, comment="续费价格")
    status: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="状态")
    synced_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="同步时间")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class ZiniaoStore(Base):
    """账号列表：/erp/store/list"""

    __tablename__ = "api_ziniao_stores"
    __table_args__ = (
        UniqueConstraint("store_id", name="uq_ziniao_store"),
        Index("ix_ziniao_store_name", "name"),
        Index("ix_ziniao_store_ip", "ip"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    store_id: Mapped[str] = mapped_column(String(32), comment="紫鸟账号ID")
    name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="账号名称")
    username: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="平台登录账号")
    platform: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="所属平台")
    site_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="站点")
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="设备IP")
    proxy_id: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="设备ID")
    package_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="套餐名称")
    enterprise_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="企业简称")
    lastusetime: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="最后登录时间")
    createtime: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="紫鸟创建时间")
    synced_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="同步时间")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class ZiniaoStoreUser(Base):
    """账号授权用户：/erp/store/user/list"""

    __tablename__ = "api_ziniao_store_users"
    __table_args__ = (
        UniqueConstraint("store_id", "user_id", name="uq_ziniao_store_user"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    store_id: Mapped[str] = mapped_column(String(32), comment="账号ID")
    user_id: Mapped[str] = mapped_column(String(32), comment="用户ID")
    username: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="平台登录账号")
    synced_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="同步时间")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class ZiniaoUserStore(Base):
    """用户店铺授权明细：/erp/store/list/by/user"""

    __tablename__ = "api_ziniao_user_stores"
    __table_args__ = (
        UniqueConstraint("user_id", "store_id", name="uq_ziniao_user_store"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(32), comment="紫鸟用户ID")
    store_id: Mapped[str] = mapped_column(String(32), comment="账号ID")
    store_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="账号名称")
    proxy_id: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="设备ID")
    ip_expiry_time: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="设备过期时间")
    platform_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="平台名称")
    enterprise_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="企业简称")
    synced_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="同步时间")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class ZiniaoStaff(Base):
    """员工查询：/erp/staff/list"""

    __tablename__ = "api_ziniao_staff"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_ziniao_staff"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(32), comment="紫鸟用户ID")
    username: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="用户名")
    name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="联系人")
    level: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="角色 0老板 1经理 2员工 3超管")
    mobile: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="手机号")
    auth_phone: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="登录手机号")
    delflag: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="状态 0正常 1禁用 2删除")
    synced_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), comment="同步时间")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class ZiniaoSyncLog(Base):
    """同步日志：每次点同步按钮记录一条"""

    __tablename__ = "api_ziniao_sync_logs"
    __table_args__ = (
        Index("ix_ziniao_sync_log_api", "api_code"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    api_code: Mapped[str] = mapped_column(String(32), comment="接口标识 device/price/store/store_user/user_store/staff")
    api_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="接口名称")
    params: Mapped[str | None] = mapped_column(Text, nullable=True, comment="查询参数JSON")
    total: Mapped[int] = mapped_column(Integer, default=0, comment="返回条数")
    created: Mapped[int] = mapped_column(Integer, default=0, comment="新增条数")
    updated: Mapped[int] = mapped_column(Integer, default=0, comment="更新条数")
    status: Mapped[str] = mapped_column(String(16), default="success", comment="success/fail")
    error_msg: Mapped[str | None] = mapped_column(Text, nullable=True, comment="错误信息")
    operator: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="操作人登录名")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
