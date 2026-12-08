"""The 2016 congressional races on PredictIt, scored against the official returns.

PredictIt listed 33 congressional markets in the 2016 cycle (Kiernan Nicholls's
public archive of its daily prices). Thirteen ask which party wins a Senate seat;
seventeen ask whether a House incumbent is re-elected. The price is the close on
Monday, November 7, 2016, the last full trading day before polls opened. A party
market's Democratic and Republican closes are normalised to sum to one (the
"Other" contract is ignored); an incumbent market's close is the incumbent
party's probability.

Dropped, by rule and before scoring: the two control-of-government markets (not
a race), California's Senate seat (a Democrat-against-Democrat race), the earlier
California party market, which closed in October, and Louisiana's Senate seat,
which was decided in a December runoff that the returns file does not include.

Outcomes come from the MIT Election Data and Science Lab's constituency returns,
compiled from the Clerk of the House: the candidate with the most votes, with a
candidate's votes on several party lines added together. An independent
who caucuses with Democrats would count as Democratic; none ran in these races.
The same returns are used to check FiveThirtyEight's 2018 outcomes
(:func:`check_2018`).
"""

from __future__ import annotations

import zipfile
from functools import lru_cache

import pandas as pd

from ..registry import require

PI_PATH = "2016/data/DailyMarketData.zip"
PRICE_DATE = pd.Timestamp("2016-11-07")

SENATE = {"AKSEN16": "AK", "COLSEN16": "CO", "FLSEN16": "FL", "ILSEN16": "IL", "INSEN16": "IN", "LASEN16": "LA",
          "MDSEN16": "MD", "NCSEN16": "NC", "NHSEN16": "NH", "NVSEN16": "NV", "OHSEN16": "OH", "PENNSEN16": "PA",
          "WISCSEN16": "WI"}
# Incumbent markets: symbol -> (state, district, incumbent's party, incumbent's surname as the returns spell it).
INCUMBENT = {
    "ASHFORD.NE2.2016": ("NE", 2, "D", "Ashford"), "BERA.CA07.2016": ("CA", 7, "D", "Bera"),
    "COFFMAN.CO6.2016": ("CO", 6, "R", "Coffman"), "COMSTOCK.VA10.2016": ("VA", 10, "R", "Comstock"),
    "CURBELO.FL26.2016": ("FL", 26, "R", "Curbelo"), "DENHAM.CA10.2016": ("CA", 10, "R", "Denham"),
    "DOLD.IL10.2016": ("IL", 10, "R", "Dold"), "GARRETT.NJ5.2016": ("NJ", 5, "R", "Garrett"),
    "HURD.TX23.2016": ("TX", 23, "R", "Hurd"), "ISSA.CA49.2016": ("CA", 49, "R", "Issa"),
    "KATKO.NY24.2016": ("NY", 24, "R", "Katko"), "KNIGHT.CA25.2016": ("CA", 25, "R", "Knight"),
    "LOVE.UT4.2016": ("UT", 4, "R", "Love"), "MICA.FL07.2016": ("FL", 7, "R", "Mica"),
    "POLIQUIN.ME2.2016": ("ME", 2, "R", "Poliquin"), "YOUNG.IA3.2016": ("IA", 3, "R", "Young"),
    "ZELDIN.NY1.2016": ("NY", 1, "R", "Zeldin"),
}
NOT_A_RACE = {"CONG.REPCTRL16": "control of government", "CONG.DEMCTRL16": "control of government",
              "LASEN16": "decided in a December runoff the returns do not include",
              "RUNOFF.CA.SEN16": "Democrat against Democrat", "CALSEN16": "closed in October"}


@lru_cache(maxsize=1)
def daily() -> pd.DataFrame:
    with zipfile.ZipFile(require("predictit2016", PI_PATH)) as z:
        with z.open("DailyMarketData.csv") as f:
            d = pd.read_csv(f, sep="|", encoding="utf-16")
    d.columns = [c.strip() for c in d.columns]
    d["Date"] = pd.to_datetime(d["Date"])
    return d


def _party(p: str) -> str:
    p = str(p).lower()
    return "D" if p.startswith("democrat") else "R" if p.startswith("republican") else "O"


@lru_cache(maxsize=1)
def returns() -> pd.DataFrame:
    """One row per general-election race 2016 and 2018: winner, winner's party and the two-party margin."""
    frames = []
    for path, office in (("1976-2018-house.csv", "house"), ("1976-2018-senate.csv", "senate")):
        r = pd.read_csv(require("medsl", path), low_memory=False, encoding="latin-1")
        r = r[r["year"].isin([2016, 2018]) & (r["stage"] == "gen") & (~r["special"].astype(bool))]
        r = r[r["candidate"].notna()]
        r["district"] = r["district"].astype(int) if office == "house" else 0
        r["pty"] = r["party"].map(_party)
        if "runoff" in r:
            # A House runoff, where there was one, decides the seat.
            r["runoff"] = r["runoff"].fillna(False).astype(bool)
            has_runoff = r.groupby(["year", "state_po", "district"])["runoff"].transform("any")
            r = r[~has_runoff | r["runoff"]]
        votes = r.groupby(["year", "state_po", "district", "candidate"]).agg(
            votes=("candidatevotes", "sum"),
            pty=("pty", lambda s: "D" if (s == "D").any() else "R" if (s == "R").any() else "O"))
        votes = votes.reset_index().sort_values("votes", ascending=False)
        win = votes.groupby(["year", "state_po", "district"]).head(1).set_index(["year", "state_po", "district"])
        dem = votes[votes["pty"] == "D"].groupby(["year", "state_po", "district"])["votes"].max()
        rep = votes[votes["pty"] == "R"].groupby(["year", "state_po", "district"])["votes"].max()
        out = win.rename(columns={"candidate": "winner", "pty": "winner_party"})[["winner", "winner_party"]]
        out["dem_share_2p"] = dem / (dem.add(rep, fill_value=0))
        out["office"] = office
        frames.append(out.reset_index())
    return pd.concat(frames, ignore_index=True)


def _result(year: int, state: str, district: int, office: str) -> pd.Series:
    r = returns()
    hit = r[(r["year"] == year) & (r["state_po"] == state) & (r["district"] == district) & (r["office"] == office)]
    if len(hit) == 0 and office == "house" and district == 1:
        # At-large seats are district 1 in FiveThirtyEight's codes and district 0 in the returns.
        hit = r[(r["year"] == year) & (r["state_po"] == state) & (r["district"] == 0) & (r["office"] == office)]
    if len(hit) != 1:
        raise KeyError(f"no unique {year} result for {state}-{district}")
    return hit.iloc[0]


def markets(price_date: pd.Timestamp = PRICE_DATE) -> pd.DataFrame:
    """Every 2016 PredictIt market with its race, its Democratic probability and why it is kept or not."""
    d = daily()
    eve = d[d["Date"] == price_date]
    rows = []
    for sym, g in eve.groupby("MarketSymbol"):
        row = {"symbol": sym, "drop": NOT_A_RACE.get(sym, "")}
        if sym in SENATE:
            state, dist, kind = SENATE[sym], 0, "party"
            c = g.set_index(g["ContractName"].str.split().str[0])["ClosePrice"]
            row["p_dem"] = float(c["Democratic"] / (c["Democratic"] + c["Republican"]))
            row["overround"] = float(c["Democratic"] + c["Republican"] - 1)
        elif sym in INCUMBENT:
            state, dist, party, _ = INCUMBENT[sym]
            kind = "incumbent"
            p_inc = float(g["ClosePrice"].iloc[0])
            row["p_dem"], row["overround"] = (p_inc if party == "D" else 1 - p_inc), float("nan")
        else:
            rows.append(row)
            continue
        res = _result(2016, state, dist, "senate" if kind == "party" else "house")
        row.update({"race": f"{state}-S" if kind == "party" else f"{state}-{dist}",
                    "kind": kind, "winner": res["winner"], "y_dem": int(res["winner_party"] == "D")})
        if sym in INCUMBENT:
            surname = INCUMBENT[sym][3]
            row["incumbent_won"] = int(surname.lower() in str(res["winner"]).lower())
        rows.append(row)
    return pd.DataFrame(rows)


@lru_cache(maxsize=4)
def races(price_date: pd.Timestamp = PRICE_DATE) -> pd.DataFrame:
    m = markets(price_date)
    r = m[m["drop"] == ""].copy()
    r["p_fav"] = r["p_dem"].where(r["p_dem"] >= 0.5, 1 - r["p_dem"])
    r["favored"] = r["p_dem"].ge(0.5).map({True: "D", False: "R"})
    r["fav_won"] = ((r["favored"] == "D") == (r["y_dem"] == 1)).astype(int)
    return r.reset_index(drop=True)


def check_2018() -> pd.DataFrame:
    """FiveThirtyEight's 2018 outcome for each scored PredictIt race, next to the official returns."""
    from . import midterms2018

    r = midterms2018.races()[["race", "y_dem"]].copy()
    out = []
    for race, y in r.itertuples(index=False):
        state, seat = race.split("-")
        dist = 0 if seat.startswith("S") else int(seat)
        if seat.startswith("S") and state in ("MN", "MS") and seat == "S2":
            continue  # the 2018 specials, which the returns file lists separately
        res = _result(2018, state, dist, "senate" if seat.startswith("S") else "house")
        party = res["winner_party"]
        if state in ("VT", "ME") and seat.startswith("S"):
            party = "D"  # Sanders and King caucus with Democrats, as FiveThirtyEight counts them
        out.append({"race": race, "y_dem_538": int(y), "y_dem_returns": int(party == "D")})
    return pd.DataFrame(out)
