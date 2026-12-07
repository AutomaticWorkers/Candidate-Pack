"""Builds a SYNTHETIC replacement workbook set in data_replacement_demo/ to rehearse the refresh workflow.

Changes (deterministic, seed 7) — the kind of thing a real re-export brings:
 1. Late refunds restate August Net P/L of the current #1 "Scale" segment (net_pl × −0.4).
 2. 60 new September 2026 mailings (copies of August rows with new record_ids, P/L × N(0.9, 0.2)).
 3. 5 April records withdrawn from both Results and Response.
 4. Catalog: one offer re-keyed with a lower-case/space brand variant, one offer removed (→ more unmatched rows).
 5. Trailing spaces added to 30 segment labels (must still group after trimming).
 6. Tracking issue: 40% of phone orders on August External rows moved to the Unknown channel.
"""
from pathlib import Path

import numpy as np
import pandas as pd

import metrics as M

HERE = Path(__file__).resolve().parent
src, dst = HERE / "data", HERE / "data_replacement_demo"
dst.mkdir(exist_ok=True)
rng = np.random.default_rng(7)

r = pd.read_excel(src / M.FILES["results"])
c = pd.read_excel(src / M.FILES["catalog"])
s = pd.read_excel(src / M.FILES["response"])
month = pd.to_datetime(r["mail_date"]).dt.strftime("%Y-%m")

top = M.recommend_actions(M.load_dataset(src).df)["scale"][0]["segment"]
m1 = (r["segment"].astype(str).str.strip() == top) & (month == "2026-08")
r.loc[m1, "net_pl"] = (r.loc[m1, "net_pl"] * -0.4).round(2)

aug = r[month == "2026-08"].sample(60, random_state=7).copy()
new_ids = np.arange(r["record_id"].max() + 1, r["record_id"].max() + 61)
resp_new = s.set_index("record_id").loc[aug["record_id"]].reset_index()
aug["record_id"], resp_new["record_id"] = new_ids, new_ids
aug["mail_date"] = pd.to_datetime(aug["mail_date"]) + pd.DateOffset(months=1)
aug["net_pl"] = (aug["net_pl"] * rng.normal(0.9, 0.2, len(aug))).round(2)
r = pd.concat([r, aug], ignore_index=True)
s = pd.concat([s, resp_new], ignore_index=True)

drop = r[month.reindex(r.index) == "2026-04"].sample(5, random_state=7)["record_id"]
r, s = r[~r["record_id"].isin(drop)], s[~s["record_id"].isin(drop)]

busy = r["offer_code"].value_counts().index
c.loc[c["offer_code"] == busy[0], "brand"] = " " + str(c.loc[c["offer_code"] == busy[0], "brand"].iloc[0]).lower() + " "
c = c[c["offer_code"] != busy[5]]

idx = r[r["segment"].notna()].sample(30, random_state=7).index
r.loc[idx, "segment"] = r.loc[idx, "segment"].astype(str) + "  "

ext_aug = r.loc[(r["list_source"] == "External") & (pd.to_datetime(r["mail_date"]).dt.strftime("%Y-%m") == "2026-08"), "record_id"]
mk = s["record_id"].isin(ext_aug)
moved = (s.loc[mk, "phone_orders"] * 0.4).round().astype(int)
s.loc[mk, "phone_orders"] -= moved
s.loc[mk, "unknown_orders"] += moved

r.to_excel(dst / M.FILES["results"], index=False)
c.to_excel(dst / M.FILES["catalog"], index=False)
s.to_excel(dst / M.FILES["response"], index=False)
print(f"Written to {dst}: restated '{top}' Aug ({m1.sum()} rows), +60 Sep rows, -5 Apr rows, "
      f"brand variant on {busy[0]}, removed {busy[5]}, {moved.sum()} phone→unknown orders")
