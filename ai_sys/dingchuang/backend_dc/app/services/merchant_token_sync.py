"""卖家号采集入库：紫鸟插件上报 → basic_shop_sites（大站点粒度）。

写入原则：
- 一个大站点（站点组）一行：北美站(NA)/欧洲站(EU)/中东站(ME)
- 按 shop_id + site 整组 upsert，空区域（未开通）跳过，不误清空已有数据
- 同区域记号不一致且未经人工裁决 → 拒绝写入（422），防止脏数据污染 ERP
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.shop import ShopSite

# 站点组中文名 → 区域码（与前端 demo / 采集器一致）
SITE_REGION = {
    "北美站": "NA",
    "欧洲站": "EU",
    "中东站": "ME",
}
VALID_REGIONS = set(SITE_REGION.values())


class MerchantTokenSyncError(ValueError):
    """卖家号同步校验失败，报错可直接转 422 结构化 detail。"""

    def __init__(self, code: str, message: str, **extra):
        self.code = code
        self.message = message
        self.extra = extra
        super().__init__(message)

    def as_detail(self) -> dict:
        detail = {
            "code": self.code,
            "message": self.message,
            "human_text": self.message,
        }
        detail.update({k: v for k, v in self.extra.items() if v is not None})
        return detail


def _validate_regions(regions: list[dict]) -> None:
    """后端二次校验：冲突区域必须带人工裁决证据，防止插件被绕过。"""
    if not isinstance(regions, list):
        raise MerchantTokenSyncError("MERCHANT_TOKEN_BAD_PAYLOAD", "regions 必须是数组")
    for r in regions:
        if not isinstance(r, dict):
            raise MerchantTokenSyncError("MERCHANT_TOKEN_BAD_PAYLOAD", "regions 元素必须是对象")
        site = r.get("site")
        consistent = r.get("token_consistent", True)
        resolution = r.get("resolution", "auto")
        candidates = r.get("candidates")

        if not site:
            raise MerchantTokenSyncError("MERCHANT_TOKEN_BAD_PAYLOAD", "区域缺少 site")

        if consistent is False:
            # 记号不一致：必须人工裁决过（resolution=manual + 候选证据）
            if resolution != "manual":
                raise MerchantTokenSyncError(
                    "MERCHANT_TOKEN_CONFLICT_UNRESOLVED",
                    f"站点 {site!r} 记号不一致（token_consistent=false），但未提供人工裁决结果（resolution=manual），已拒绝写入。",
                    site=site,
                    candidates=candidates,
                )
            if not isinstance(candidates, list) or len(candidates) < 2:
                raise MerchantTokenSyncError(
                    "MERCHANT_TOKEN_CONFLICT_NO_EVIDENCE",
                    f"站点 {site!r} 标记为人工裁决，但缺少 candidates 证据（至少 2 个候选记号），已拒绝写入。",
                    site=site,
                )
        elif resolution == "manual" and not isinstance(candidates, list):
            raise MerchantTokenSyncError(
                "MERCHANT_TOKEN_CONFLICT_NO_EVIDENCE",
                f"站点 {site!r} 标记 resolution=manual 但无 candidates 证据。",
                site=site,
            )


def sync_shop_merchant_tokens(db: Session, shop_id: int, regions: list[dict]) -> dict:
    """整组写入卖家号。

    regions 每项：
      { site, region_code, merchant_token, token_consistent, resolution, candidates, ... }
    - site(北美站) 与 region_code(NA) 至少有一个；最终 site 用中文名，region_code 用码
    - token 为空则跳过该区域（未开通）
    """
    _validate_regions(regions)

    existing = {
        s.site: s
        for s in db.execute(
            select(ShopSite).where(ShopSite.shop_id == shop_id)
        ).scalars()
    }
    written, created, updated, skipped = 0, 0, 0, []
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    for r in regions:
        site = r.get("site")
        token = r.get("merchant_token")
        code = r.get("region_code") or SITE_REGION.get(site)
        if not site or not token:
            skipped.append({"site": site, "reason": "empty_token_or_site"})
            continue
        # region_code 与 site 语义对齐校验
        expected = SITE_REGION.get(site)
        if expected and code and code != expected:
            raise MerchantTokenSyncError(
                "MERCHANT_TOKEN_REGION_MISMATCH",
                f"站点 {site!r} 的区域码应为 {expected!r}，实际收到 {code!r}。",
                site=site,
                expected=expected,
                actual=code,
            )

        row = existing.get(site)
        if row:
            row.seller_id = token
            row.region_code = code
            row.merchant_token_synced_at = now
            updated += 1
        else:
            db.add(
                ShopSite(
                    shop_id=shop_id,
                    site=site,
                    seller_id=token,
                    region_code=code,
                    merchant_token_synced_at=now,
                )
            )
            created += 1
        written += 1

    db.commit()
    return {
        "written": written,
        "created": created,
        "updated": updated,
        "skipped": skipped,
        "candidates_logged": sum(
            1 for r in regions if r.get("resolution") == "manual"
        ),
    }
