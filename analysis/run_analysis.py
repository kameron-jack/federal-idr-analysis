"""Step 3: analyze the Federal IDR data and write the claims ledger.

Inputs   data/processed/line_items.parquet   (prepare_data.py: de-identified PUF line items, 2025 Q3 + Q4)
         data/raw/federal-idr-supplemental-tables-2025-q3.xlsx, -q4.xlsx   (CMS summary tables)
Outputs  outputs/claims.json          every number shown anywhere (the single source of truth)
         outputs/dashboard_data.json  aggregate cubes the dashboard filters (no row-level data, no names)
         data/processed/disputes.parquet  one row per payment determination (dispute)

Unit of analysis: a payment determination = one closed dispute in the PUF (the unit CMS uses for "providers
prevailed in 85% of payment determinations"). Offer-to-QPA ratios are line-item measures, as in CMS Table 14.
"""
import itertools
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

from ledger import Ledger

ROOT = Path(__file__).resolve().parents[1]
RAW, PROC, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed", ROOT / "outputs"
MAN = json.load(open(RAW / "sources_manifest.json"))
Z = 1.959963984540054
MIN_CELL = 30              # the "check a dispute type" tool shows nothing but the count below this many determinations
MIN_CAT = 5000             # service types with fewer determinations are grouped as "All other services"
PROV = "In Favor of Provider/Facility/AA Provider"
PLAN = "In Favor of Plan/Issuer"
QPA_BINS = [0, 100, 150, 200, 300, 400, 600, 1000, 2000, np.inf]       # prevailing offer, % of QPA
DAY_BINS = [0, 10, 20, 30, 45, 60, 90, 180, np.inf]                     # business days to determination
SIZES = ["Fewer than 20 Employees", "20-50 Employees", "51-100 Employees", "101-500 Employees", "Over 500 Employees"]


def src(f, note=None):
    m = MAN[f]
    s = {"file": f"data/raw/{f}", "url": m["url"], "sha256": m["sha256"], "access_date": m["access_date"]}
    if note:
        s["note"] = note
    return s


PUF = {"file": "data/raw/federal-idr-puf-2025-q3.zip + federal-idr-puf-2025-q4.zip (CSV tabs: OON Emergency & Non-Emergency, OON Air Ambulance)",
       "url": MAN["federal-idr-puf-2025-q4.zip"]["url"],
       "sha256": f"Q3 {MAN['federal-idr-puf-2025-q3.zip']['sha256']} · Q4 {MAN['federal-idr-puf-2025-q4.zip']['sha256']}",
       "access_date": MAN["federal-idr-puf-2025-q4.zip"]["access_date"],
       "note": "Q3 file: " + MAN["federal-idr-puf-2025-q3.zip"]["url"]}
SUPP = {"file": "data/raw/federal-idr-supplemental-tables-2025-q3.xlsx + -q4.xlsx",
        "url": MAN["federal-idr-supplemental-tables-2025-q4.xlsx"]["url"],
        "sha256": f"Q3 {MAN['federal-idr-supplemental-tables-2025-q3.xlsx']['sha256']} · Q4 {MAN['federal-idr-supplemental-tables-2025-q4.xlsx']['sha256']}",
        "access_date": MAN["federal-idr-supplemental-tables-2025-q4.xlsx"]["access_date"],
        "note": "Q3 tables: " + MAN["federal-idr-supplemental-tables-2025-q3.xlsx"]["url"]}
BG = src("federal-idr-supplemental-background-2025-q3-2025-q4.pdf", "CMS, Supplemental Background on the Federal IDR PUF, July 1 - December 31, 2025 (as of July 22, 2026)")


def wilson(k, n):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return (round(100 * (c - h), 1), round(100 * (c + h), 1))


def C_SAME_SHARE(k1, n1, k2, n2):
    """F05 says the provider share is the same in the PUF rebuild and CMS's tables; hold the build to it."""
    return round(100 * k1 / n1, 1) == round(100 * k2 / n2, 1)


def pct(k, n, nd=1):
    return round(100 * k / n, nd)


# ------------------------------------------------------------------ CMS supplemental tables (Q3 + Q4)
def supp_tables():
    out = {}
    for q in ["q3", "q4"]:
        xl = pd.read_excel(RAW / f"federal-idr-supplemental-tables-2025-{q}.xlsx", sheet_name=None, header=None)
        rows = {}
        for sheet in ["Summary Tables", "Payment Determination Outcomes"]:
            for r in xl[sheet].itertuples(index=False):
                lab = str(r[0]).strip()
                if lab and lab != "nan" and len(r) >= 4 and str(r[3]) not in ("nan", ""):
                    rows.setdefault(lab, r)
        def tot(prefix):
            hit = [v for k, v in rows.items() if k.startswith(prefix)]
            assert len(hit) == 1, (q, prefix, len(hit))
            return float(hit[0][3])
        t14 = xl["Payment Determination Outcomes"]
        i0 = t14.index[t14[0].astype(str).str.startswith("Table 14")][0]
        spec = []
        for r in t14.iloc[i0 + 2:].itertuples(index=False):
            a, b = str(r[0]).strip(), str(r[1]).strip()
            if a == "nan" and b == "nan":
                break
            if a in ("nan", "Air Ambulance") or b == "nan":
                spec.append({"range": "Air ambulance codes", "specialty": "Air Ambulance", "median_pct": float(r[2]), "determinations": None})
                continue
            spec.append({"range": a, "specialty": b, "median_pct": float(r[2]), "determinations": int(r[3]), "items": int(r[4])})
        out[q] = {
            "initiated": tot("Total Federal IDR disputes initiated"),
            "challenged": tot("Total disputes challenged as ineligible"),
            "closed_pd": tot("Payment Determination Reached"),
            "closed_inel": tot("Found Ineligible"),
            "closed_other": tot("Other"),
            "closed": tot("Total Closed Disputes"),
            "pd_total": tot("Total Payment Determinations Made"),
            "pd_prov": tot("Number of Payment Determinations where the Provider"),
            "pd_plan": tot("Number of Payment Determinations where the Health Plan"),
            "pd_split": tot("Number of Payment Determinations Resulting in Split"),
            "pd_default": tot("Number of Payment Determinations where Only One Party"),
            "pd_above_qpa": tot("Number of Payment Determinations where the Prevailing Offer is Greater"),
            "table14": spec,
        }
    return out


def code_key(c):
    c = str(c).strip().upper()
    if re.fullmatch(r"\d{4}U", c):
        return ("U", int(c[:4]))
    if re.fullmatch(r"\d{5}", c):
        return ("N", int(c))
    return None


def category_map(codes, table14):
    """Assign each service code to CMS's Table 14 specialty by CPT range. Where CMS ranges overlap, the narrowest wins."""
    ranges = []
    for s in table14:
        if s["specialty"] == "Air Ambulance":
            continue
        for part in s["range"].split(","):
            lo, hi = [code_key(x) for x in part.split("-")]
            ranges.append((lo[0], lo[1], hi[1], s["specialty"]))
    m = {}
    for c in codes:
        k = code_key(c)
        if not k:
            continue
        best = None
        for typ, lo, hi, sp in ranges:
            if typ == k[0] and lo <= k[1] <= hi and (best is None or hi - lo < best[0]):
                best = (hi - lo, sp)
        if best:
            m[c] = best[1]
    return m


SHORT = {"Hydration, Therapeutic, Prophylactic, Diagnostic Injections and Infusions and Chemotherapy and Other Highly Complex Biologic Agent Administration": "Injections and infusions",
         "Emergency Department Services": "Emergency department", "Neurology and Neuromuscular Procedures": "Neurology procedures",
         "Hospital Inpatient and Observation Care Services": "Inpatient and observation", "Critical Care Services": "Critical care",
         "Noninvasive Vascular Diagnostic Studies": "Vascular diagnostics", "Immunization Administration for Vaccines/Toxoids": "Vaccine administration", "Vaccines, Toxoids": "Vaccines",
         "Pathology and Laboratory": "Pathology and lab", "Air Ambulance": "Air ambulance"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    S = supp_tables()
    li = pd.read_parquet(PROC / "line_items.parquet")
    n_items = len(li)

    # ---------------- service type (category) per line item, via CMS Table 14 CPT ranges
    t14 = S["q4"]["table14"]
    cmap = category_map(li["code"].unique(), t14)
    li["cat_full"] = li["code"].map(cmap)
    li.loc[li["file"] == "Air ambulance", "cat_full"] = "Air Ambulance"
    li["cat_full"] = li["cat_full"].fillna("Codes outside CMS's specialty ranges")
    mapped_share = pct((li["cat_full"] != "Codes outside CMS's specialty ranges").sum(), n_items)

    # ---------------- one row per payment determination (dispute)
    li["above"] = li["prev_pct"] > 1
    li["has"] = li["prev_pct"].notna()
    g = li.groupby("dispute", observed=True, sort=False)
    d = g.agg(quarter=("quarter", "first"), file=("file", "first"), outcome=("outcome", "first"), default=("default", "first"),
              days=("days", "first"), size=("size", "first"), state=("state", "first"), plan_type=("plan_type", "first"),
              dispute_type=("dispute_type", "first"), initiator=("initiator", "first"), items=("dli", "size"),
              any_above=("above", "max"), has_prev=("has", "max"))
    for c in ["outcome", "default", "quarter", "file", "size", "state", "plan_type", "dispute_type", "initiator"]:
        d[c] = d[c].astype(str)
    d["prov"] = d["outcome"] == PROV
    d["plan"] = d["outcome"] == PLAN
    d["dflt"] = d["default"] == "Yes"
    multi_state = int((g["state"].nunique() > 1).sum())
    d.reset_index().to_parquet(PROC / "disputes.parquet", index=False)
    N = len(d)

    big = d.reset_index()[["dispute"]].merge(li[["dispute", "cat_full"]].drop_duplicates(), on="dispute")
    cat_counts = big["cat_full"].value_counts()
    keep_cats = [c for c in cat_counts.index if cat_counts[c] >= MIN_CAT and c != "Codes outside CMS's specialty ranges"]
    li["cat"] = li["cat_full"].map(lambda c: SHORT.get(c, c) if c in keep_cats else "All other services")
    cats = [SHORT.get(c, c) for c in keep_cats] + ["All other services"]
    dc = li[["dispute", "cat"]].drop_duplicates().merge(d[["quarter", "state", "outcome", "prov", "plan", "dflt", "days", "size"]], left_on="dispute", right_index=True)

    L = Ledger({
        "title": "Federal IDR under the No Surprises Act: what's inside the 85%",
        "as_of": "2026-07-22",
        "as_of_note": "CMS released the 2025 Q3 and Q4 PUF and supplemental tables on July 22, 2026 (portal extract generated 01/26/2026). Files downloaded 2026-12-10.",
        "period": "Payment determinations closed July 1 - December 31, 2025",
        "unit_of_analysis": "Payment determination: one dispute closed with a payment determination in the 2025 Q3 or Q4 Federal IDR PUF. Batched and bundled disputes count once. Offer-to-QPA ratios are measured per dispute line item, as in CMS Table 14.",
        "ci_level": 95, "min_cell": MIN_CELL, "min_cat": MIN_CAT,
        "qa": {"line_items": n_items, "disputes": N, "multi_state_disputes": multi_state, "mapped_share_pct": mapped_share},
    })

    # ================================================================== the source and the roll-up
    L.claim("F01", f"The two 2025 PUF files hold {n_items:,} dispute line items closed with a payment determination.", n_items,
            label="fact", display=f"{n_items:,}", definition="Rows in the OON Emergency & Non-Emergency and OON Air Ambulance CSV tabs of the 2025 Q3 and Q4 Federal IDR PUF.",
            filter="All rows. CMS excludes line items found ineligible, withdrawn or closed for administrative reasons.", rows=n_items, source=PUF,
            caveats=["One line item = one item or service under dispute. A batched dispute can have hundreds."])
    L.claim("F02", f"They aggregate to {N:,} payment determinations (disputes).", N, label="fact", display=f"{N:,}",
            definition="Distinct Dispute Number values across the line-item rows.", filter="All rows", rows=n_items, source=PUF,
            caveats=["Outcome, default status, practice size and time to decision are dispute-level fields and were identical on every line of each dispute (checked)."])
    k_prov, k_plan, k_split = int(d["prov"].sum()), int(d["plan"].sum()), int((d["outcome"] == "Split Decision").sum())
    L.claim("F03", f"Providers, facilities or air ambulance providers prevailed in {pct(k_prov, N)}% of payment determinations ({k_prov:,} of {N:,}).",
            pct(k_prov, N), unit="%", display=f"{pct(k_prov, N):.0f}%", ci=wilson(k_prov, N), ci_method="Wilson score interval (sampling error only; it is tiny at this size)",
            label="fact", hypothesis="H1", definition="Payment Determination Outcome = 'In Favor of Provider/Facility/AA Provider', divided by all payment determinations.",
            filter="All disputes in the 2025 Q3 + Q4 PUF", rows=N, source=PUF,
            extra={"prov": k_prov, "plan": k_plan, "split": k_split, "nr": N - k_prov - k_plan - k_split, "plan_pct": pct(k_plan, N), "split_pct": pct(k_split, N, 2),
                   "by_quarter": {q: pct(int(x.prov.sum()), len(x)) for q, x in d.groupby("quarter")}},
            caveats=["Counts each dispute once, however many line items it has.", "Split decisions (batched disputes decided partly each way) are in the denominator, as in CMS's tables."])
    cms_total = S["q3"]["pd_total"] + S["q4"]["pd_total"]
    cms_prov = S["q3"]["pd_prov"] + S["q4"]["pd_prov"]
    L.claim("F04", f"CMS's own tables report {int(cms_total):,} payment determinations, {pct(cms_prov, cms_total)}% for the provider side.", pct(cms_prov, cms_total), unit="%",
            display=f"{pct(cms_prov, cms_total):.1f}%", label="fact", definition="Supplemental Table 12, 2025 Q3 + Q4: provider-prevailing determinations / total determinations.",
            filter="Sum of the Q3 and Q4 'Total' columns", rows=2, source=SUPP, extra={"total": int(cms_total), "prov": int(cms_prov)})
    L.claim("F05", f"Rebuilt from the PUF rows, the count is {int(cms_total - N)} determinations short of CMS's table ({N:,} vs {int(cms_total):,}); the provider share is {pct(k_prov, N)}% in both.",
            int(cms_total - N), display=str(int(cms_total - N)), label="fact", definition="CMS Table 12 total minus distinct disputes in the PUF.", filter="2025 Q3 + Q4", rows=N, source=PUF,
            caveats=["CMS notes that a very small number of disputes closed as payment determinations have every line item marked ineligible; those are left out of the PUF. That is the likely reason for the gap, but the PUF can't confirm it."])

    # ================================================================== eligibility (supplemental tables)
    init = S["q3"]["initiated"] + S["q4"]["initiated"]
    chal = S["q3"]["challenged"] + S["q4"]["challenged"]
    closed = S["q3"]["closed"] + S["q4"]["closed"]
    inel = S["q3"]["closed_inel"] + S["q4"]["closed_inel"]
    oth = S["q3"]["closed_other"] + S["q4"]["closed_other"]
    pdc = S["q3"]["closed_pd"] + S["q4"]["closed_pd"]
    L.claim("E01", f"Health plans challenged the eligibility of {pct(chal, init):.0f}% of disputes initiated in the second half of 2025 ({int(chal):,} of {int(init):,}).", pct(chal, init), unit="%",
            display=f"{pct(chal, init):.0f}%", label="fact", definition="Supplemental Table 4 (disputes challenged as ineligible by the non-initiating party) / Table 1 (disputes initiated), Q3 + Q4.",
            filter="All dispute types", rows=2, source=SUPP, extra={"challenged": int(chal), "initiated": int(init)},
            caveats=["A challenge is not a finding. The certified IDR entity decides eligibility."])
    L.claim("E02", f"{pct(inel, closed):.0f}% of disputes closed in the second half of 2025 were found ineligible ({int(inel):,} of {int(closed):,}).", pct(inel, closed), unit="%",
            display=f"{pct(inel, closed):.0f}%", label="fact", definition="Supplemental Table 5: 'Found Ineligible' / 'Total Closed Disputes', Q3 + Q4.", filter="All dispute types", rows=2, source=SUPP,
            extra={"closed": int(closed), "ineligible": int(inel), "other": int(oth), "pd": int(pdc), "other_pct": pct(oth, closed), "pd_pct": pct(pdc, closed),
                   "by_quarter": [{"q": f"2025 {q.upper()}", "initiated": int(S[q]["initiated"]), "challenged": int(S[q]["challenged"]), "closed": int(S[q]["closed"]),
                                   "pd_prov": int(S[q]["pd_prov"]), "pd_plan": int(S[q]["pd_plan"]), "pd_split": int(S[q]["pd_split"]),
                                   "ineligible": int(S[q]["closed_inel"]), "other": int(S[q]["closed_other"])} for q in ["q3", "q4"]]},
            caveats=["Closed disputes in a half-year include disputes initiated earlier, so closures and initiations don't line up one to one.",
                     "'Other' closures are withdrawals, outside settlements and administrative closures (for example, neither party paid fees)."])
    L.claim("E03", f"Counted against every dispute closed, not only those decided, the provider side won {pct(cms_prov, closed):.0f}% ({int(cms_prov):,} of {int(closed):,}).",
            pct(cms_prov, closed), unit="%", display=f"{pct(cms_prov, closed):.0f}%", label="fact", hypothesis="H2",
            definition="Supplemental Table 12 provider-prevailing determinations / Table 5 total closed disputes, Q3 + Q4.", filter="All dispute types", rows=2, source=SUPP,
            caveats=["This is a different denominator, not a correction of CMS's figure. CMS's 85% answers 'who wins a decision'; this answers 'how often does a closed dispute end in a provider win'."])
    L.claim("E04", f"Read together: the {pct(k_prov, N):.0f}% describes disputes that got through eligibility to a decision. {pct(inel, closed):.0f}% of closed disputes were ruled ineligible and never got that far.", None, display="interpretation",
            label="interpretation", hypothesis="H2", definition="Interpretation of E02 and E03.", filter="n/a", rows=None, source=SUPP, supports=["E02", "E03", "F03"])

    # ================================================================== defaults
    nd = int(d["dflt"].sum())
    pd_ = d[d["dflt"]]
    pn = d[d["default"] == "No"]
    L.claim("D01", f"{pct(nd, N):.0f}% of determinations were default decisions: one side didn't submit an offer or pay its fees ({nd:,}).", pct(nd, N), unit="%",
            display=f"{pct(nd, N):.0f}%", label="fact", hypothesis="H3", definition="Default Decision = 'Yes' / all payment determinations.", filter="All disputes", rows=N, source=PUF,
            extra={"by_quarter": {q: pct(int(x.dflt.sum()), len(x)) for q, x in d.groupby("quarter")}},
            caveats=["In a default, the certified IDR entity must rule for the party that submitted an offer and paid its fees."])
    L.claim("D02", f"The provider side won {pct(pd_.prov.sum(), len(pd_)):.0f}% of default decisions and {pct(pn.prov.sum(), len(pn)):.1f}% of contested ones.",
            pct(pn.prov.sum(), len(pn)), unit="%", display=f"{pct(pn.prov.sum(), len(pn)):.1f}%", ci=wilson(int(pn.prov.sum()), len(pn)), ci_method="Wilson score interval",
            label="fact", hypothesis="H3", definition="Share prevailing for the provider side among Default Decision = 'Yes' and = 'No' determinations.", filter="Default Decision Yes / No (N/R excluded)",
            rows=len(pd_) + len(pn), source=PUF, extra={"default_pct": pct(pd_.prov.sum(), len(pd_)), "default_n": len(pd_), "contested_n": len(pn)},
            caveats=["CMS reports the same split (90% and 84%) in its July 2026 background report."])

    # ================================================================== offers vs QPA (line items)
    lp = li[li["prev_pct"].notna()]
    med_all = float(lp["prev_pct"].median() * 100)
    lprov, lplan = lp[lp["outcome"] == PROV], lp[lp["outcome"] == PLAN]
    L.claim("Q01", f"The median winning offer was {med_all / 100:.1f} times the QPA ({med_all:.0f}% of it).", round(med_all), unit="% of QPA", display=f"{med_all / 100:.1f}×",
            label="fact", hypothesis="H4", definition="Median of 'Prevailing Party Offer as % of QPA' across line items where it is reported.", filter="Line items with a reported ratio (excludes N/A, N/R and '+' = QPA not reported)",
            rows=len(lp), source=PUF, extra={"items": len(lp), "q1": round(float(lp.prev_pct.quantile(.25) * 100)), "q3": round(float(lp.prev_pct.quantile(.75) * 100)),
                                             "share_reported": pct(len(lp), n_items)},
            caveats=["The QPA is what the initiating party reported and was not necessarily verified by the plan (CMS QPA disclaimer).",
                     "A ratio, not dollars: on low-cost codes a small dollar gap is a large percentage (CMS makes the same point)."])
    L.claim("Q02", f"When the provider side won, the median winning offer was {lprov.prev_pct.median():.1f}× the QPA; when the plan won, {lplan.prev_pct.median():.2f}×.",
            round(float(lprov.prev_pct.median() * 100)), unit="% of QPA", display=f"{lprov.prev_pct.median():.1f}×", label="fact", hypothesis="H4",
            definition="Median prevailing offer as % of QPA, split by payment determination outcome.", filter="Line items with a reported ratio", rows=len(lprov) + len(lplan), source=PUF,
            extra={"plan_med": round(float(lplan.prev_pct.median() * 100)), "prov_offer_med": round(float(li.prov_pct.median() * 100)), "plan_offer_med": round(float(li.plan_pct.median() * 100))})
    above = d[d["has_prev"]]
    k_above = int(d["any_above"].sum())
    cms_above = S["q3"]["pd_above_qpa"] + S["q4"]["pd_above_qpa"]
    L.claim("Q03", f"The winning offer was above the QPA in {pct(k_above, N):.0f}% of determinations (CMS reports {pct(cms_above, cms_total):.0f}%).", pct(k_above, N), unit="%",
            display=f"{pct(k_above, N):.0f}%", label="fact", hypothesis="H4", definition="Disputes with at least one line item whose prevailing offer exceeds the QPA, over all determinations. CMS: Table 12 row 'Prevailing Offer is Greater than the QPA' / total.",
            filter="All disputes", rows=N, source=PUF, extra={"k": k_above, "cms_pct": pct(cms_above, cms_total), "cms_k": int(cms_above), "with_ratio": len(above)},
            caveats=["CMS's exact rule for batched disputes isn't published, and its footnote describes a different denominator than the one that reproduces 87%. Our rule gets within half a point; the exact rule is unknown."])
    bycat = lp.groupby("cat").prev_pct.agg(["median", "size", lambda s: s.quantile(.25), lambda s: s.quantile(.75)]).reset_index()
    bycat.columns = ["cat", "median", "size", "q1", "q3"]
    bycat = bycat[bycat["cat"] != "All other services"].sort_values("median")
    lo, hi = bycat.iloc[0], bycat.iloc[-1]
    L.claim("Q04", f"By service type, the median winning offer ranges from {lo['median']:.1f}× the QPA ({lo['cat'].lower()}) to {hi['median']:.1f}× ({hi['cat'].lower()}).",
            round(float(hi["median"] * 100)), unit="% of QPA", display=f"{lo['median']:.1f}× to {hi['median']:.1f}×", label="fact", hypothesis="H4",
            definition="Median prevailing offer as % of QPA by CMS Table 14 service type (CPT ranges).", filter=f"Service types with {MIN_CAT:,}+ determinations", rows=len(lp), source=PUF,
            extra={"by_cat": [{"cat": r.cat, "median": round(r.median * 100), "q1": round(r.q1 * 100), "q3": round(r.q3 * 100), "items": int(r.size)} for r in bycat.itertuples()],
                   "check_vs_cms": [{"specialty": s["specialty"], "cms_q4": s["median_pct"],
                                     "ours_q4": round(float(li[(li.quarter == "2025 Q4") & (li.cat_full == s["specialty"])].prev_pct.median() * 100))}
                                    for s in t14 if s["specialty"] in keep_cats]},
            caveats=["Service types follow CMS's own CPT ranges from Table 14; where CMS ranges overlap, the narrowest range wins."])
    L.claim("Q05", "A typical winning offer is a multiple of the QPA in every service type, but how big a multiple depends heavily on what was billed. The overall median is not a number to plan around.", None,
            display="interpretation", label="interpretation", hypothesis="H4", definition="Interpretation of Q01 and Q04.", filter="n/a", rows=None, source=PUF, supports=["Q01", "Q04"])

    # ================================================================== time to decision
    w30 = int((d["days"] <= 30).sum())
    mq = {q: float(x.days.median()) for q, x in d.groupby("quarter")}
    L.claim("T01", f"{pct(w30, N):.0f}% of determinations were made within 30 business days of initiation ({w30:,}).", pct(w30, N), unit="%", display=f"{pct(w30, N):.0f}%",
            label="fact", hypothesis="H5", definition="'Length of Time to Make Determination' (business days from initiation to determination) <= 30.", filter="All disputes", rows=N, source=PUF,
            extra={"k": w30}, caveats=["30 business days is the regulatory target for a determination after the IDR entity is selected; this field counts from initiation, as CMS's own figure does.",
                                       "Time until the plan actually pays is not in the data."])
    L.claim("T02", f"The median time to a determination fell from {mq['2025 Q3']:.0f} business days in Q3 to {mq['2025 Q4']:.0f} in Q4 2025.", mq["2025 Q4"], unit="business days",
            display=f"{mq['2025 Q4']:.0f}", label="fact", hypothesis="H5", definition="Median 'Length of Time to Make Determination' by closing quarter.", filter="All disputes", rows=N, source=PUF,
            extra={"q3": mq["2025 Q3"], "q4": mq["2025 Q4"], "p90": float(d.days.quantile(.9)), "median": float(d.days.median())},
            caveats=["Closing-quarter medians mix new disputes with backlog cases closed that quarter."])

    # ================================================================== practice size (non-default determinations)
    ct = pn[pn["size"].isin(SIZES)]
    small = ct[ct["size"] == SIZES[0]]
    larger = ct[ct["size"] != SIZES[0]]
    ps, pl = small.prov.mean(), larger.prov.mean()
    se = math.sqrt(ps * (1 - ps) / len(small) + pl * (1 - pl) / len(larger))
    diff = (ps - pl) * 100
    by_size = [{"size": s, "n": int((ct["size"] == s).sum()), "prov_pct": pct(ct[ct["size"] == s].prov.sum(), (ct["size"] == s).sum()),
                "ci": wilson(int(ct[ct["size"] == s].prov.sum()), int((ct["size"] == s).sum()))} for s in SIZES]
    n_small_all = int((d["size"] == SIZES[0]).sum())
    L.claim("P01", f"Practices and facilities with fewer than 20 employees were in {pct(n_small_all, N):.0f}% of determinations ({n_small_all:,}).", pct(n_small_all, N), unit="%",
            display=f"{pct(n_small_all, N):.0f}%", label="fact", hypothesis="H6", definition="Practice/Facility Size = 'Fewer than 20 Employees' / all determinations.", filter="All disputes", rows=N, source=PUF,
            caveats=["Size is self-reported by the provider on the Notice of Offer form, and is 'N/R' when the provider submitted no offer.", "A large group can bill under a small entity, so size is not the same as 'independent'."])
    L.claim("P02", f"In contested determinations, the under-20-employee group prevailed {ps * 100:.1f}% of the time, against {pl * 100:.1f}% for larger groups ({diff:+.1f} points).",
            round(diff, 1), unit="points", display=f"{diff:+.1f} pts", ci=(round(diff - Z * se * 100, 1), round(diff + Z * se * 100, 1)), ci_method="Normal approximation for a difference in proportions (sampling error only)",
            label="fact", hypothesis="H6", definition="Provider-side win rate among Default Decision = 'No' determinations, by self-reported practice size.", filter="Contested determinations with a reported size",
            rows=len(ct), source=PUF, extra={"by_size": by_size, "small_pct": round(ps * 100, 1), "larger_pct": round(pl * 100, 1)},
            caveats=["An association, not an effect of size: service mix, state and who represents the practice all differ by size."])
    nr = d[d["size"] == "N/R"]
    L.claim("P03", f"When practice size is blank (the provider filed no offer), the plan won {pct(nr.plan.sum(), len(nr)):.0f}% of {len(nr):,} determinations.",
            pct(nr.plan.sum(), len(nr)), unit="%", display=f"{pct(nr.plan.sum(), len(nr)):.0f}%", label="fact", hypothesis="H3", definition="Plan-prevailing share where Practice/Facility Size = 'N/R'.",
            filter="Practice/Facility Size = N/R", rows=len(nr), source=PUF, caveats=["Size is collected on the provider's offer form, so 'N/R' mostly marks disputes where the provider didn't submit an offer."])

    # ================================================================== headline verdicts (hypotheses written at the start of the deep-dive)
    L.claim("H1_V", f"Supported: the {pct(k_prov, N):.0f}% rebuilds from the public line-item file, with {int(cms_total - N)} fewer determinations than CMS's {int(cms_total):,}.", "supported", display="Supported", label="fact", hypothesis="H1",
            definition="H1: CMS's headline share can be rebuilt from the PUF. Rule: within 1 percentage point and 0.1% of the count.", filter="n/a", rows=None, source=PUF, supports=["F03", "F04", "F05"])
    L.claim("H2_V", f"Supported: with ineligible and other closures counted, the provider side won {pct(cms_prov, closed):.0f}% of closed disputes, not {pct(k_prov, N):.0f}%.", "supported", display="Supported",
            label="interpretation", hypothesis="H2", definition="H2: the headline overstates how often a filed dispute ends in a provider win, because ineligible disputes are outside its denominator. Rule: share falls by 10+ points.",
            filter="n/a", rows=None, source=SUPP, supports=["E02", "E03"])
    L.claim("H3_V", f"Not supported: removing default decisions moves the provider share from {pct(k_prov, N):.1f}% to {pct(pn.prov.sum(), len(pn)):.1f}%.", "not supported", display="Not supported",
            label="fact", hypothesis="H3", definition="H3: default decisions (one side didn't participate) drive the high provider win rate. Rule: excluding defaults lowers it by 5+ points.",
            filter="n/a", rows=None, source=PUF, supports=["D01", "D02"])
    L.claim("H4_V", "Supported: winning offers sit well above the QPA in every service type, with a wide spread between types.", "supported", display="Supported", label="fact", hypothesis="H4",
            definition="H4: the winning offer is typically above the QPA, and by how much varies by service type. Rule: median > 1× QPA overall and type medians differ by 2× or more.",
            filter="n/a", rows=None, source=PUF, supports=["Q01", "Q03", "Q04"])
    L.claim("H5_V", f"Supported: {pct(w30, N):.0f}% within 30 business days, and the median fell quarter to quarter.", "supported", display="Supported", label="fact", hypothesis="H5",
            definition="H5: most determinations now arrive within 30 business days of initiation. Rule: more than 50%.", filter="n/a", rows=None, source=PUF, supports=["T01", "T02"])
    L.claim("H6_V", f"Not supported: the under-20 group won slightly more often in contested cases ({diff:+.1f} points).", "not supported", display="Not supported", label="fact", hypothesis="H6",
            definition="H6: small practices (fewer than 20 employees) prevail less often than larger ones in contested determinations. Rule: lower by 2+ points.",
            filter="n/a", rows=None, source=PUF, supports=["P01", "P02"])
    L.claim("U01", "Unknown: whether, when and how much the plan actually paid after a determination. The PUF ends at the decision.", "unknown", display="Unknown", label="fact",
            definition="Not in the PUF or supplemental tables.", filter="n/a", rows=None, source=PUF)
    L.claim("U02", "Unknown: the dollar value of the winning offers for a given determination. Dollar amounts sit in a separate QPA-and-offers tab that has no dispute ID to link it.", "unknown",
            display="Unknown", label="fact", definition="The PUF's 'QPA and Offers' tab carries dollar amounts but no Dispute Number or DLI Number.", filter="n/a", rows=None, source=PUF)
    L.claim("U03", "Unknown: why a given dispute was found ineligible, by service type or state. The PUF only holds disputes that reached a determination.", "unknown", display="Unknown",
            label="fact", definition="Ineligible line items are excluded from the PUF; CMS publishes only totals.", filter="n/a", rows=None, source=SUPP)

    # ================================================================== cited context (read in CMS's PDF and the Federal Register; not computed here)
    import pymupdf
    bg_text = re.sub(r"\s+", " ", " ".join(p.get_text() for p in pymupdf.open(RAW / "federal-idr-supplemental-background-2025-q3-2025-q4.pdf")))
    def cite(pattern):
        m = re.search(pattern, bg_text)
        if not m:
            raise SystemExit(f"cited sentence not found in the CMS PDF: {pattern}")
        return m
    m85 = cite(r"prevailing party in approximately (\d+)% of payment determinations made in the last six months of 2025, a slight decrease compared to the first six months of 2025 \((\d+)%\)")
    mel = cite(r"Approximately (\d+)% of disputes were found ineligible in the first six months of 2022.*?further declined to (\d+)% in the last six months of 2025")
    mtop = cite(r"The top ten initiating parties represented approximately (\d+)% of all disputes initiated in the last six months of 2025")
    cite(r"most frequently been found ineligible because the mandatory 90-calendar-day cooling off period has not been completed, or the dispute falls under a specified state law or an All-")
    cite(r"health plans and issuers often benchmarked their offers to the QPA, providers, facilities, and providers of air ambulance services often benchmarked their offers to past OON payment amounts")
    mfr = cite(r"Federal Independent Dispute Resolutions Operations, (\d+) FR (\d+) \((\w+ \d+, \d{4})\)")
    mpo = cite(r"launched the Federal IDR portal on (\w+ \d+, \d{4})")
    mvo = cite(r"disputing parties initiated ([\d,]+) disputes through the Federal IDR portal, (\d+)% more than the first six months of 2025 \(([\d,]+) disputes\)")
    mel2 = cite(r"which decreased to (\d+)% in the last six months of 2024")
    m30 = cite(r"approximately (\d+)% \(([\d,]+)\) of payment determinations were .{0,400}?within 30 business days, a significant increase compared to (\d+)% \(([\d,]+)\) in the first six months of 2025")
    mpd = cite(r"rendered ([\d,]+) payment determinations in the last six months of 2025, approximately a (\d+)% increase from the first six months of 2025 \(([\d,]+) determinations\)")
    mdf = cite(r"default decisions in the last six months of 2025 \((\d+)%\) decreased compared to the first six months of 2025 \((\d+)%\)")
    mnd = cite(r"non-default decision win rate decreased in the last six months of 2025 \((\d+)%\) from the first six months of 2025 \((\d+)%\)")
    mmx = cite(r"Emergency department services made up the greatest share \((\d+)%\) of payment determinations, followed by radiology services which accounted for (\d+)%")
    mt3 = cite(r"represent thousands of clinicians across multiple states and accounted for approximately (\d+)% of all disputes initiated in the last six months of 2025")
    cite(r"low-dollar items and services had higher prevailing offers expressed as a percentage of the QPA, partly because a small dollar difference translates into a large percentage difference")
    mbt = cite(r"Batched disputes accounted for approximately (\d+)% \(([\d,]+)\) of all payment determinations")
    ctx_more = [("CTX_DEF", f"{mdf.group(2)}% → {mdf.group(1)}%", f"CMS: default decisions fell from {mdf.group(2)}% of payment determinations in January-June 2025 to {mdf.group(1)}% in July-December 2025."),
                ("CTX_NONDEF", f"{mnd.group(2)}% → {mnd.group(1)}%", f"CMS: the provider side's win rate in non-default decisions fell from {mnd.group(2)}% in January-June 2025 to {mnd.group(1)}% in July-December 2025."),
                ("CTX_MIX", f"{mmx.group(1)}% · {mmx.group(2)}%", f"CMS: emergency department services made up {mmx.group(1)}% of payment determinations in July-December 2025, and radiology {mmx.group(2)}%."),
                ("CTX_TOP3", f"{mt3.group(1)}%", f"CMS: the top three initiating parties accounted for about {mt3.group(1)}% of disputes initiated in July-December 2025."),
                ("CTX_LOWD", "Low-dollar caveat", "CMS: low-dollar items and services show higher winning offers as a percentage of the QPA, partly because a small dollar difference is a large percentage difference."),
                ("CTX_BATCHED", f"{mbt.group(1)}%", f"CMS: batched disputes were about {mbt.group(1)}% ({mbt.group(2)}) of payment determinations in July-December 2025.")]
    ctx = [("CTX_85", f"{m85.group(1)}%", f"CMS: providers, facilities or air ambulance providers were the prevailing party in approximately {m85.group(1)}% of payment determinations in July-December 2025, down from {m85.group(2)}% in the first half."),
           ("CTX_ELIG", f"{mel.group(1)}% → {mel.group(2)}%", f"CMS: about {mel.group(1)}% of disputes were found ineligible in the first half of 2022, falling to {mel.group(2)}% in the second half of 2025."),
           ("CTX_REASON", "Cooling-off · state law", "CMS: since late 2024 the most frequent ineligibility reasons are an unfinished 90-day cooling-off period, or a specified state law or All-Payer Model Agreement that applies instead."),
           ("CTX_BENCH", "QPA vs. past rates", "CMS: plans often benchmarked offers to the QPA; providers often benchmarked to past out-of-network payments and past in-network rates."),
           ("CTX_CONC", f"{mtop.group(1)}%", f"CMS: the top ten initiating parties or their representatives accounted for about {mtop.group(1)}% of disputes initiated in July-December 2025."),
           ("CTX_PORTAL", mpo.group(1), f"CMS: the federal government launched the Federal IDR portal on {mpo.group(1)}."),
           ("CTX_VOL", f"{mvo.group(3)} → {mvo.group(1)}", f"CMS: {mvo.group(1)} disputes were initiated in July-December 2025, {mvo.group(2)}% more than the {mvo.group(3)} initiated in January-June 2025."),
           ("CTX_30D", f"{m30.group(3)}% → {m30.group(1)}%", f"CMS: {m30.group(1)}% of payment determinations in July-December 2025 were made within 30 business days, up from {m30.group(3)}% in January-June 2025."),
           ("CTX_PD", f"{mpd.group(3)} → {mpd.group(1)}", f"CMS: certified IDR entities made {mpd.group(1)} payment determinations in July-December 2025, up {mpd.group(2)}% from {mpd.group(3)} in January-June 2025."),
           ("CTX_RULE", f"{mfr.group(1)} FR {mfr.group(2)}", f"Federal IDR Operations final rule, published in the Federal Register {mfr.group(3)} ({mfr.group(1)} FR {mfr.group(2)}): CMS says it will improve eligibility determinations and speed up payment determinations.")]
    ctx += ctx_more
    for cid, disp, stmt in ctx:
        s = BG if cid != "CTX_RULE" else {"file": f"Federal Register, {mfr.group(1)} FR {mfr.group(2)} ({mfr.group(3)}), as cited in the CMS background report (footnote 15)",
                                           "url": "https://www.federalregister.gov/documents/2026/06/04/2026-11140/federal-independent-dispute-resolution-operations",
                                           "sha256": None, "access_date": "2026-12-10"}
        ex = {"CTX_85": {"h1": int(m85.group(2)), "h2": int(m85.group(1))},
              "CTX_ELIG": {"h1_2022": int(mel.group(1)), "h2_2024": int(mel2.group(1)), "h2_2025": int(mel.group(2))},
              "CTX_VOL": {"h1_2025": int(mvo.group(3).replace(",", "")), "h2_2025": int(mvo.group(1).replace(",", "")), "growth_pct": int(mvo.group(2))},
              "CTX_30D": {"h1_2025": int(m30.group(3)), "h2_2025": int(m30.group(1))},
              "CTX_PD": {"h1_2025": int(mpd.group(3).replace(",", "")), "h2_2025": int(mpd.group(1).replace(",", ""))},
              "CTX_DEF": {"h1_2025": int(mdf.group(2)), "h2_2025": int(mdf.group(1))},
              "CTX_NONDEF": {"h1_2025": int(mnd.group(2)), "h2_2025": int(mnd.group(1))},
              "CTX_MIX": {"ed": int(mmx.group(1)), "radiology": int(mmx.group(2))},
              "CTX_BATCHED": {"pct": int(mbt.group(1)), "n": int(mbt.group(2).replace(",", ""))}}.get(cid)
        L.claim(cid, stmt, disp, display=disp, label="fact", extra=ex, definition="Cited context, not computed here. Verification: the sentence was matched by regex in the text of the CMS PDF on every build (analysis/run_analysis.py).",
                filter="n/a", rows=None, source=s, caveats=["Paraphrased from CMS's report in plain words; see the source for exact wording."])

    # ================================================================== recommendations (what to check before starting a dispute)
    recs = [
        ("Check eligibility before you file: the 90-day cooling-off period, whether a state law or All-Payer Model applies, and whether items can be batched.",
         f"{pct(inel, closed):.0f}% of closed disputes were found ineligible, and plans challenged eligibility in {pct(chal, init):.0f}%. An ineligible dispute costs fees and time and produces no decision.", "Low", "High", ["E01", "E02", "CTX_REASON"]),
        ("Submit your offer and pay your fees on time, every time.", f"{pct(nd, N):.0f}% of determinations were defaults, decided for the side that filed and paid. Where size was blank because the provider filed no offer, the plan won {pct(nr.plan.sum(), len(nr)):.0f}% of the time.", "Low", "High", ["D01", "D02", "P03"]),
        ("Look up outcomes for your own service type, not the headline.", f"The median winning offer ranges from {lo['median']:.1f}× to {hi['median']:.1f}× the QPA depending on the service. Use 'Check a dispute type' and read the sample size.", "Low", "Medium", ["Q04", "Q05"]),
        ("Write down the basis for your offer: past out-of-network payments and in-network rates for the same service.", "CMS reports that providers who prevail tend to benchmark to those, while plans benchmark to the QPA.", "Medium", "Medium", ["CTX_BENCH", "Q02"]),
        ("Plan cash flow for weeks to months before a decision, and track payment after it.", f"{pct(w30, N):.0f}% of determinations arrived within 30 business days of initiation; one in ten took {d.days.quantile(.9):.0f} business days or more. Payment timing after the decision isn't in the public data.", "Low", "Medium", ["T01", "T02", "U01"]),
    ]
    for i, (stmt, why, eff, imp, sup) in enumerate(recs, 1):
        L.claim(f"REC{i}", stmt, i, display=str(i), label="recommendation", definition="Recommendation drawn from the supporting claims. Not legal or billing advice.", filter="n/a",
                rows=None, source=PUF, supports=sup, extra={"why": why, "effort": eff, "impact": imp})

    dash = build_dashboard_data(li, d, dc, cats, S, keep_cats)
    ex_cat, ex_state, ex_size = "Emergency department", "TX", SIZES[0]
    x = dash["tool"][f"{ex_cat}|{ex_state}|{ex_size}"]
    L.claim("X01", f"Example lookup ({ex_cat.lower()}, {ex_state}, fewer than 20 employees): {x['n']:,} determinations, {pct(x['p'], x['n']):.0f}% to the provider side; "
            f"median winning offer {x['qp'] / 100:.1f}× the QPA when the provider side won and {x['qh'] / 100:.1f}× when the plan won.", pct(x["p"], x["n"]), unit="%",
            display=f"{pct(x['p'], x['n']):.0f}%", ci=x["ci"], ci_method="Wilson score interval", label="fact",
            definition="The 'Check a dispute type' tool's cell for this service type, state and practice size: past public outcomes, not a prediction.",
            filter=f"Service type {ex_cat}; Location of Service {ex_state}; Practice/Facility Size {ex_size}", rows=x["n"], source=PUF,
            extra={"cat": ex_cat, "state": ex_state, "size": ex_size, **x},
            caveats=["A sample of past determinations, not a forecast for any dispute.", "Disputes ruled ineligible are not in the file."])
    receipts_and_robustness(L, li, d, dc, t14, dash, S, keep_cats, n_items, N, k_prov, cms_total, cms_prov, closed)
    assert C_SAME_SHARE(k_prov, N, cms_prov, cms_total)
    L.write(OUT / "claims.json")
    (OUT / "dashboard_data.json").write_text(json.dumps(dash, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print("claims:", len(L.claims), " dashboard_data KB:", (OUT / "dashboard_data.json").stat().st_size // 1024)


# ------------------------------------------------------------------ Step 3 of the v2 spec: grain, join and roll-up receipts, reconciliation, robustness
def range_matches(codes, table14):
    """For each distinct service code: how many CMS Table 14 CPT ranges contain it, and the narrowest / widest one."""
    ranges = []
    for s in table14:
        if s["specialty"] == "Air Ambulance":
            continue
        for part in s["range"].split(","):
            lo, hi = [code_key(x) for x in part.split("-")]
            ranges.append((lo[0], lo[1], hi[1], s["specialty"]))
    out = {}
    for c in codes:
        k = code_key(c)
        if not k:
            out[c] = (-1, None, None)            # not a CPT-style code (HCPCS Level II drug, supply and service codes)
            continue
        hits = sorted([(hi - lo, sp) for typ, lo, hi, sp in ranges if typ == k[0] and lo <= k[1] <= hi])
        out[c] = (len(hits), hits[0][1] if hits else None, hits[-1][1] if hits else None)
    return out, len(ranges)


def receipts_and_robustness(L, li, d, dc, t14, dash, S, keep_cats, n_items, N, k_prov, cms_total, cms_prov, closed):
    file_ = li["file"].astype(str)
    AIR = "Air ambulance"

    # ---------------- G01 grain ladder: what one row is at each step, and the row counts
    tabs = {f: {"line_items": int((file_ == f).sum()), "disputes": int(li.loc[file_ == f, "dispute"].nunique())} for f in ["Emergency and non-emergency", AIR]}
    g = li.groupby("dispute", observed=True)
    in_both_tabs = int((g["file"].nunique() > 1).sum())
    in_both_q = int((g["quarter"].nunique() > 1).sum())
    assert sum(t["line_items"] for t in tabs.values()) == n_items and sum(t["disputes"] for t in tabs.values()) == N
    per = g.size()
    L.claim("G01", f"The {n_items:,} line items come from two tabs of the public file: {tabs['Emergency and non-emergency']['line_items']:,} emergency and non-emergency items "
            f"({tabs['Emergency and non-emergency']['disputes']:,} disputes) and {tabs[AIR]['line_items']:,} air ambulance items ({tabs[AIR]['disputes']:,} disputes). "
            f"No dispute appears in both tabs ({in_both_tabs}) or both quarters ({in_both_q}).", n_items, display=f"{n_items:,}", label="fact",
            definition="Row and distinct-Dispute-Number counts per CSV tab, Q3 + Q4.", filter="All rows", rows=n_items, source=PUF,
            extra={"tabs": tabs, "in_both_tabs": in_both_tabs, "in_both_quarters": in_both_q,
                   "items_per_dispute": {"median": float(per.median()), "mean": round(float(per.mean()), 2), "max": int(per.max())},
                   "ladder": [{"step": "Line items (both tabs)", "one_row_is": "one item or service in a decided dispute", "rows": n_items},
                              {"step": "Line items + service type", "one_row_is": "one item or service in a decided dispute", "rows": n_items},
                              {"step": "Disputes", "one_row_is": "one dispute = one payment determination", "rows": N},
                              {"step": "Closed disputes (CMS tables)", "one_row_is": "one dispute closed for any reason", "rows": int(closed)}]})

    # ---------------- G02 roll-up rule: line items -> disputes; does any dispute have mixed outcomes?
    mixed = {c: int((g[c].nunique() > 1).sum()) for c in ["outcome", "default", "size", "days"]}
    nr_items = int((li["outcome"].astype(str) == "N/R").sum())
    nr_disp = int(li.loc[li["outcome"].astype(str) == "N/R", "dispute"].nunique())
    L.claim("G02", f"Aggregating line items to the dispute level loses nothing: {mixed['outcome']} disputes have different outcomes on different line items, and {mixed['default']} have mixed default flags. "
            f"{nr_items} line items ({nr_disp} disputes) have an outcome of N/R; they stay in the denominator and are not counted as provider wins.", mixed["outcome"], display=str(mixed["outcome"]),
            label="fact", definition="Disputes whose line items carry more than one distinct value of the field. Aggregation rule: group by Dispute Number and take the dispute's value.",
            filter="All rows", rows=n_items, source=PUF, extra={"mixed": mixed, "nr_items": nr_items, "nr_disputes": nr_disp})

    # ---------------- J01 join receipt: service code -> CMS Table 14 CPT range (range join, many-to-one)
    em = li.loc[file_ != AIR, "code"].astype(str)
    rm, n_ranges = range_matches(em.unique(), t14)
    vc = em.value_counts()
    nm = pd.Series({c: rm[c][0] for c in vc.index})
    w = vc.reindex(nm.index)
    one, multi, none_, noncpt = int(w[nm == 1].sum()), int(w[nm >= 2].sum()), int(w[nm == 0].sum()), int(w[nm == -1].sum())
    air_items = tabs[AIR]["line_items"]
    matched = one + multi + air_items
    rows_out = int(len(li))          # the lookup is applied in place: one service type per row, no fan-out possible
    assert rows_out == n_items and matched + none_ + noncpt == n_items
    L.claim("J01", f"Join receipt: {n_items:,} line items in, {rows_out:,} out. {pct(matched, n_items)}% get a CMS service type ({matched:,}): {one:,} fall in exactly one CPT range, "
            f"{multi:,} in two or more overlapping ranges (the narrowest wins), and {air_items:,} air ambulance items are typed by their tab. "
            f"{none_ + noncpt:,} ({pct(none_ + noncpt, n_items)}%) match no range: {noncpt:,} are not CPT-style codes and {none_:,} are CPT numbers outside every range.",
            pct(matched, n_items), unit="%", display=f"{pct(matched, n_items)}%", label="fact",
            definition=f"Range join of the line item's service code to the {n_ranges} CPT ranges in CMS Supplemental Table 14 (Q4): low <= code <= high. Left join; many-to-one.",
            filter="All line items", rows=n_items, source=PUF,
            extra={"rows_in": n_items, "rows_out": rows_out, "matched": matched, "one_range": one, "multi_range": multi, "air_by_tab": air_items,
                   "no_range": none_, "non_cpt": noncpt, "unmatched": none_ + noncpt, "unmatched_pct": pct(none_ + noncpt, n_items), "n_ranges": n_ranges,
                   "top_unmatched": {k: int(v) for k, v in w[nm <= 0].sort_values(ascending=False).head(6).items()},
                   "top_multi": {k: int(v) for k, v in w[nm >= 2].sort_values(ascending=False).head(5).items()}},
            caveats=["The headline never passes through this join: outcome is a dispute-level field. The join only feeds the service-type breakdowns.",
                     "Unmatched items stay in every total and appear as 'All other services' in charts."])

    # ---------------- J02 join sensitivity: assign multi-range codes to the widest range instead of the narrowest
    lp = li[(file_ != AIR) & li["prev_pct"].notna()][["code", "prev_pct", "cat_full"]].copy()
    lp["code"] = lp["code"].astype(str)
    lp["alt"] = lp["code"].map(lambda c: rm[c][2] if rm[c][0] >= 2 else None).fillna(lp["cat_full"])
    base = lp.groupby("cat_full")["prev_pct"].median() * 100
    alt = lp.groupby("alt")["prev_pct"].median() * 100
    named = [c for c in keep_cats if c != "Air Ambulance"]
    diffs = {c: round(float(alt.get(c, np.nan) - base.get(c, np.nan)), 1) for c in named}
    worst = max(diffs, key=lambda c: abs(diffs[c]) if not math.isnan(diffs[c]) else -1)
    moves = sorted({(rm[c][1], rm[c][2]) for c in nm[nm >= 2].index if rm[c][1] != rm[c][2]})
    touched = sorted({x for pair in moves for x in pair} & set(named))
    L.claim("J02", f"Join sensitivity: if the {multi:,} items in overlapping ranges go to the widest range instead of the narrowest, the median winning offer moves by at most "
            f"{abs(diffs[worst]):g} percentage points of the QPA in any named service type. "
            + ("None of the overlaps involve a named type; they only move items between small types grouped as 'All other services'." if not touched
               else f"Overlaps touch: {', '.join(touched)}."), abs(diffs[worst]), display=f"{abs(diffs[worst]):g} pts", label="fact",
            definition="Median prevailing offer as % of QPA by service type, recomputed with multi-range codes assigned to the widest matching range; largest absolute change.",
            filter="Emergency and non-emergency line items with a reported ratio", rows=len(lp), source=PUF,
            extra={"diffs": diffs, "moves": [{"narrowest": a, "widest": b} for a, b in moves], "named_types_touched": touched})

    # ---------------- J03 reconciliation of service-type medians to CMS Table 14 (Q4)
    chk = L.claims["Q04"]["extra"]["check_vs_cms"]
    miss = [{"type": SHORT.get(c["specialty"], c["specialty"]), "cms": c["cms_q4"], "ours": c["ours_q4"]} for c in chk if c["ours_q4"] != c["cms_q4"]]
    L.claim("J03", f"Service-type medians match CMS's Table 14 exactly for {len(chk) - len(miss)} of {len(chk)} types in Q4; the others are "
            + "; ".join(f"{m['type'].lower()} {m['ours']:g}% vs CMS {m['cms']:g}%" for m in miss) + " of the QPA.", len(chk) - len(miss), display=f"{len(chk) - len(miss)} of {len(chk)}",
            label="fact", definition="Our Q4 median prevailing offer as % of QPA by Table 14 specialty, against the value CMS prints in Table 14.", filter="2025 Q4", rows=len(chk),
            source=SUPP, extra={"mismatches": miss}, caveats=["Not caused by overlapping CPT ranges (see J02). The cause is unknown; CMS does not publish its exact assignment rule."])

    # ---------------- X02 the followed record's segment (object permanence in the video)
    ex_cat, ex_state = "Emergency department", dash["lineage"]["puf"]["sample"][0]["state"]
    xs = dash["tool"][f"{ex_cat}|{ex_state}|*"]
    assert xs["n"] >= MIN_CELL
    L.claim("X02", f"Lookup for the dispute followed through the lineage ({dash['lineage']['dispute']}): {ex_cat.lower()}, {ex_state}, any practice size: {xs['n']:,} determinations, "
            f"{pct(xs['p'], xs['n']):.0f}% to the provider side.", pct(xs["p"], xs["n"]), unit="%", display=f"{pct(xs['p'], xs['n']):.0f}%", ci=xs["ci"], ci_method="Wilson score interval",
            label="fact", definition="The 'Check a dispute type' tool's cell for this service type and state, all practice sizes: past public outcomes, not a prediction.",
            filter=f"Service type {ex_cat}; Location of Service {ex_state}", rows=xs["n"], source=PUF, extra={"cat": ex_cat, "state": ex_state, **xs},
            caveats=["A sample of past determinations, not a forecast for any dispute.", "Disputes ruled ineligible are not in the file."])

    # ---------------- R01-R05 robustness of the headline
    nonair = d[d["file"] != AIR]
    k_na = int(nonair["prov"].sum())
    L.claim("R01", f"Without air ambulance, the provider side won {pct(k_na, len(nonair))}% of {len(nonair):,} determinations.", pct(k_na, len(nonair)), unit="%",
            display=f"{pct(k_na, len(nonair))}%", ci=wilson(k_na, len(nonair)), ci_method="Wilson score interval", label="fact",
            definition="Provider-side share among disputes from the emergency and non-emergency tab only.", filter="Emergency and non-emergency tab", rows=len(nonair), source=PUF)

    def share_rows(frame, key, top):
        out = []
        for v, x in frame.groupby(key, observed=True):
            n = len(x)
            if n >= MIN_CELL:
                k = int(x["prov"].sum())
                out.append({"group": str(v), "n": n, "pct": pct(k, n), "ci": list(wilson(k, n))})
        return sorted(out, key=lambda r: -r["n"])[:top]

    by_cat = share_rows(dc[dc["cat"] != "All other services"], "cat", 6)
    by_state = share_rows(d, "state", 5)
    lo_r = min(by_cat + by_state, key=lambda r: r["pct"])
    hi_r = max(by_cat + by_state, key=lambda r: r["pct"])
    L.claim("R02", f"Across the six largest service types and five largest states, the provider share runs from {lo_r['pct']}% ({lo_r['group']}) to {hi_r['pct']}% ({hi_r['group']}). "
            f"The provider side wins most decisions in every one.", lo_r["pct"], unit="%", display=f"{lo_r['pct']:.0f}–{hi_r['pct']:.0f}%", label="fact",
            definition="Provider-side share of determinations by service type (a dispute counts in each type it contains) and by state of service.",
            filter=f"Largest groups by determinations; groups under {MIN_CELL} suppressed", rows=N, source=PUF,
            extra={"by_cat": by_cat, "by_state": by_state, "all_majority": all(r["pct"] > 50 for r in by_cat + by_state)})

    q = {qq: pct(int(x["prov"].sum()), len(x)) for qq, x in d.groupby("quarter")}
    qs = sorted(q)
    L.claim("R03", f"Over time: {q[qs[0]]}% in {qs[0]}, {q[qs[1]]}% in {qs[1]}.", q[qs[1]] - q[qs[0]], unit="pts", display=f"{q[qs[0]]:.1f}% → {q[qs[1]]:.1f}%", label="fact",
            definition="Provider-side share of determinations by closing quarter.", filter="By quarter", rows=N, source=PUF, extra={"by_quarter": q},
            caveats=["CMS reports 88% for the first half of 2025 (cited); the PUF used here covers only the second half."])

    # Simpson check: does the quarter-to-quarter change point the same way inside the big groups as in the total?
    total_dir = np.sign(q[qs[1]] - q[qs[0]])
    def dirs(frame, key, groups):
        res = {}
        for gname in groups:
            x = frame[frame[key] == gname]
            a, b = x[x["quarter"] == qs[0]], x[x["quarter"] == qs[1]]
            if len(a) >= MIN_CELL and len(b) >= MIN_CELL:
                res[gname] = round(100 * (b["prov"].mean() - a["prov"].mean()), 1)
        return res
    dcat = dirs(dc, "cat", [r["group"] for r in by_cat])
    dst = dirs(d, "state", [r["group"] for r in by_state])
    dd = {"default": dirs(d, "default", ["Yes", "No"])}
    same = sum(1 for v in list(dcat.values()) + list(dst.values()) if np.sign(v) == total_dir)
    tot = len(dcat) + len(dst)
    L.claim("R04", f"Simpson's-paradox check: the provider share {'fell' if total_dir < 0 else 'rose'} from {qs[0]} to {qs[1]} overall, and moved the same way in {same} of {tot} "
            f"of the largest service types and states.", same, display=f"{same} of {tot}", label="fact",
            definition="Sign of the Q4 minus Q3 change in provider-side share, overall and within each of the largest service types and states.",
            filter=f"Groups with {MIN_CELL}+ determinations in both quarters", rows=N, source=PUF, extra={"by_cat": dcat, "by_state": dst, **dd, "total_change": q[qs[1]] - q[qs[0]]})

    # ---------------- D03 default decisions reconciled to CMS Table 12 ("only one party submitted an offer and paid fees")
    import openpyxl
    def t12(q, label):
        ws = openpyxl.load_workbook(RAW / f"federal-idr-supplemental-tables-{q}.xlsx", read_only=True, data_only=True)
        for sh in ws.worksheets:
            for row in sh.iter_rows(values_only=True):
                if row and isinstance(row[0], str) and row[0].strip().startswith(label) and len(row) > 3 and row[3] is not None:
                    return int(row[3])
        raise KeyError(label)
    cms_def = sum(t12(q, "Number of Payment Determinations where Only One Party Submitted an Offer") for q in ("2025-q3", "2025-q4"))
    ours_def = int(d["dflt"].sum())
    L.claim("D03", f"CMS's Table 12 counts {cms_def:,} determinations where only one party submitted an offer and paid fees ({pct(cms_def, cms_total):.0f}% of its {int(cms_total):,}); "
            f"the public file's default flag gives {ours_def:,}, {'the same count' if cms_def == ours_def else f'a difference of {cms_def - ours_def:,}'}.", cms_def, display=f"{cms_def:,}",
            label="fact", definition="Supplemental Table 12 'Only One Party Submitted an Offer and Paid Fees', Q3 + Q4, against PUF Default Decision = 'Yes'.",
            filter="2025 Q3 + Q4", rows=2, source=SUPP, extra={"cms": cms_def, "puf": ours_def, "cms_pct": pct(cms_def, cms_total)})

    # ---------------- spoken forms of the big counts (the video's voiceover reads these; never typed)
    L.claims["F01"]["extra"]["spoken"] = f"{n_items / 1e6:.0f} million"
    L.claims["F02"]["extra"]["spoken"] = f"{N / 1e6:.1f} million"

    # ---------------- cited context for "why now" and for the reconciliation gap
    import pymupdf
    def pdf_text(name):
        return re.sub(r"\s+", " ", " ".join(p.get_text() for p in pymupdf.open(RAW / name)))
    def find(pattern, text, what):
        m = re.search(pattern, text)
        if not m:
            raise SystemExit(f"cited sentence not found in {what}: {pattern}")
        return m
    tl_name = "federal-idr-operations-implementation-timeline.pdf"
    tl = pdf_text(tl_name)
    fee = find(r"reducing the administrative fee amount from \$(\d+) per party per dispute to \$(\d+) per party per dispute for disputes initiated on or after (\w+ \d+, \d{4})", tl, tl_name)
    batch = find(r"all batching provisions of the final rules will be applicable for disputes with open negotiation periods starting on or after (\w+ \d+, \d{4})", tl, tl_name)
    eff = find(r"applicability date of (\w+ \d+, \d{4}), which is the effective date of the final rules", tl, tl_name)
    gw = find(r"Notice that the IDR Gateway is coming in (late \d{4})", tl, tl_name)
    tl_date = find(r"Disputing Parties (\w+ \d+, \d{4})", tl, tl_name)
    fs_name = "federal-idr-operations-final-rule-fact-sheet.html"
    fs = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", (RAW / fs_name).read_text(encoding="utf-8", errors="ignore")))
    fs_date = find(r"Fact Sheets (\w+ \d+, \d{4}) Federal Independent Dispute Resolution Operations Final Rule", fs, fs_name)
    gi_name = "federal-idr-puf-general-information.pdf"
    gap = find(r"A very small number of disputes are closed as payment determinations at the dispute level although all line items in the dispute are marked as ineligible or resubmission needed", pdf_text(gi_name), gi_name)
    TL = src(tl_name, f"CMS, Federal IDR Operations Final Rules Implementation Timeline ({tl_date.group(1)})")
    for cid, disp, stmt, s in [
        ("CTX_FEE", f"${fee.group(1)} → ${fee.group(2)}", f"CMS: the 2026 final rules cut the federal administrative fee from ${fee.group(1)} to ${fee.group(2)} per party per dispute, for disputes initiated on or after {fee.group(3)}.", TL),
        ("CTX_BATCH", batch.group(1), f"CMS: the new batching rules apply to disputes whose open negotiation period starts on or after {batch.group(1)}.", TL),
        ("CTX_EFF", eff.group(1), f"CMS: most provisions of the final rules apply from {eff.group(1)}, their effective date; others wait for the new IDR Gateway, which CMS says is coming in {gw.group(1)}.", TL),
        ("CTX_FS", fs_date.group(1), f"CMS published its fact sheet on the Federal IDR Operations final rule on {fs_date.group(1)}.", src(fs_name, "CMS fact sheet, Federal IDR Operations Final Rule")),
        ("CTX_GAP", "PUF scope", "CMS: a very small number of disputes close as payment determinations although every line item was marked ineligible or resubmission needed; "
                                "such line items are not in the public use file. That is the likely reason the PUF has a few fewer determinations than CMS's tables.", src(gi_name, "CMS, Federal IDR PUF general information"))]:
        L.claim(cid, stmt, disp, display=disp, label="fact", definition="Cited context, not computed here. The sentence is matched by regex in the CMS document on every build (analysis/run_analysis.py).",
                filter="n/a", rows=None, source=s, caveats=["Paraphrased from CMS in plain words; see the source for exact wording."])


# ------------------------------------------------------------------ aggregate cubes for the dashboard (no row-level data)
def hist(s, bins):
    return np.histogram(s.dropna().values, bins=bins)[0].tolist()


def build_dashboard_data(li, d, dc, cats, S, keep_cats):
    states = sorted(s for s in d["state"].unique() if re.fullmatch(r"[A-Z]{2}", s))
    li = li.assign(oc=np.where(li["outcome"] == PROV, "P", np.where(li["outcome"] == PLAN, "H", "S")))
    dc = dc.assign(oc=np.where(dc["outcome"] == PROV, "P", np.where(dc["outcome"] == PLAN, "H", "S")))
    dd = d.assign(oc=np.where(d["prov"], "P", np.where(d["plan"], "H", "S")), cat="*")
    dims = ["quarter", "cat", "state", "oc"]
    cube = {}
    # disputes: category "*" uses each dispute once; a named category uses disputes that contain it (as CMS Table 14 does)
    for r in range(len(dims) + 1):
        for allset in itertools.combinations(dims, r):
            for frame, is_all_cat in ((dd, True), (dc, False)):
                if is_all_cat != ("cat" in allset):
                    continue
                f = frame
                keys = [k for k in dims if k not in allset]
                grp = f.groupby(keys, observed=True) if keys else [((), f)]
                for kv, x in grp:
                    kv = kv if isinstance(kv, tuple) else (kv,)
                    key = dict(zip(keys, kv))
                    kk = "|".join(str(key.get(k, "*")) for k in dims)
                    cube[kk] = {"n": len(x), "p": int(x["prov"].sum()), "h": int(x["plan"].sum()), "df": int(x["dflt"].sum()),
                                "dp": int((x["dflt"] & x["prov"]).sum()), "dm": float(x["days"].median()), "w30": int((x["days"] <= 30).sum()),
                                "dh": hist(x["days"], DAY_BINS)}
    # line items: prevailing offer as % of QPA
    lp = li[li["prev_pct"].notna()]
    for r in range(len(dims) + 1):
        for allset in itertools.combinations(dims, r):
            keys = [k for k in dims if k not in allset]
            grp = lp.groupby(keys, observed=True) if keys else [((), lp)]
            for kv, x in grp:
                kv = kv if isinstance(kv, tuple) else (kv,)
                key = dict(zip(keys, kv))
                kk = "|".join(str(key.get(k, "*")) for k in dims)
                c = cube.setdefault(kk, {"n": 0})
                v = x["prev_pct"] * 100
                c.update({"li": len(x), "qm": round(float(v.median())), "q1": round(float(v.quantile(.25))), "q3": round(float(v.quantile(.75))), "qh": hist(v, QPA_BINS)})
    # tool cube: service type x state x practice size, all of July-December 2025
    tool = {}
    dct = dc.assign(size=dc["size"].where(dc["size"].isin(SIZES), "Other or not reported"))
    ddt = dd.assign(size=dd["size"].where(dd["size"].isin(SIZES), "Other or not reported"))
    lpt = lp.drop(columns=["size"]).merge(ddt[["size"]], left_on="dispute", right_index=True)
    tdims = ["cat", "state", "size"]
    for r in range(len(tdims) + 1):
        for allset in itertools.combinations(tdims, r):
            frame = ddt if "cat" in allset else dct
            keys = [k for k in tdims if k not in allset]
            grp = frame.groupby(keys, observed=True) if keys else [((), frame)]
            lgrp = dict(iter(lpt.groupby(keys, observed=True))) if keys else {(): lpt}
            for kv, x in grp:
                kv = kv if isinstance(kv, tuple) else (kv,)
                key = dict(zip(keys, kv))
                kk = "|".join(str(key.get(k, "*")) for k in tdims)
                n = len(x)
                if n < MIN_CELL:
                    tool[kk] = {"n": n}
                    continue
                cont = x[~x["dflt"]]
                lx = lgrp.get(kv) if keys else lgrp[()]
                lxp = lx[lx["outcome"] == PROV] if lx is not None else None
                lxh = lx[lx["outcome"] == PLAN] if lx is not None else None
                tool[kk] = {"n": n, "p": int(x["prov"].sum()), "ci": wilson(int(x["prov"].sum()), n), "df": pct(x["dflt"].sum(), n),
                            "cn": len(cont), "cp": pct(cont["prov"].sum(), len(cont)) if len(cont) >= MIN_CELL else None,
                            "qp": round(float(lxp.prev_pct.median() * 100)) if lxp is not None and len(lxp) >= MIN_CELL else None, "qpn": 0 if lxp is None else len(lxp),
                            "qh": round(float(lxh.prev_pct.median() * 100)) if lxh is not None and len(lxh) >= MIN_CELL else None, "qhn": 0 if lxh is None else len(lxh),
                            "dm": float(x["days"].median()), "w30": pct((x["days"] <= 30).sum(), n)}
    # lineage: real rows from the PUF and CMS Table 14
    ex = d[(d["dispute_type"] == "Batched") & (d["items"].between(4, 5)) & (d["file"] == "Emergency and non-emergency") & (d["quarter"] == "2025 Q4") & d["prov"] & ~d["dflt"]]
    rows = li[li["dispute"].isin(ex.index)]
    st = rows.groupby("dispute").agg(n=("cat_full", "nunique"), unm=("cat_full", lambda s: (s == "Codes outside CMS's specialty ranges").sum()), na=("prev_pct", lambda s: s.isna().sum()), mx=("prev_pct", "max"), mn=("prev_pct", "min"))
    ed = set(rows.loc[rows["cat_full"] == "Emergency Department Services", "dispute"])
    pick = st[(st.n >= 3) & (st.unm == 0) & (st.na == 0) & (st.mn >= 1.5) & (st.mx <= 7) & st.index.isin(ed)].index.sort_values()[0]  # a typical example: every ratio 1.5x-7x the QPA
    sample = li[li["dispute"] == pick].sort_values("dli")
    fmtp = lambda v: "n/a" if pd.isna(v) else f"{v * 100:.0f}%"
    oc = {PROV: "Provider side", PLAN: "Plan", "Split Decision": "Split"}
    lineage = {
        "puf": {"name": "Federal IDR PUF: every determined line item (emergency, non-emergency and air ambulance tabs)", "file": "federal-idr-puf-2025-q3.zip + -q4.zip", "url": MAN["federal-idr-puf-2025-q4.zip"]["url"],
                "access_date": MAN["federal-idr-puf-2025-q4.zip"]["access_date"],
                "sample": [{"dispute": r.dispute, "dli": r.dli, "code": r.code, "state": str(r.state), "outcome": oc.get(r.outcome, str(r.outcome)), "prev": fmtp(r.prev_pct)} for r in sample.itertuples()]},
        "t14": {"name": "CMS supplemental Table 14: service types by CPT range", "file": "federal-idr-supplemental-tables-2025-q4.xlsx", "url": MAN["federal-idr-supplemental-tables-2025-q4.xlsx"]["url"],
                "access_date": MAN["federal-idr-supplemental-tables-2025-q4.xlsx"]["access_date"],
                "sample": [{"range": s["range"], "specialty": SHORT.get(s["specialty"], s["specialty"])} for s in S["q4"]["table14"]
                           if s["specialty"] in set(sample["cat_full"]) or s["specialty"] in keep_cats[:4]][:6]},
        "joined": [{"dli": r.dli, "code": r.code, "cat": SHORT.get(r.cat_full, r.cat_full), "outcome": oc.get(r.outcome, str(r.outcome)), "prev": fmtp(r.prev_pct)} for r in sample.itertuples()],
        "dispute": pick,
    }
    return {"cube": cube, "tool": tool, "cats": cats, "states": states, "sizes": SIZES + ["Other or not reported"], "quarters": ["2025 Q3", "2025 Q4"],
            "qpa_bins": [b for b in QPA_BINS[:-1]], "day_bins": [b for b in DAY_BINS[:-1]], "lineage": lineage}


if __name__ == "__main__":
    main()
