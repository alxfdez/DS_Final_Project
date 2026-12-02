from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    price_cents: Mapped[int] = mapped_column(Integer)
    stock_quantity: Mapped[int] = mapped_column(Integer, default=0)
    image_url: Mapped[str] = mapped_column(String(255))
    active: Mapped[int] = mapped_column(Integer, default=1)


ORDER_ORIGIN_UNIQUE_INDEX = "uq_orders_source_external_order_id"

# Order.source values. Use these instead of string literals: a typo would
# create a separate key space and silently bypass duplicate detection.
SOURCE_STOREFRONT = "storefront"
SOURCE_MARKETPLACE = "marketplace"


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        # One order per external order ID and channel. Storefront orders keep
        # external_order_id NULL, and SQLite allows many NULLs in a unique index.
        Index(ORDER_ORIGIN_UNIQUE_INDEX, "source", "external_order_id", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(
        String(20),
        default=SOURCE_STOREFRONT,
        server_default=SOURCE_STOREFRONT,
    )
    external_order_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    customer_name: Mapped[str] = mapped_column(String(120))
    customer_email: Mapped[str] = mapped_column(String(160))
    shipping_address: Mapped[str] = mapped_column(Text)
    fulfillment_method: Mapped[str] = mapped_column(
        String(30),
        default="standard",
        server_default="standard",
    )
    subtotal_cents: Mapped[int] = mapped_column(Integer)
    shipping_cents: Mapped[int] = mapped_column(Integer)
    total_cents: Mapped[int] = mapped_column(Integer)
    payment_reference: Mapped[str] = mapped_column(String(80))
    # Gift orders: a flag plus an optional message. Orders placed before this
    # feature existed are regular orders (is_gift False, no message).
    is_gift: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    gift_message: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="confirmed")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="OrderItem.id",
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    sku: Mapped[str] = mapped_column(String(40))
    product_name: Mapped[str] = mapped_column(String(120))
    unit_price_cents: Mapped[int] = mapped_column(Integer)
    quantity: Mapped[int] = mapped_column(Integer)

    order: Mapped[Order] = relationship(back_populates="items")
