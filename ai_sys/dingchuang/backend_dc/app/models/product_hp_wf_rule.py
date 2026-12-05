"""跑水物流价全局规则：单行配置表 basic_product_hp_wf_rule。

规则口径：
- unit_price：每个包裹的跑水物流价（USD），默认 40。
- apply_condition：计算适用条件 ups / ups_or_fedex / none，默认 ups。
  达标判定由前端按 localStorage 阈值完成，本表只存规则值，不重复实现判定逻辑。
"""

from datetime import datetime

from sqlalchemy import DateTime, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ProductHPWaterFreightRule(Base):
    """一行 = 一条全局跑水物流价规则（当前只用 id=1）。"""

    __tablename__ = "basic_product_hp_wf_rule"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    unit_price: Mapped[float] = mapped_column(
        Numeric(10, 2), default=40, comment="单包裹跑水物流价 USD"
    )
    apply_condition: Mapped[str] = mapped_column(
        String(20), default="ups", comment="适用条件 ups/ups_or_fedex/none"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
