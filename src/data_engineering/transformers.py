"""Deterministic cleaning and canonical transformation functions for Olist tables."""

from __future__ import annotations

import pandas as pd

EXTRA_CATEGORY_TRANSLATIONS: dict[str, str] = {
    "pc_gamer": "pc_gamer",
    "portateis_cozinha_e_preparadores_de_alimentos": "portable_kitchen_food_preparers",
    "unknown": "unknown",
}


def _normalize_zip_prefix(series: pd.Series) -> pd.Series:
    """Normalize Brazilian 5-digit ZIP prefixes as zero-padded strings."""
    return (
        series.astype(str)
        .str.replace(r"\.0$", "", regex=True)
        .str.strip()
        .str.zfill(5)
    )


def _normalize_city(series: pd.Series) -> pd.Series:
    """Standardize city names to trimmed lowercase with single internal spaces."""
    return series.astype(str).str.strip().str.lower().str.replace(r"\s+", " ", regex=True)


def _normalize_state(series: pd.Series) -> pd.Series:
    """Standardize 2-character Brazilian state codes (UF) to uppercase."""
    return series.astype(str).str.strip().str.upper().str.slice(0, 2)


def transform_product_categories(
    translations_df: pd.DataFrame,
    products_df: pd.DataFrame,
) -> pd.DataFrame:
    """Build canonical product_categories including explicit fallbacks and unknown."""
    df = translations_df[["product_category_name", "product_category_name_english"]].copy()
    df = df.rename(
        columns={
            "product_category_name": "category_name_pt",
            "product_category_name_english": "category_name_en",
        }
    )
    df["category_name_pt"] = df["category_name_pt"].astype(str).str.strip()
    df["category_name_en"] = df["category_name_en"].astype(str).str.strip()
    df = df.drop_duplicates(subset=["category_name_pt"], keep="first")

    existing = set(df["category_name_pt"])
    extra_rows = [
        {"category_name_pt": pt, "category_name_en": en}
        for pt, en in EXTRA_CATEGORY_TRANSLATIONS.items()
        if pt not in existing
    ]

    product_cats = (
        products_df["product_category_name"].dropna().astype(str).str.strip().unique()
    )
    known = existing | set(EXTRA_CATEGORY_TRANSLATIONS.keys())
    for cat in sorted(product_cats):
        if cat not in known:
            extra_rows.append({"category_name_pt": cat, "category_name_en": cat})

    if extra_rows:
        df = pd.concat([df, pd.DataFrame(extra_rows)], ignore_index=True)

    return df.sort_values("category_name_pt").reset_index(drop=True)


def transform_geolocation(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Deduplicate raw geolocation records to one canonical coordinate per ZIP prefix."""
    df = raw_df.drop_duplicates().copy()
    df["zip_code_prefix"] = _normalize_zip_prefix(df["geolocation_zip_code_prefix"])
    df["city"] = _normalize_city(df["geolocation_city"])
    df["state"] = _normalize_state(df["geolocation_state"])

    coords = (
        df.groupby("zip_code_prefix", as_index=False)
        .agg(
            latitude=("geolocation_lat", "median"),
            longitude=("geolocation_lng", "median"),
        )
    )

    city_state = (
        df.groupby(["zip_code_prefix", "city", "state"], as_index=False)
        .size()
        .sort_values(["zip_code_prefix", "size", "city"], ascending=[True, False, True])
        .drop_duplicates(subset=["zip_code_prefix"], keep="first")[
            ["zip_code_prefix", "city", "state"]
        ]
    )

    result = coords.merge(city_state, on="zip_code_prefix", how="inner")
    return result[["zip_code_prefix", "latitude", "longitude", "city", "state"]].reset_index(
        drop=True
    )


def transform_customers(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Clean and normalize customer records."""
    df = raw_df.copy()
    result = pd.DataFrame(
        {
            "customer_id": df["customer_id"].astype(str).str.strip(),
            "customer_unique_id": df["customer_unique_id"].astype(str).str.strip(),
            "zip_code_prefix": _normalize_zip_prefix(df["customer_zip_code_prefix"]),
            "city": _normalize_city(df["customer_city"]),
            "state": _normalize_state(df["customer_state"]),
        }
    )
    return result.drop_duplicates(subset=["customer_id"], keep="first").reset_index(drop=True)


def transform_sellers(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Clean and normalize seller records."""
    df = raw_df.copy()
    result = pd.DataFrame(
        {
            "seller_id": df["seller_id"].astype(str).str.strip(),
            "zip_code_prefix": _normalize_zip_prefix(df["seller_zip_code_prefix"]),
            "city": _normalize_city(df["seller_city"]),
            "state": _normalize_state(df["seller_state"]),
        }
    )
    return result.drop_duplicates(subset=["seller_id"], keep="first").reset_index(drop=True)


def transform_products(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Clean products, correct source column spelling typos, and impute null categories."""
    df = raw_df.copy()
    category = df["product_category_name"].fillna("unknown").astype(str).str.strip()
    category = category.replace("", "unknown")

    result = pd.DataFrame(
        {
            "product_id": df["product_id"].astype(str).str.strip(),
            "category_name_pt": category,
            "product_name_length": pd.to_numeric(
                df["product_name_lenght"], errors="coerce"
            ).astype("Int64"),
            "product_description_length": pd.to_numeric(
                df["product_description_lenght"], errors="coerce"
            ).astype("Int64"),
            "product_photos_qty": pd.to_numeric(
                df["product_photos_qty"], errors="coerce"
            ).astype("Int64"),
            "product_weight_g": pd.to_numeric(df["product_weight_g"], errors="coerce").round(2),
            "product_length_cm": pd.to_numeric(df["product_length_cm"], errors="coerce").round(2),
            "product_height_cm": pd.to_numeric(df["product_height_cm"], errors="coerce").round(2),
            "product_width_cm": pd.to_numeric(df["product_width_cm"], errors="coerce").round(2),
        }
    )
    return result.drop_duplicates(subset=["product_id"], keep="first").reset_index(drop=True)


def transform_orders(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Parse order timestamps, compute delivery KPIs, and flag chronological anomalies."""
    df = raw_df.copy()

    purchase_ts = pd.to_datetime(df["order_purchase_timestamp"], errors="raise")
    approved_ts = pd.to_datetime(df["order_approved_at"], errors="coerce")
    carrier_ts = pd.to_datetime(df["order_delivered_carrier_date"], errors="coerce")
    delivered_ts = pd.to_datetime(df["order_delivered_customer_date"], errors="coerce")
    estimated_ts = pd.to_datetime(df["order_estimated_delivery_date"], errors="raise")

    order_status = df["order_status"].astype(str).str.strip().str.lower()

    delivered_mask = (order_status == "delivered") & delivered_ts.notna()
    lead_time_days = pd.Series(pd.NA, index=df.index, dtype="Float64")
    delay_days = pd.Series(pd.NA, index=df.index, dtype="Float64")

    lead_time_days.loc[delivered_mask] = (
        (delivered_ts.loc[delivered_mask] - purchase_ts.loc[delivered_mask]).dt.total_seconds()
        / 86400.0
    ).round(2)
    delay_days.loc[delivered_mask] = (
        (delivered_ts.loc[delivered_mask] - estimated_ts.loc[delivered_mask]).dt.total_seconds()
        / 86400.0
    ).round(2)

    has_chronology_anomaly = (
        (approved_ts.notna() & (approved_ts < purchase_ts))
        | (carrier_ts.notna() & (carrier_ts < purchase_ts))
        | (delivered_ts.notna() & (delivered_ts < purchase_ts))
        | (delivered_ts.notna() & carrier_ts.notna() & (delivered_ts < carrier_ts))
    )

    result = pd.DataFrame(
        {
            "order_id": df["order_id"].astype(str).str.strip(),
            "customer_id": df["customer_id"].astype(str).str.strip(),
            "order_status": order_status,
            "order_purchase_timestamp": purchase_ts,
            "order_approved_at": approved_ts,
            "order_delivered_carrier_date": carrier_ts,
            "order_delivered_customer_date": delivered_ts,
            "order_estimated_delivery_date": estimated_ts,
            "delivery_lead_time_days": lead_time_days,
            "delivery_delay_days": delay_days,
            "has_chronology_anomaly": has_chronology_anomaly.astype(bool),
        }
    )
    return result.drop_duplicates(subset=["order_id"], keep="first").reset_index(drop=True)


def transform_order_items(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Clean order line items with strict numeric rounding and timestamp parsing."""
    df = raw_df.copy()
    result = pd.DataFrame(
        {
            "order_id": df["order_id"].astype(str).str.strip(),
            "order_item_id": pd.to_numeric(df["order_item_id"], errors="raise").astype(int),
            "product_id": df["product_id"].astype(str).str.strip(),
            "seller_id": df["seller_id"].astype(str).str.strip(),
            "shipping_limit_date": pd.to_datetime(df["shipping_limit_date"], errors="raise"),
            "price": pd.to_numeric(df["price"], errors="raise").round(2),
            "freight_value": pd.to_numeric(df["freight_value"], errors="raise").round(2),
        }
    )
    return result.drop_duplicates(
        subset=["order_id", "order_item_id"], keep="first"
    ).reset_index(drop=True)


def transform_order_payments(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Clean checkout payment records."""
    df = raw_df.copy()
    result = pd.DataFrame(
        {
            "order_id": df["order_id"].astype(str).str.strip(),
            "payment_sequential": pd.to_numeric(df["payment_sequential"], errors="raise").astype(
                int
            ),
            "payment_type": df["payment_type"].astype(str).str.strip().str.lower(),
            "payment_installments": pd.to_numeric(
                df["payment_installments"], errors="raise"
            ).astype(int),
            "payment_value": pd.to_numeric(df["payment_value"], errors="raise").round(2),
        }
    )
    return result.drop_duplicates(
        subset=["order_id", "payment_sequential"], keep="first"
    ).reset_index(drop=True)


def transform_order_reviews(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Clean customer reviews using composite key (review_id, order_id)."""
    df = raw_df.copy()
    result = pd.DataFrame(
        {
            "review_id": df["review_id"].astype(str).str.strip(),
            "order_id": df["order_id"].astype(str).str.strip(),
            "review_score": pd.to_numeric(df["review_score"], errors="raise").astype(int),
            "review_comment_title": df["review_comment_title"],
            "review_comment_message": df["review_comment_message"],
            "review_creation_date": pd.to_datetime(df["review_creation_date"], errors="raise"),
            "review_answer_timestamp": pd.to_datetime(
                df["review_answer_timestamp"], errors="coerce"
            ),
        }
    )
    return result.drop_duplicates(subset=["review_id", "order_id"], keep="first").reset_index(
        drop=True
    )
