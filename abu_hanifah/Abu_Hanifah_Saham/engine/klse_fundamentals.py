"""KLSE Screener fundamentals, QR profitability, and institutional holder parser."""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup
import requests

HEADERS_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"

FUND_KEYWORDS = (
    "EMPLOYEES PROVIDENT",
    "PERMODALAN NASIONAL",
    "AMANAH SAHAM",
    "KUMPULAN WANG PERSARAAN",
    "TABUNG HAJI",
    "URUSHARTA JAMAAH",
    "PUBLIC MUTUAL",
    "KENANGA",
    "MANULIFE",
    "AIA ",
    "AIA BERHAD",
    "PRINCIPAL ASSET",
    "GREAT EASTERN",
    "PRUDENTIAL",
    "EASTSPRING",
    "NOMURA",
    "NORGES BANK",
    "BLACKROCK",
    "VANGUARD",
    "ABRDN",
    "ABERDEEN",
    "AHAM ",
    "AFFIN HWANG",
    "MAYBANK ASSET",
    "PMB ",
    "KHAZANAH",
    "ASSET MANAGEMENT",
    "INVESTMENT MANAGEMENT",
    "UNIT TRUST",
)


def parse_num_unit(raw: str) -> float:
    """Parse human-formatted financial figures such as '2,632.5M' or '13.7B'."""
    m = re.search(r"([-+]?[0-9][0-9,]*(?:\.[0-9]+)?)\s*([KMBT])?", str(raw or "").upper())
    if not m:
        return 0.0
    val = float(m.group(1).replace(",", ""))
    mult = {"K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}.get(m.group(2) or "", 1.0)
    return val * mult


def fetch_klse_fundamentals(code: str, cookie: str = "") -> dict[str, Any]:
    """Fetch Market Cap, ROE, 3M Avg Vol, QR profitability, and institutional fund holders."""
    hdr = {"User-Agent": HEADERS_UA}
    if cookie:
        hdr["Cookie"] = cookie
    r = requests.get(f"https://www.klsescreener.com/v2/stocks/view/{code}", headers=hdr, timeout=15)
    soup = BeautifulSoup(r.text, "html.parser")

    stats: dict[str, str] = {}
    for tr in soup.select("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.select("th,td")]
        if len(cells) == 2 and cells[0] in ("Market Cap", "Average Volume (3M)", "ROE", "P/E", "EPS"):
            stats[cells[0]] = cells[1]

    funds: list[str] = []
    q_pl_m: list[float] = []
    latest_qr_date = ""
    for tbl in soup.select("table"):
        rows = [[c.get_text(" ", strip=True) for c in tr.select("th,td")] for tr in tbl.select("tr")]
        if not rows:
            continue
        hdr_txt = " ".join(rows[0])
        if "Name" in rows[0] and "Shares" in rows[0] and "Date Change" in rows[0]:
            for rw in rows[1:]:
                if len(rw) >= 5 and any(k in rw[4].upper() for k in FUND_KEYWORDS) and rw[4] not in funds:
                    funds.append(rw[4])
        elif "Revenue" in hdr_txt and "YoY%" in hdr_txt:
            for rw in rows[1:]:
                if len(rw) >= 12:
                    if not latest_qr_date and re.fullmatch(r"\d{4}-\d{2}-\d{2}", rw[8].strip()):
                        latest_qr_date = rw[8].strip()
                    q_pl_m.append(round(parse_num_unit(rw[4]) / 1e6, 2))
                    if len(q_pl_m) >= 4:
                        break

    try:
        roe_val = float(str(stats.get("ROE", "0")).replace(",", ""))
    except ValueError:
        roe_val = 0.0

    return {
        "mcap_m": round(parse_num_unit(stats.get("Market Cap", "0")) / 1e6, 1),
        "avg_vol": int(parse_num_unit(stats.get("Average Volume (3M)", "0"))),
        "roe_val": roe_val,
        "funds": funds,
        "q_pl_m": q_pl_m,
        "latest_qr_date": latest_qr_date,
    }
