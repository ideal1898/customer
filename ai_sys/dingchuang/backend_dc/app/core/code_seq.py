"""业务编码生成：SUP + 5 位流水，允许断号。

取号走 sys_code_sequences 表的行锁 UPDATE，并发安全；删除不回收号码。
调用方在保存业务记录时调用 next_code()，无需前端传入编码。
"""
from __future__ import annotations

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.code_sequence import CodeSequence

SUPPLIER_CODE_TYPE = "supplier"
SUPPLIER_CODE_PREFIX = "SUP"
SUPPLIER_CODE_WIDTH = 5


def next_code(
    db: Session,
    code_type: str = SUPPLIER_CODE_TYPE,
    prefix: str = SUPPLIER_CODE_PREFIX,
    width: int = SUPPLIER_CODE_WIDTH,
) -> str:
    """原子取下一个流水号并返回编码，形如 SUP00001。

    - 序号只增不减：删除业务记录不回收号码，允许断号。
    - 用 SET current_val = current_val + 1 保证并发下不撞号。
    - 首次使用时自动补一行序号记录。
    """
    seq = db.get(CodeSequence, code_type)
    if seq is None:
        db.add(CodeSequence(code_type=code_type, current_val=0))
        db.flush()
        seq = db.get(CodeSequence, code_type)
    db.execute(
        update(CodeSequence)
        .where(CodeSequence.code_type == code_type)
        .values(current_val=CodeSequence.current_val + 1)
    )
    db.refresh(seq)
    return f"{prefix}{seq.current_val:0{width}d}"
