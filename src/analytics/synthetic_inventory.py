"""Seeded, strictly isolated synthetic inventory & purchase-order simulation layer.

Because the Olist marketplace dataset contains no warehouse stock ledger, this module
generates transparent, reproducible operational stock snapshots and replenishment POs
derived from real historical product demand and real seller lead times. Every record
is tagged with `data_source_type = 'synthetic_simulation'` and stored exclusively in
isolated `synthetic_*` PostgreSQL tables.
"""

from __future__ import annotations

import math
from datetime import date, datetime, time, timedelta
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.analytics.sales import DEFAULT_ACTIVE_END, DEFAULT_ACTIVE_START
from src.analytics.supply_chain import get_product_primary_suppliers

SYNTHETIC_SOURCE_LABEL = "synthetic_simulation"


def _fetch_top_products_daily_sales(
    engine: Engine,
    top_n_products: int = 100,
    window_days: int = 30,
    end_date: date = DEFAULT_ACTIVE_END,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fetch top active SKUs and their real daily sales over the simulation window."""
    sim_start = end_date - timedelta(days=window_days - 1)
    params: dict[str, Any] = {
        "active_start_ts": datetime.combine(DEFAULT_ACTIVE_START, time.min),
        "active_end_ts": datetime.combine(end_date + timedelta(days=1), time.min),
        "sim_start_ts": datetime.combine(sim_start, time.min),
        "top_n": top_n_products,
    }

    top_sku_query = text(
        """
        SELECT
            oi.product_id,
            pc.category_name_en AS category,
            COUNT(*)::INT AS total_units_sold,
            AVG(oi.price)::FLOAT AS avg_price
        FROM orders o
        INNER JOIN order_items oi ON o.order_id = oi.order_id
        INNER JOIN products p ON oi.product_id = p.product_id
        INNER JOIN product_categories pc ON p.category_name_pt = pc.category_name_pt
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
          AND o.order_purchase_timestamp >= :active_start_ts
          AND o.order_purchase_timestamp < :active_end_ts
        GROUP BY oi.product_id, pc.category_name_en
        ORDER BY total_units_sold DESC, oi.product_id ASC
        LIMIT :top_n
        """
    )
    top_skus = pd.read_sql_query(top_sku_query, engine, params=params)
    product_ids = top_skus["product_id"].tolist()

    daily_sales_query = text(
        """
        SELECT
            oi.product_id,
            o.order_purchase_timestamp::DATE AS sale_date,
            COUNT(*)::INT AS units_sold
        FROM orders o
        INNER JOIN order_items oi ON o.order_id = oi.order_id
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
          AND o.order_purchase_timestamp >= :sim_start_ts
          AND o.order_purchase_timestamp < :active_end_ts
          AND oi.product_id = ANY(:product_ids)
        GROUP BY oi.product_id, o.order_purchase_timestamp::DATE
        """
    )
    daily_sales = pd.read_sql_query(
        daily_sales_query,
        engine,
        params={**params, "product_ids": product_ids},
    )
    return top_skus, daily_sales


def generate_synthetic_inventory_tables(
    engine: Engine,
    top_n_products: int = 100,
    window_days: int = 30,
    end_date: date = DEFAULT_ACTIVE_END,
    random_state: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Simulate 30-day stock snapshots and POs seeded from real demand and seller lead times."""
    rng = np.random.default_rng(random_state)
    top_skus, daily_sales = _fetch_top_products_daily_sales(
        engine=engine,
        top_n_products=top_n_products,
        window_days=window_days,
        end_date=end_date,
    )
    product_ids = top_skus["product_id"].tolist()
    suppliers = get_product_primary_suppliers(engine, product_ids=product_ids)
    meta = top_skus.merge(suppliers, on="product_id", how="inner")

    sales_lookup: dict[tuple[str, date], int] = {}
    for row in daily_sales.itertuples(index=False):
        sale_dt = pd.Timestamp(row.sale_date).date()
        sales_lookup[(str(row.product_id), sale_dt)] = int(row.units_sold)

    sim_dates = [end_date - timedelta(days=offset) for offset in range(window_days - 1, -1, -1)]
    snapshot_rows: list[dict[str, Any]] = []
    po_rows: list[dict[str, Any]] = []
    po_counter = 1

    # Assign deterministic operational profiles (healthy, tight/stockout-prone, overstocked)
    regime_cycle = ["healthy", "healthy", "tight", "healthy", "overstocked"]

    for idx, row in enumerate(meta.itertuples(index=False)):
        pid = str(row.product_id)
        sid = str(row.seller_id)
        avg_lt = max(3, int(round(float(row.avg_lead_time_days))))
        daily_demand_est = max(0.25, float(row.total_units_sold) / 608.0)

        regime = regime_cycle[idx % len(regime_cycle)]
        if regime == "tight":
            days_cover_init = float(rng.uniform(4.0, 12.0))
        elif regime == "overstocked":
            days_cover_init = float(rng.uniform(100.0, 165.0))
        else:
            days_cover_init = float(rng.uniform(22.0, 48.0))

        on_hand = max(1, int(round(daily_demand_est * days_cover_init)))
        reorder_trigger = max(2, int(math.ceil(daily_demand_est * (avg_lt + 5))))
        reorder_qty = max(5, int(math.ceil(daily_demand_est * 21)))

        open_pos: list[dict[str, Any]] = []

        for snap_date in sim_dates:
            # Receive any purchase order arriving on or before snap_date
            still_open: list[dict[str, Any]] = []
            for po in open_pos:
                if po["actual_arrival"] <= snap_date:
                    on_hand += int(po["ordered_qty"])
                    po["received_at"] = po["actual_arrival"]
                    po["status"] = "received"
                else:
                    still_open.append(po)
            open_pos = still_open

            # Deduct real observed daily sales for this SKU
            sold_today = sales_lookup.get((pid, snap_date), 0)
            on_hand = max(0, on_hand - sold_today)

            incoming_qty = sum(int(po["ordered_qty"]) for po in open_pos)
            reserved_qty = min(on_hand, int(rng.integers(0, 3))) if on_hand > 0 else 0

            # Trigger replenishment PO for healthy/overstocked items when low (not all tight SKUs)
            if (
                regime != "tight"
                and (on_hand + incoming_qty) <= reorder_trigger
                and len(open_pos) == 0
            ):
                delay_delta = int(rng.choice([-2, -1, 0, 0, 1, 3]))
                expected_arr = snap_date + timedelta(days=avg_lt)
                actual_arr = snap_date + timedelta(days=max(2, avg_lt + delay_delta))
                status = "delayed" if actual_arr > expected_arr else "in_transit"
                po_record = {
                    "po_id": f"SYN-PO-{po_counter:05d}",
                    "product_id": pid,
                    "seller_id": sid,
                    "ordered_at": snap_date,
                    "expected_arrival_at": expected_arr,
                    "actual_arrival": actual_arr,
                    "received_at": None,
                    "ordered_qty": reorder_qty,
                    "status": status,
                    "data_source_type": SYNTHETIC_SOURCE_LABEL,
                }
                po_counter += 1
                open_pos.append(po_record)
                po_rows.append(po_record)
                incoming_qty += reorder_qty

            snapshot_rows.append(
                {
                    "snapshot_date": snap_date,
                    "product_id": pid,
                    "on_hand_qty": int(on_hand),
                    "incoming_qty": int(incoming_qty),
                    "reserved_qty": int(reserved_qty),
                    "data_source_type": SYNTHETIC_SOURCE_LABEL,
                }
            )

        # Ensure some tight SKUs also carry a small open PO for realistic incoming stock testing
        if regime == "tight" and idx % 2 == 0 and not open_pos:
            ordered_dt = end_date - timedelta(days=max(1, avg_lt // 2))
            expected_arr = ordered_dt + timedelta(days=avg_lt)
            small_qty = max(2, int(math.ceil(daily_demand_est * 5)))
            po_rows.append(
                {
                    "po_id": f"SYN-PO-{po_counter:05d}",
                    "product_id": pid,
                    "seller_id": sid,
                    "ordered_at": ordered_dt,
                    "expected_arrival_at": expected_arr,
                    "received_at": None,
                    "ordered_qty": small_qty,
                    "status": "in_transit",
                    "data_source_type": SYNTHETIC_SOURCE_LABEL,
                }
            )
            po_counter += 1
            snapshot_rows[-1]["incoming_qty"] += small_qty

    snapshots_df = pd.DataFrame(snapshot_rows)
    po_cols = [
        "po_id",
        "product_id",
        "seller_id",
        "ordered_at",
        "expected_arrival_at",
        "received_at",
        "ordered_qty",
        "status",
        "data_source_type",
    ]
    pos_df = (
        pd.DataFrame(po_rows)[po_cols]
        if po_rows
        else pd.DataFrame(columns=po_cols)
    )
    return snapshots_df, pos_df


def populate_synthetic_inventory_in_postgres(
    engine: Engine,
    top_n_products: int = 100,
    window_days: int = 30,
    end_date: date = DEFAULT_ACTIVE_END,
    random_state: int = 42,
) -> dict[str, int]:
    """Atomically replace isolated synthetic inventory and PO tables in PostgreSQL."""
    snapshots_df, pos_df = generate_synthetic_inventory_tables(
        engine=engine,
        top_n_products=top_n_products,
        window_days=window_days,
        end_date=end_date,
        random_state=random_state,
    )

    raw_conn = engine.raw_connection()
    try:
        with raw_conn.cursor() as cur:
            cur.execute(
                "TRUNCATE TABLE synthetic_purchase_orders, synthetic_inventory_snapshots"
            )

            snap_cols = ", ".join(snapshots_df.columns)
            with cur.copy(
                f"COPY synthetic_inventory_snapshots ({snap_cols}) FROM STDIN"
            ) as copy:
                for row in snapshots_df.itertuples(index=False, name=None):
                    copy.write_row(row)

            if not pos_df.empty:
                po_cols = ", ".join(pos_df.columns)
                with cur.copy(
                    f"COPY synthetic_purchase_orders ({po_cols}) FROM STDIN"
                ) as copy:
                    for row in pos_df.itertuples(index=False, name=None):
                        cleaned = tuple(None if pd.isna(v) else v for v in row)
                        copy.write_row(cleaned)

        raw_conn.commit()
    except Exception:
        raw_conn.rollback()
        raise
    finally:
        raw_conn.close()

    return {
        "synthetic_inventory_snapshots": len(snapshots_df),
        "synthetic_purchase_orders": len(pos_df),
    }
