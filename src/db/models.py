"""Canonical PostgreSQL relational schema definitions."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base

VALID_ORDER_STATUSES = (
    "'delivered', 'shipped', 'canceled', 'unavailable', "
    "'invoiced', 'processing', 'created', 'approved'"
)
VALID_PO_STATUSES = "'open', 'in_transit', 'received', 'delayed'"


class ProductCategory(Base):
    """Normalized product category reference with Portuguese and English names."""

    __tablename__ = "product_categories"

    category_name_pt: Mapped[str] = mapped_column(String(100), primary_key=True)
    category_name_en: Mapped[str] = mapped_column(String(100), nullable=False)


class GeolocationZipPrefix(Base):
    """Deduplicated canonical coordinates per 5-digit Brazilian ZIP prefix."""

    __tablename__ = "geolocation_zip_prefixes"

    zip_code_prefix: Mapped[str] = mapped_column(String(10), primary_key=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(CHAR(2), nullable=False)


class Customer(Base):
    """Marketplace customer records linking order-level IDs to persistent unique IDs."""

    __tablename__ = "customers"
    __table_args__ = (
        Index("idx_customers_unique_id", "customer_unique_id"),
        Index("idx_customers_zip_prefix", "zip_code_prefix"),
        Index("idx_customers_state", "state"),
    )

    customer_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    customer_unique_id: Mapped[str] = mapped_column(String(64), nullable=False)
    zip_code_prefix: Mapped[str] = mapped_column(String(10), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(CHAR(2), nullable=False)


class Seller(Base):
    """Fulfilling sellers acting as supply chain supplier entities."""

    __tablename__ = "sellers"
    __table_args__ = (Index("idx_sellers_state", "state"),)

    seller_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    zip_code_prefix: Mapped[str] = mapped_column(String(10), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(CHAR(2), nullable=False)


class Product(Base):
    """Product catalog with physical attributes and canonical category linkage."""

    __tablename__ = "products"
    __table_args__ = (
        Index("idx_products_category", "category_name_pt"),
        CheckConstraint("product_name_length >= 0", name="product_name_length_nonneg"),
        CheckConstraint("product_description_length >= 0", name="product_desc_length_nonneg"),
        CheckConstraint("product_photos_qty >= 0", name="product_photos_qty_nonneg"),
        CheckConstraint("product_weight_g >= 0", name="product_weight_nonneg"),
        CheckConstraint("product_length_cm >= 0", name="product_length_nonneg"),
        CheckConstraint("product_height_cm >= 0", name="product_height_nonneg"),
        CheckConstraint("product_width_cm >= 0", name="product_width_nonneg"),
    )

    product_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    category_name_pt: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("product_categories.category_name_pt", ondelete="RESTRICT"),
        nullable=False,
    )
    product_name_length: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    product_description_length: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    product_photos_qty: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    product_weight_g: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    product_length_cm: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    product_height_cm: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    product_width_cm: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)


class Order(Base):
    """Customer orders with full fulfillment timestamps and derived delivery metrics."""

    __tablename__ = "orders"
    __table_args__ = (
        Index("idx_orders_purchase_ts_status", "order_purchase_timestamp", "order_status"),
        Index("idx_orders_customer_id", "customer_id"),
        CheckConstraint(f"order_status IN ({VALID_ORDER_STATUSES})", name="valid_order_status"),
    )

    order_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("customers.customer_id", ondelete="RESTRICT"),
        nullable=False,
    )
    order_status: Mapped[str] = mapped_column(String(32), nullable=False)
    order_purchase_timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    order_approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    order_delivered_carrier_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime, nullable=True
    )
    order_delivered_customer_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime, nullable=True
    )
    order_estimated_delivery_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    delivery_lead_time_days: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2), nullable=True
    )
    delivery_delay_days: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    has_chronology_anomaly: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )


class OrderItem(Base):
    """Order line items separating product selling price from freight charges."""

    __tablename__ = "order_items"
    __table_args__ = (
        Index("idx_order_items_product_id", "product_id"),
        Index("idx_order_items_seller_id", "seller_id"),
        CheckConstraint("order_item_id >= 1", name="order_item_id_positive"),
        CheckConstraint("price > 0", name="price_positive"),
        CheckConstraint("freight_value >= 0", name="freight_nonneg"),
    )

    order_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("orders.order_id", ondelete="CASCADE"),
        primary_key=True,
    )
    order_item_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("products.product_id", ondelete="RESTRICT"),
        nullable=False,
    )
    seller_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("sellers.seller_id", ondelete="RESTRICT"),
        nullable=False,
    )
    shipping_limit_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    freight_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)


class OrderPayment(Base):
    """Order checkout payment instruments and values."""

    __tablename__ = "order_payments"
    __table_args__ = (
        Index("idx_order_payments_type", "payment_type"),
        CheckConstraint("payment_sequential >= 1", name="payment_seq_positive"),
        CheckConstraint("payment_installments >= 0", name="payment_installments_nonneg"),
        CheckConstraint("payment_value >= 0", name="payment_value_nonneg"),
    )

    order_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("orders.order_id", ondelete="CASCADE"),
        primary_key=True,
    )
    payment_sequential: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_type: Mapped[str] = mapped_column(String(32), nullable=False)
    payment_installments: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)


class OrderReview(Base):
    """Customer review records keyed on (review_id, order_id) to preserve multi-order reviews."""

    __tablename__ = "order_reviews"
    __table_args__ = (
        Index("idx_order_reviews_order_id", "order_id"),
        CheckConstraint("review_score BETWEEN 1 AND 5", name="review_score_range"),
    )

    review_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("orders.order_id", ondelete="CASCADE"),
        primary_key=True,
    )
    review_score: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    review_comment_title: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    review_comment_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    review_creation_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    review_answer_timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class CalendarDate(Base):
    """Reference calendar dimension providing known-future seasonality and holiday covariates."""

    __tablename__ = "calendar_dates"

    calendar_date: Mapped[date] = mapped_column(Date, primary_key=True)
    year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    quarter: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    month: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    week_of_year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    day_of_month: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    day_of_week: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    is_weekend: Mapped[bool] = mapped_column(Boolean, nullable=False)
    is_holiday: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    holiday_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)


class SyntheticInventorySnapshot(Base):
    """Isolated synthetic daily stock snapshots strictly separated from observed sales."""

    __tablename__ = "synthetic_inventory_snapshots"
    __table_args__ = (
        Index("idx_syn_inv_product_date", "product_id", desc("snapshot_date")),
        CheckConstraint("on_hand_qty >= 0", name="on_hand_nonneg"),
        CheckConstraint("incoming_qty >= 0", name="incoming_nonneg"),
        CheckConstraint("reserved_qty >= 0", name="reserved_nonneg"),
        CheckConstraint(
            "data_source_type = 'synthetic_simulation'",
            name="must_be_synthetic_simulation",
        ),
    )

    snapshot_date: Mapped[date] = mapped_column(Date, primary_key=True)
    product_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("products.product_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    on_hand_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    incoming_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    reserved_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    data_source_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="synthetic_simulation",
        server_default="synthetic_simulation",
    )


class SyntheticPurchaseOrder(Base):
    """Isolated synthetic replenishment orders strictly separated from observed data."""

    __tablename__ = "synthetic_purchase_orders"
    __table_args__ = (
        Index("idx_syn_po_product_status", "product_id", "status"),
        Index("idx_syn_po_seller_id", "seller_id"),
        CheckConstraint("ordered_qty > 0", name="ordered_qty_positive"),
        CheckConstraint(f"status IN ({VALID_PO_STATUSES})", name="valid_po_status"),
        CheckConstraint(
            "data_source_type = 'synthetic_simulation'",
            name="po_must_be_synthetic_simulation",
        ),
    )

    po_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    product_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("products.product_id", ondelete="RESTRICT"),
        nullable=False,
    )
    seller_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("sellers.seller_id", ondelete="RESTRICT"),
        nullable=False,
    )
    ordered_at: Mapped[date] = mapped_column(Date, nullable=False)
    expected_arrival_at: Mapped[date] = mapped_column(Date, nullable=False)
    received_at: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    ordered_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    data_source_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="synthetic_simulation",
        server_default="synthetic_simulation",
    )