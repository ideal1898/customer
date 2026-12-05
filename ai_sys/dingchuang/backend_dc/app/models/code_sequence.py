"""业务编码序列表：按 code_type 独立自增，天然支持断号。

规则：删除业务记录不回收号码；并发取号用行锁 UPDATE，避免 MAX+1 撞号。
"""

from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class CodeSequence(Base):
    __tablename__ = "sys_code_sequences"

    code_type: Mapped[str] = mapped_column(String(32), primary_key=True, comment="编码类型，如 supplier")
    current_val: Mapped[int] = mapped_column(BigInteger, default=0, comment="当前流水值")
