from pathlib import Path
from functools import lru_cache
from typing import Optional

import duckdb
import pandas as pd
import numpy as np
from scipy import stats


ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CLEAN_SQL = ROOT / "clean.sql"


class DataService:
    def __init__(self):
        self.db = duckdb.connect(":memory:")
        self.db.execute("SET timezone='Asia/Kolkata'")
        sql = CLEAN_SQL.read_text(encoding="utf-8")
        old_cwd = Path.cwd()
        try:
            import os

            os.chdir(ROOT)
            self.db.execute(sql)
        finally:
            os.chdir(old_cwd)
        self.orders = self.db.sql("SELECT * FROM orders").df()
        self.orders["band"] = pd.cut(
            self.orders.hr,
            bins=[-1, 3, 9, 15, 21, 23],
            labels=["00-04", "04-10", "10-16", "16-22", "22-24"],
        ).astype(str)
        self.store_cost = self.db.sql("SELECT * FROM store_cost").df()
        self.checks = self._build_checks()

    def _build_checks(self):
        one = lambda sql: self.db.sql(sql).fetchall()[0][0]
        night = self.orders[(self.orders.post) & (self.orders.is_night)]
        day = self.orders[(self.orders.post) & (~self.orders.is_night)]
        night_store_cost = float(self.store_cost.cost.sum())
        night_margin = (
            night.net_revenue.sum()
            - night.rider.sum()
            - night.packaging.sum()
            - night_store_cost
        ) / len(night)
        day_margin = (
            day.net_revenue.sum() - day.rider.sum() - day.packaging.sum()
        ) / len(day)
        return {
            "delivered_orders": int(len(self.orders)),
            "night_share_pct": float(100 * self.orders[self.orders.post].is_night.mean()),
            "night_margin_per_order": float(night_margin),
            "day_margin_per_order": float(day_margin),
            "duplicates_removed": int(one("SELECT count(*)-count(DISTINCT order_id) FROM raw")),
            "raw_utc_rows": int(one("SELECT count(*) FROM raw WHERE created_at LIKE '%Z'")),
        }

    def filtered(self, city: Optional[str] = None, hour_band: Optional[str] = None,
                 week: Optional[str] = None, experiment_group: Optional[str] = None,
                 launch: bool = True):
        frame = self.orders.copy()
        if launch:
            frame = frame[frame.post]
        if city:
            frame = frame[frame.city == city]
        if hour_band:
            band_map = {
                "00-04": (0, 4),
                "04-10": (4, 10),
                "10-16": (10, 16),
                "16-22": (16, 22),
                "22-24": (22, 24),
            }
            if hour_band in band_map:
                start, end = band_map[hour_band]
                if end == 24:
                    frame = frame[(frame.hr >= start) & (frame.hr <= 23)]
                else:
                    frame = frame[(frame.hr >= start) & (frame.hr < end)]
        if week:
            frame = frame[frame.week.astype(str) == week]
        if experiment_group:
            frame = frame[frame.grp == experiment_group]
        return frame

    def kpis(self, **filters):
        frame = self.filtered(**filters)
        if frame.empty:
            return {"orders": 0, "gmv": 0.0, "aov": 0.0,
                    "margin_per_order": 0.0, "repeat_rate": 0.0, "on_time": 0.0,
                    "night_share": 0.0}
        variable_margin = frame.net_revenue.sum() - frame.rider.sum() - frame.packaging.sum()
        night_store_cost = 0.0
        for city_name, city_frame in frame[frame.is_night].groupby("city"):
            city_cost = float(self.store_cost.loc[
                self.store_cost.city == city_name, "cost"
            ].sum())
            night_store_cost += city_cost
        repeat = frame.customer_id.value_counts().ge(2).mean() * 100
        return {
            "orders": int(len(frame)),
            "gmv": float(frame.gmv.sum()),
            "aov": float(frame.gmv.mean()),
            "margin_per_order": float((variable_margin - night_store_cost) / len(frame)),
            "repeat_rate": float(repeat),
            "on_time": float(frame.on_time.mean() * 100),
            "night_share": float(frame.is_night.mean() * 100),
        }

    def trends(self, split: str = "city", **filters):
        frame = self.filtered(**filters)
        split_col = {"city": "city", "hour_band": "band", "group": "grp"}.get(split, "city")
        result = []
        for (week, category), group in frame.groupby(["week", split_col], dropna=False):
            variable_margin = group.net_revenue.sum() - group.rider.sum() - group.packaging.sum()
            result.append({
                "week": str(week),
                "category": "Unassigned" if pd.isna(category) else str(category),
                "orders": int(len(group)),
                "gmv": float(group.gmv.sum()),
                "margin": float(variable_margin),
            })
        return sorted(result, key=lambda row: (row["week"], row["category"]))

    def drilldown(self, city: Optional[str] = None, level: str = "city",
                  page: int = 1, page_size: int = 20, **filters):
        frame = self.filtered(city=city, **filters)
        if level == "store":
            summary = []
            for store_id, group in frame.groupby("store_id"):
                summary.append({
                    "store_id": str(store_id),
                    "city": str(group.city.iloc[0]),
                    "orders": int(len(group)),
                    "gmv": float(group.gmv.sum()),
                    "margin_per_order": float(
                        (group.net_revenue.sum() - group.rider.sum() - group.packaging.sum()) / len(group)
                    ),
                })
            items = sorted(summary, key=lambda row: row["store_id"])
        elif level == "orders":
            columns = ["order_id", "customer_id", "store_id", "city", "ts", "gmv",
                       "discount", "delivery_fee", "margin", "on_time", "refunded"]
            frame = frame.assign(margin=frame.net_revenue-frame.rider-frame.packaging)
            items = frame[columns].copy()
            items["ts"] = items["ts"].astype(str)
            items = items.to_dict(orient="records")
        else:
            items = []
            for city_name, group in frame.groupby("city"):
                items.append({
                    "city": str(city_name),
                    "orders": int(len(group)),
                    "gmv": float(group.gmv.sum()),
                    "margin_per_order": float(
                        (group.net_revenue.sum() - group.rider.sum() - group.packaging.sum()) / len(group)
                    ),
                })
        total = len(items)
        start = (page - 1) * page_size
        return {"items": items[start:start + page_size], "total": total,
                "page": page, "page_size": page_size}

    def economics(self, **filters):
        frame = self.filtered(**filters)
        rows = []
        for (city_name, band), group in frame.groupby(["city", "band"]):
            variable = group.net_revenue.sum() - group.rider.sum() - group.packaging.sum()
            store_cost = 0.0
            if band == "00-04":
                city_cost = float(self.store_cost.loc[
                    self.store_cost.city == city_name, "cost"
                ].sum())
                store_cost = city_cost * int(group.is_night.sum()) / len(group)
            rows.append({
                "city": str(city_name),
                "hour_band": str(band),
                "orders": int(len(group)),
                "margin_per_order": float((variable - store_cost) / len(group)),
            })
        return sorted(rows, key=lambda row: (row["city"], row["hour_band"]))

    def experiment(self):
        assignment = pd.read_csv(DATA / "experiment_assignment.csv")
        assignments = assignment.set_index("customer_id")
        frame = self.orders[self.orders.post & self.orders.is_night].copy()
        frame["assigned_group"] = frame.customer_id.map(assignments.experiment_group)
        users = pd.DataFrame({"customer_id": assignments.index,
                              "experiment_group": assignments.experiment_group.values})
        users["night_orders"] = users.customer_id.map(
            frame.groupby("customer_id").size()
        ).fillna(0)
        users["night_margin"] = users.customer_id.map(
            (frame.assign(cm=frame.net_revenue-frame.rider-frame.packaging)
             .groupby("customer_id").cm.sum())
        ).fillna(0)
        users["aov"] = users.customer_id.map(
            frame.groupby("customer_id").gmv.mean()
        ).fillna(0)

        metrics = []
        free = users[users.experiment_group == "free_delivery"]
        control = users[users.experiment_group == "control"]
        for name, column in [("Night orders per user", "night_orders"),
                             ("Night margin per user", "night_margin"),
                             ("AOV among buyers", "aov")]:
            a, b = free[column], control[column]
            diff = float(a.mean() - b.mean())
            se = float(np.sqrt(a.var(ddof=1)/len(a) + b.var(ddof=1)/len(b)))
            lo, hi = diff - 1.96 * se, diff + 1.96 * se
            p = float(stats.ttest_ind(a, b, equal_var=False).pvalue)
            metrics.append({"metric": name, "free": float(a.mean()),
                            "control": float(b.mean()), "difference": diff,
                            "ci_low": lo, "ci_high": hi, "p_value": p})

        weekly = []
        frame["week_since_launch"] = ((pd.to_datetime(frame.ts) - pd.Timestamp("2026-09-28")).dt.days // 7 + 1)
        counts = frame.groupby(["week_since_launch", "assigned_group"]).size().unstack(fill_value=0)
        for week_num, row in counts.iterrows():
            free_count = float(row.get("free_delivery", 0))
            control_count = float(row.get("control", 0))
            lift = 100 * ((free_count / len(free)) / (control_count / len(control)) - 1) if control_count else 0
            weekly.append({"week": int(week_num), "free_orders": int(free_count),
                           "control_orders": int(control_count), "lift_pct": float(lift)})
        return {"balance": {"free_users": int(len(free)), "control_users": int(len(control))},
                "metrics": metrics, "weekly": weekly}

    def answers(self):
        questions_path = ROOT / "questions.sql"
        blocks = []
        import re

        text = questions_path.read_text(encoding="utf-8")
        for block in re.split(r"(?m)^(?=-- Q\d+)", text)[1:]:
            title_line, sql = block.split("\n", 1)
            title = title_line.strip()
            sql = sql.strip()
            relation = self.db.sql(sql)
            rows = relation.df().to_dict(orient="records")
            for row in rows:
                for key, value in list(row.items()):
                    if hasattr(value, "item"):
                        row[key] = value.item()
            blocks.append({
                "question": re.sub(r"^--\s*", "", title_line).strip(),
                "sql": sql,
                "rows": rows,
            })
        return {"answers": blocks}


@lru_cache
def get_service():
    return DataService()
