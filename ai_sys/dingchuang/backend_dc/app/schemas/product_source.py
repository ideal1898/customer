"""产品来源链接 Pydantic 模式。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProductSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    platform: str
    platform_label: str | None = None
    item_id: str | None = None
    url: str
    raw_input: str | None = None
    remark: str | None = None
    created_at: datetime


class ParseRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000, description="粘贴的链接或整段分享文案")
    product_id: int | None = Field(
        default=None, description="编辑场景传当前产品 ID，命中自己不算被占用"
    )


class ParseResultOut(BaseModel):
    """粘贴预览结果，不落库。"""

    platform: str
    platform_label: str
    item_id: str | None = None
    url: str
    raw_text: str | None = None
    supported: bool = Field(description="是否解析出唯一值；false 时 message 说明原因")
    message: str | None = None
    # 查重：唯一值已被别的产品占用时带出
    occupied_by_id: int | None = None
    occupied_by_code: str | None = None
    occupied_by_name: str | None = None
    # 命中的是当前产品自己（编辑时重复提交同一条链接）
    already_attached: bool = False


class ProductSourceCreate(BaseModel):
    text: str = Field(min_length=1, max_length=1000, description="粘贴的链接或整段分享文案")
    remark: str | None = Field(default=None, max_length=255)
