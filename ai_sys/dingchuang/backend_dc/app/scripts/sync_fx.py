"""每日汇率同步入口。

cron 直接调用，不依赖登录态：
    cd /home/ubuntu/apps/qiyuan_sys_erp/backend
    .venv/bin/python -m app.scripts.sync_fx
"""

from __future__ import annotations

import json
import sys
from datetime import date

from app.db.session import SessionLocal
from app.services.fx_rates import sync_rates


def main() -> int:
    db = SessionLocal()
    try:
        result = sync_rates(db, on_date=date.today(), trigger="cron")
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result.get("status") != "failed" else 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
