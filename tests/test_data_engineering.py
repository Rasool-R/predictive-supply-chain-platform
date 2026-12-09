"""Unit tests for data engineering transformations, calendar builder, and validators."""

from __future__ import annotations

from datetime import date

import pandas as pd

from src.data_engineering.calendar_builder import build_calendar_dimension
from src.data_engineering.transformers import (
    transform_customers,
    transform_geolocation,
    transform_order_items,
    transform_order_payments,
    transform_order_reviews,
    transform_orders,
    transform_product_categories,
    transform_products,
    transform_sellers,
)
from src.data_engineering.validators import validate_transformed_tables


def test_calendar_dimension_contains_holidays_and_black_friday() -> None:
    cal = build_calendar_dimension(date(2017, 1, 1), date(2017, 12, 31))
    assert len(cal) == 365

    black_friday_2017 = cal.loc[cal["calendar_date"] == date(2017, 11, 24)].iloc[0]
    assert bool(black_friday_2017["is_holiday"]) is True
    assert black_friday_2017["holiday_name"] == "Black Friday"

    christmas_2017 = cal.loc[cal["calendar_date"] == date(2017, 12, 25)].iloc[0]
    assert bool(christmas_2017["is_holiday"]) is True
    assert christmas_2017["holiday_name"] == "Christmas Day"


def test_transform_products_fixes_typos_and_imputes_unknown_category() -> None:
    raw_products = pd.DataFrame(
        {
            "product_id": ["p1", "p2"],
            "product_category_name": ["pc_gamer", None],
            "product_name_lenght": [40.0, None],
            "product_description_lenght": [200.0, None],
            "product_photos_qty": [2.0, None],
            "product_weight_g": [500.0, 1200.0],
            "product_length_cm": [20.0, 30.0],
            "product_height_cm": [10.0, 15.0],
            "product_width_cm": [15.0, 20.0],
        }
    )
    cleaned = transform_products(raw_products)
    assert list(cleaned["category_name_pt"]) == ["pc_gamer", "unknown"]
    assert cleaned.loc[0, "product_name_length"] == 40
    assert pd.isna(cleaned.loc[1, "product_name_length"])


def test_transform_orders_computes_delivery_metrics_and_flags_chronology_anomaly() -> None:
    raw_orders = pd.DataFrame(
        {
            "order_id": ["o1", "o2"],
            "customer_id": ["c1", "c2"],
            "order_status": ["delivered", "delivered"],
            "order_purchase_timestamp": ["2018-01-10 10:00:00", "2018-01-10 10:00:00"],
            "order_approved_at": ["2018-01-10 11:00:00", "2018-01-10 11:00:00"],
            "order_delivered_carrier_date": ["2018-01-12 10:00:00", "2018-01-09 10:00:00"],
            "order_delivered_customer_date": ["2018-01-15 10:00:00", "2018-01-16 10:00:00"],
            "order_estimated_delivery_date": ["2018-01-17 10:00:00", "2018-01-14 10:00:00"],
        }
    )
    cleaned = transform_orders(raw_orders)
    assert float(cleaned.loc[0, "delivery_lead_time_days"]) == 5.0
    assert float(cleaned.loc[0, "delivery_delay_days"]) == -2.0
    assert bool(cleaned.loc[0, "has_chronology_anomaly"]) is False

    assert float(cleaned.loc[1, "delivery_delay_days"]) == 2.0
    assert bool(cleaned.loc[1, "has_chronology_anomaly"]) is True


def test_transform_geolocation_deduplicates_to_unique_zip_prefix() -> None:
    raw_geo = pd.DataFrame(
        {
            "geolocation_zip_code_prefix": [1037, 1037, 1037],
            "geolocation_lat": [-23.54, -23.55, -23.56],
            "geolocation_lng": [-46.63, -46.64, -46.65],
            "geolocation_city": ["Sao Paulo ", "sao paulo", "sao paulo"],
            "geolocation_state": ["sp", "SP", "SP"],
        }
    )
    cleaned = transform_geolocation(raw_geo)
    assert len(cleaned) == 1
    assert cleaned.loc[0, "zip_code_prefix"] == "01037"
    assert cleaned.loc[0, "city"] == "sao paulo"
    assert cleaned.loc[0, "state"] == "SP"
    assert round(float(cleaned.loc[0, "latitude"]), 2) == -23.55


def test_validation_passes_on_valid_relational_bundle_and_catches_orphans() -> None:
    raw_translations = pd.DataFrame(
        {"product_category_name": ["beleza_saude"], "product_category_name_english": ["health_beauty"]}
    )
    raw_products = pd.DataFrame(
        {
            "product_id": ["p1"],
            "product_category_name": ["beleza_saude"],
            "product_name_lenght": [20],
            "product_description_lenght": [100],
            "product_photos_qty": [1],
            "product_weight_g": [300.0],
            "product_length_cm": [10.0],
            "product_height_cm": [10.0],
            "product_width_cm": [10.0],
        }
    )
    raw_customers = pd.DataFrame(
        {
            "customer_id": ["c1"],
            "customer_unique_id": ["cu1"],
            "customer_zip_code_prefix": [1037],
            "customer_city": ["sao paulo"],
            "customer_state": ["SP"],
        }
    )
    raw_sellers = pd.DataFrame(
        {
            "seller_id": ["s1"],
            "seller_zip_code_prefix": [1037],
            "seller_city": ["sao paulo"],
            "seller_state": ["SP"],
        }
    )
    raw_geo = pd.DataFrame(
        {
            "geolocation_zip_code_prefix": [1037],
            "geolocation_lat": [-23.55],
            "geolocation_lng": [-46.63],
            "geolocation_city": ["sao paulo"],
            "geolocation_state": ["SP"],
        }
    )
    raw_orders = pd.DataFrame(
        {
            "order_id": ["o1"],
            "customer_id": ["c1"],
            "order_status": ["delivered"],
            "order_purchase_timestamp": ["2018-01-10 10:00:00"],
            "order_approved_at": ["2018-01-10 11:00:00"],
            "order_delivered_carrier_date": ["2018-01-11 10:00:00"],
            "order_delivered_customer_date": ["2018-01-15 10:00:00"],
            "order_estimated_delivery_date": ["2018-01-17 00:00:00"],
        }
    )
    raw_items = pd.DataFrame(
        {
            "order_id": ["o1"],
            "order_item_id": [1],
            "product_id": ["p1"],
            "seller_id": ["s1"],
            "shipping_limit_date": ["2018-01-12 10:00:00"],
            "price": [99.90],
            "freight_value": [12.50],
        }
    )
    raw_payments = pd.DataFrame(
        {
            "order_id": ["o1"],
            "payment_sequential": [1],
            "payment_type": ["credit_card"],
            "payment_installments": [1],
            "payment_value": [112.40],
        }
    )
    raw_reviews = pd.DataFrame(
        {
            "review_id": ["r1"],
            "order_id": ["o1"],
            "review_score": [5],
            "review_comment_title": [None],
            "review_comment_message": ["Great"],
            "review_creation_date": ["2018-01-16 00:00:00"],
            "review_answer_timestamp": ["2018-01-16 12:00:00"],
        }
    )

    bundle = {
        "product_categories": transform_product_categories(raw_translations, raw_products),
        "geolocation_zip_prefixes": transform_geolocation(raw_geo),
        "customers": transform_customers(raw_customers),
        "sellers": transform_sellers(raw_sellers),
        "products": transform_products(raw_products),
        "orders": transform_orders(raw_orders),
        "order_items": transform_order_items(raw_items),
        "order_payments": transform_order_payments(raw_payments),
        "order_reviews": transform_order_reviews(raw_reviews),
        "calendar_dates": build_calendar_dimension(date(2018, 1, 1), date(2018, 1, 31)),
    }

    valid_res = validate_transformed_tables(bundle)
    assert valid_res.is_valid, valid_res.errors

    # Break FK integrity intentionally and ensure validator catches it
    broken_bundle = dict(bundle)
    broken_items = bundle["order_items"].copy()
    broken_items.loc[0, "product_id"] = "non_existent_sku"
    broken_bundle["order_items"] = broken_items

    invalid_res = validate_transformed_tables(broken_bundle)
    assert not invalid_res.is_valid
    assert any("order_items.product_id" in err for err in invalid_res.errors)
