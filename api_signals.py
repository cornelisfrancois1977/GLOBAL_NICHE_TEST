"""api_signals.py — extensible live API signal providers for Polymarket bots.

Open to further additions: register any new provider in SIGNAL_PROVIDERS via
`register_provider(name, fn)` or by adding to SIGNAL_PROVIDERS.
Each provider takes `(http_get, mk, side, wspec, cache)` and returns a dict:
  {
    "metrics": dict,        # numeric/string telemetry for audit_context & ML
    "flags": list[str],     # warning/opportunity tags
    "stake_mult": float,    # 1.0 neutral, <1.0 caution, >1.0 supportive (bounded)
    "needs_audit": bool,    # True to request Gemini + ML review
  }
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Optional

SIGNAL_PROVIDERS: Dict[str, Callable[..., Optional[dict]]] = {}


def register_provider(name: str, fn: Callable[..., Optional[dict]]) -> None:
    """Register a new API signal provider (open for future additions)."""
    SIGNAL_PROVIDERS[name] = fn


def _safe_float(x: Any, default: Optional[float] = None) -> Optional[float]:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------------------
# 1. Polymarket CLOB Orderbook Microstructure
# ---------------------------------------------------------------------------
def provider_clob_book(http_get, mk: dict, side: str, wspec: Optional[dict], cache: dict) -> Optional[dict]:
    token = mk.get("yes_token")
    if not token:
        return None
    ck = f"book:{token}"
    if ck not in cache:
        try:
            cache[ck] = http_get("https://clob.polymarket.com/book", {"token_id": token}, retries=1, timeout=5)
        except Exception:
            cache[ck] = None
    book = cache[ck]
    if not isinstance(book, dict):
        return None
    bids = book.get("bids") or []
    asks = book.get("asks") or []
    mid = _safe_float(mk.get("p"), 0.5) or 0.5
    band = 0.04
    bid_usd = sum(
        (_safe_float(b.get("price"), 0.0) or 0.0) * (_safe_float(b.get("size"), 0.0) or 0.0)
        for b in bids[:15]
        if (_safe_float(b.get("price"), 0.0) or 0.0) >= mid - band
    )
    ask_usd = sum(
        (1.0 - (_safe_float(a.get("price"), 1.0) or 1.0)) * (_safe_float(a.get("size"), 0.0) or 0.0)
        for a in asks[:15]
        if (_safe_float(a.get("price"), 1.0) or 1.0) <= mid + band
    )
    tot = bid_usd + ask_usd
    imb = (bid_usd - ask_usd) / tot if tot > 1e-6 else 0.0
    best_bid = max((_safe_float(b.get("price"), 0.0) or 0.0 for b in bids), default=0.0)
    best_ask = min((_safe_float(a.get("price"), 1.0) or 1.0 for a in asks), default=1.0)
    eff_spread = max(0.0, best_ask - best_bid) if bids and asks else None

    flags = []
    mult = 1.0
    needs_audit = False
    if (side == "YES" and imb < -0.55 and tot >= 50.0) or (side == "NO" and imb > 0.55 and tot >= 50.0):
        flags.append("adverse_book_flow")
        mult = 0.65
        needs_audit = True
    elif tot < 25.0 and bids and asks:
        flags.append("thin_top_book")
        mult = 0.75
        needs_audit = True

    return {
        "metrics": {
            "book_imbalance": round(imb, 3),
            "top_depth_usd": round(tot, 1),
            "eff_spread": None if eff_spread is None else round(eff_spread, 4),
        },
        "flags": flags,
        "stake_mult": mult,
        "needs_audit": needs_audit,
    }


# ---------------------------------------------------------------------------
# 2. Crypto Perpetual Funding Rate (Binance Futures public API)
# ---------------------------------------------------------------------------
def provider_crypto_funding(http_get, mk: dict, side: str, wspec: Optional[dict], cache: dict) -> Optional[dict]:
    if not wspec or wspec.get("kind") != "crypto":
        return None
    asset = (wspec.get("asset") or "").upper()
    if asset not in ("BTC", "ETH", "SOL", "XRP", "DOGE"):
        return None
    ck = f"funding:{asset}"
    if ck not in cache:
        try:
            cache[ck] = http_get(
                "https://fapi.binance.com/fapi/v1/premiumIndex",
                {"symbol": f"{asset}USDT"},
                retries=1,
                timeout=5,
            )
        except Exception:
            cache[ck] = None
    d = cache[ck]
    if not isinstance(d, dict) or d.get("lastFundingRate") is None:
        return None
    fr = _safe_float(d.get("lastFundingRate"), 0.0) or 0.0
    mark = _safe_float(d.get("markPrice"))
    idx = _safe_float(d.get("indexPrice"))
    basis_bps = ((mark - idx) / idx * 10000.0) if (mark and idx and idx > 0) else None
    flags = []
    mult = 1.0
    needs_audit = False
    if abs(fr) >= 0.0005:
        flags.append("extreme_funding")
        mult = 0.80
        needs_audit = True
    return {
        "metrics": {
            "funding_rate_8h": round(fr, 6),
            "perp_basis_bps": None if basis_bps is None else round(basis_bps, 2),
        },
        "flags": flags,
        "stake_mult": mult,
        "needs_audit": needs_audit,
    }


# ---------------------------------------------------------------------------
# 3. Crypto Fear & Greed Index (alternative.me public API)
# ---------------------------------------------------------------------------
def provider_crypto_fng(http_get, mk: dict, side: str, wspec: Optional[dict], cache: dict) -> Optional[dict]:
    if not wspec or wspec.get("kind") != "crypto":
        return None
    ck = "crypto_fng"
    if ck not in cache:
        try:
            cache[ck] = http_get("https://api.alternative.me/fng/", {"limit": 1}, retries=1, timeout=5)
        except Exception:
            cache[ck] = None
    d = cache[ck]
    rows = (d or {}).get("data") if isinstance(d, dict) else None
    if not rows:
        return None
    val = _safe_float(rows[0].get("value"))
    cls = rows[0].get("value_classification")
    if val is None:
        return None
    flags = []
    if val <= 20 or val >= 80:
        flags.append(f"fng_{str(cls or '').lower().replace(' ', '_')}")
    return {
        "metrics": {"crypto_fng": int(val), "crypto_fng_label": cls},
        "flags": flags,
        "stake_mult": 1.0,
        "needs_audit": False,
    }


# ---------------------------------------------------------------------------
# 4. Macro Volatility Regime (Yahoo Finance ^VIX)
# ---------------------------------------------------------------------------
def provider_macro_vix(http_get, mk: dict, side: str, wspec: Optional[dict], cache: dict) -> Optional[dict]:
    kind = (wspec or {}).get("kind")
    if kind not in ("equity", "niche"):
        return None
    ck = "macro_vix"
    if ck not in cache:
        try:
            cache[ck] = http_get(
                "https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX",
                {"range": "5d", "interval": "1d"},
                retries=1,
                timeout=5,
            )
        except Exception:
            cache[ck] = None
    d = cache[ck]
    try:
        meta = d["chart"]["result"][0]["meta"]
        vix = _safe_float(meta.get("regularMarketPrice"))
    except Exception:
        vix = None
    if vix is None:
        return None
    flags = []
    mult = 1.0
    needs_audit = False
    if vix >= 25.0:
        flags.append("high_vix_regime")
        mult = 0.75
        needs_audit = True
    return {
        "metrics": {"vix": round(vix, 2)},
        "flags": flags,
        "stake_mult": mult,
        "needs_audit": needs_audit,
    }


# ---------------------------------------------------------------------------
# 5. Weather Ensemble Spread Check
# ---------------------------------------------------------------------------
def provider_weather_spread(http_get, mk: dict, side: str, wspec: Optional[dict], cache: dict) -> Optional[dict]:
    if not wspec or (wspec.get("kind") or "weather") != "weather":
        return None
    sp = _safe_float(wspec.get("spread_c"))
    if sp is None:
        return None
    flags = []
    mult = 1.0
    needs_audit = False
    if sp >= 2.5:
        flags.append("high_ens_spread")
        mult = 0.75
        needs_audit = True
    return {
        "metrics": {"ens_spread_c": round(sp, 2)},
        "flags": flags,
        "stake_mult": mult,
        "needs_audit": needs_audit,
    }


register_provider("clob_book", provider_clob_book)
register_provider("crypto_funding", provider_crypto_funding)
register_provider("crypto_fng", provider_crypto_fng)
register_provider("macro_vix", provider_macro_vix)
register_provider("weather_spread", provider_weather_spread)


def collect_signals(http_get, mk: dict, side: str, wspec: Optional[dict] = None, cache: Optional[dict] = None) -> dict:
    """Run all registered providers and aggregate metrics, flags, stake_mult, and needs_audit."""
    cache = cache if cache is not None else {}
    metrics: Dict[str, Any] = {}
    flags: list[str] = []
    mult = 1.0
    needs_audit = False
    for name, fn in SIGNAL_PROVIDERS.items():
        try:
            res = fn(http_get, mk, side, wspec, cache)
        except Exception:
            res = None
        if not res:
            continue
        metrics.update(res.get("metrics") or {})
        flags.extend(res.get("flags") or [])
        m = _safe_float(res.get("stake_mult"), 1.0) or 1.0
        mult = min(mult, max(0.35, min(1.25, m)))
        if res.get("needs_audit"):
            needs_audit = True
    return {
        "signals": metrics,
        "flags": sorted(set(flags)),
        "stake_mult": round(mult, 3),
        "needs_audit": needs_audit,
    }


def selftest() -> None:
    def fake_get(url, params=None, **kw):
        if "clob.polymarket.com/book" in url:
            return {
                "bids": [{"price": "0.49", "size": "20"}],
                "asks": [{"price": "0.51", "size": "400"}],
            }
        if "premiumIndex" in url:
            return {"lastFundingRate": "0.0008", "markPrice": "95100", "indexPrice": "95000"}
        if "alternative.me/fng" in url:
            return {"data": [{"value": "78", "value_classification": "Greed"}]}
        if "finance.yahoo.com" in url:
            return {"chart": {"result": [{"meta": {"regularMarketPrice": 28.5}}]}}
        return {}

    mk = {"yes_token": "tok1", "p": 0.50}
    c = {}
    out_c = collect_signals(fake_get, mk, "YES", {"kind": "crypto", "asset": "BTC"}, cache=c)
    assert "adverse_book_flow" in out_c["flags"]
    assert "extreme_funding" in out_c["flags"]
    assert out_c["needs_audit"] is True
    assert out_c["stake_mult"] <= 0.65
    assert out_c["signals"]["crypto_fng"] == 78

    out_e = collect_signals(fake_get, mk, "NO", {"kind": "equity", "asset": "SPX"}, cache=c)
    assert "high_vix_regime" in out_e["flags"]
    assert out_e["signals"]["vix"] == 28.5

    out_w = collect_signals(fake_get, mk, "NO", {"spread_c": 3.2}, cache=c)
    assert "high_ens_spread" in out_w["flags"]
    assert out_w["needs_audit"] is True

    register_provider("custom_test", lambda h, m, s, w, ca: {"metrics": {"custom": 1}, "flags": ["custom_ok"], "stake_mult": 1.0, "needs_audit": False})
    out_ext = collect_signals(fake_get, mk, "NO", None, cache=c)
    assert out_ext["signals"]["custom"] == 1 and "custom_ok" in out_ext["flags"]
    SIGNAL_PROVIDERS.pop("custom_test", None)
    print("api_signals selftest OK")


if __name__ == "__main__":
    selftest()
