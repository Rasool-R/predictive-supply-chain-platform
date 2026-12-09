"""Deterministic calendar dimension builder with Brazilian holidays and retail events."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd


def _easter_sunday(year: int) -> date:
    """Compute Gregorian Easter Sunday using the Meeus/Jones/Butcher algorithm."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l_val = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_val) // 451
    month = (h + l_val - 7 * m + 114) // 31
    day = ((h + l_val - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def _black_friday(year: int) -> date:
    """Return Black Friday (day after the fourth Thursday of November)."""
    nov_first = date(year, 11, 1)
    days_to_thursday = (3 - nov_first.weekday()) % 7
    fourth_thursday = nov_first + timedelta(days=days_to_thursday + 21)
    return fourth_thursday + timedelta(days=1)


def get_brazil_holidays(year: int) -> dict[date, str]:
    """Return mapping of Brazilian national holidays and major retail events for a year."""
    easter = _easter_sunday(year)
    holidays: dict[date, str] = {
        date(year, 1, 1): "New Year's Day",
        easter - timedelta(days=48): "Carnival Monday",
        easter - timedelta(days=47): "Carnival Tuesday",
        easter - timedelta(days=2): "Good Friday",
        date(year, 4, 21): "Tiradentes Day",
        date(year, 5, 1): "Labor Day",
        easter + timedelta(days=60): "Corpus Christi",
        date(year, 9, 7): "Independence Day",
        date(year, 10, 12): "Our Lady of Aparecida / Children's Day",
        date(year, 11, 2): "All Souls' Day",
        date(year, 11, 15): "Republic Proclamation Day",
        _black_friday(year): "Black Friday",
        date(year, 12, 25): "Christmas Day",
    }
    return holidays


def build_calendar_dimension(
    start_date: date = date(2016, 9, 1),
    end_date: date = date(2020, 12, 31),
) -> pd.DataFrame:
    """Generate canonical calendar_dates DataFrame between start_date and end_date inclusive."""
    if end_date < start_date:
        raise ValueError("end_date must be greater than or equal to start_date.")

    holiday_map: dict[date, str] = {}
    for yr in range(start_date.year, end_date.year + 1):
        holiday_map.update(get_brazil_holidays(yr))

    date_index = pd.date_range(start=start_date, end=end_date, freq="D")
    rows = []
    for ts in date_index:
        d = ts.date()
        iso_cal = d.isocalendar()
        holiday_name = holiday_map.get(d)
        rows.append(
            {
                "calendar_date": d,
                "year": d.year,
                "quarter": (d.month - 1) // 3 + 1,
                "month": d.month,
                "week_of_year": int(iso_cal.week),
                "day_of_month": d.day,
                "day_of_week": int(iso_cal.weekday),
                "is_weekend": int(iso_cal.weekday) >= 6,
                "is_holiday": holiday_name is not None,
                "holiday_name": holiday_name,
            }
        )

    return pd.DataFrame(rows)
