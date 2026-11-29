"""
ML correcteur pour les familles spécialisées (météo, crypto, actions): apprend sur les marchés RÉSOLUS puis AGIT.

Principe: chaque famille a un modèle déterministe (prévision météo, loi de prix...) qui donne p_raw. Une régression logistique
(un modèle par famille) apprend, sur les résolutions réelles, à recalibrer cette probabilité en regardant aussi le prix du marché
et quelques variables propres à la famille (horizon, volatilité, distance du seuil en écarts-types, ...):
    y ~ logit^-1( a*logit(p_raw) + b*logit(p_marché) + c . features + d )
Elle peut donc apprendre que le modèle est trop confiant (a < 1), qu'il faut davantage suivre le prix (b grand), ou qu'il
se trompe sur un type de tranche.

Quand le ML AGIT (tous les critères, sinon p_raw reste utilisé et le ML tourne seulement dans l'ombre):
  1. assez de données: >= MIN_ROWS marchés résolus répartis sur >= MIN_DATES dates d'échéance;
  2. validation hors échantillon par fenêtre extensible SUR LES DATES (aucune date à cheval entre apprentissage et test):
     Brier(ML) < Brier(p_raw) * (1 - MIN_REL_GAIN);
  3. coupe-circuit LIVE: sur les LIVE_WINDOW derniers marchés où les deux prédictions existaient (même en mode ombre), le ML ne
     doit pas être pire que p_raw (tolérance LIVE_TOL).
Quand il agit, la probabilité utilisée est mélangée en espace logit: z = z_raw + ACT_SHARE * (z_ml - z_raw). Elle passe ensuite par
les mêmes poids de famille, garde-fous, audit Gemini et sizing que d'habitude: le ML n'a aucun accès direct aux mises.

Limites connues (à lire avant d'interpréter les résultats):
 - Les tranches d'un même événement (11 tranches météo, plusieurs strikes crypto d'un même jour) sont corrélées: la validation
   est donc faite par date, mais 150 lignes ne valent pas 150 observations indépendantes. Les seuils par défaut sont prudents.
 - Le ML n'apprend que sur les marchés pour lesquels l'agent a pris un instantané: pas d'historique antérieur à son lancement.
 - Il corrige une probabilité, pas une erreur de parsing (mauvaise station, unité...): c'est le rôle du veto Gemini.
"""
import csv
import math
import os

import numpy as np

MIN_ROWS = int(os.environ.get("FAM_ML_MIN_ROWS", "150"))
MIN_DATES = int(os.environ.get("FAM_ML_MIN_DATES", "8"))
MIN_REL_GAIN = float(os.environ.get("FAM_ML_MIN_GAIN", "0.03"))
ACT_SHARE = float(os.environ.get("FAM_ML_SHARE", "0.75"))
LIVE_WINDOW = 40
LIVE_TOL = 1.02
N_FEATS = 8
COLS = ["kind", "mid", "date", "t_snap", "y", "p_raw", "p_mkt"] + [f"f{i}" for i in range(1, N_FEATS + 1)]
FEATURE_NAMES = {
    "weather": ["lead_days", "intraday", "sigma_c", "open_band", "dist_sigma", "abs_dist_sigma"],
    "crypto": ["ln_tau_h", "vol_ann", "has_iv", "is_between", "is_touch", "dist_sigma"],
    "equity": ["n_days", "sigma_d", "is_stock", "is_between", "dist_sigma"],
}


def _clip(p, lo=0.005, hi=0.995):
    return min(max(float(p), lo), hi)


def _logit(p):
    p = min(max(float(p), 1e-3), 1.0 - 1e-3)
    return math.log(p / (1.0 - p))


def _sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z))


def _strike(ws):
    if ws.get("strike") is not None:
        return float(ws["strike"])
    lo, hi = ws.get("lo"), ws.get("hi")
    if lo is not None and hi is not None:
        return (float(lo) + float(hi)) / 2.0
    return float(lo if lo is not None else hi) if (lo is not None or hi is not None) else None


def feats(kind, ws):
    """Variables propres à la famille, à partir de la spécification stockée avec l'instantané. None si incomplète."""
    try:
        if kind == "weather":
            unit, lo, hi = ws["unit"], ws.get("lo"), ws.get("hi")
            conv = (lambda x: (x - 32.0) / 1.8) if unit == "F" else (lambda x: float(x))
            if lo is not None and hi is not None:
                c = conv((lo + hi) / 2.0)
            elif lo is not None:
                c = conv(lo - 0.5)
            else:
                c = conv(hi + 0.5)
            sig = max(float(ws["sigma_c"]), 0.3)
            d = (c - float(ws["mu_c"])) / sig
            return [float(ws["lead"]), 1.0 if ws.get("intraday") else 0.0, sig, 1.0 if (lo is None or hi is None) else 0.0,
                    d, abs(d)]
        if kind == "crypto":
            S, tau, vol = float(ws["spot"]), float(ws["tau_h"]), float(ws["vol_ann"])
            K = _strike(ws)
            sig = max(vol * math.sqrt(tau / 8760.0), 1e-4)
            return [math.log(max(tau, 0.01)), vol, 1.0 if ws.get("iv_ann") else 0.0,
                    1.0 if ws.get("mode") == "between" else 0.0,
                    1.0 if str(ws.get("mode", "")).startswith("touch") else 0.0, math.log(K / S) / sig]
        if kind == "equity":
            S, n, sd = float(ws["spot"]), float(ws["n_days"]), float(ws["sigma_d"])
            K = _strike(ws)
            return [n, sd, 1.0 if ws.get("atype") == "stock" else 0.0, 1.0 if ws.get("mode") == "between" else 0.0,
                    math.log(K / S) / max(sd * math.sqrt(n), 1e-4)]
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None
    return None


def row_from_snapshot(kind, mid, snap, y):
    """Ligne d'apprentissage d'un marché résolu (premier instantané), ou None si des données manquent."""
    ws = snap.get("wspec")
    if not ws or kind not in FEATURE_NAMES:
        return None
    p_raw = snap.get(kind + "_raw", snap.get(kind))
    p_mkt = snap.get("p_mkt")
    f = feats(kind, ws)
    if p_raw is None or p_mkt is None or f is None or not all(math.isfinite(v) for v in f):
        return None
    row = {"kind": kind, "mid": str(mid), "date": ws.get("date", ""), "t_snap": snap.get("ts"), "y": int(y),
           "p_raw": round(float(p_raw), 5), "p_mkt": round(float(p_mkt), 5)}
    for i in range(N_FEATS):
        row[f"f{i + 1}"] = round(f[i], 6) if i < len(f) else 0.0
    return row


def append_rows(rows, path, dry=False):
    if dry or not rows:
        return
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in COLS})


def load_rows(path):
    import pandas as pd
    if not os.path.exists(path):
        return None
    df = pd.read_csv(path)
    return df.dropna(subset=["kind", "date", "y", "p_raw", "p_mkt"]) if len(df) else None


def _X(df, kind):
    k = len(FEATURE_NAMES[kind])
    z = np.column_stack([[_logit(p) for p in df["p_raw"]], [_logit(p) for p in df["p_mkt"]]]
                        + [df[f"f{i + 1}"].astype(float).values for i in range(k)])
    return z


def _new_model():
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.3, max_iter=500))


def _brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def fit(kind, df):
    """Apprend et valide le correcteur d'une famille. Retourne un dict (jamais d'exception):
    {'model', 'n', 'n_dates', 'b_raw', 'b_ml', 'b_mkt', 'oof_ok', 'reason'}."""
    out = {"model": None, "n": 0, "n_dates": 0, "b_raw": None, "b_ml": None, "b_mkt": None, "oof_ok": False, "reason": ""}
    if df is None:
        out["reason"] = "aucune donnée"
        return out
    d = df[df["kind"] == kind].copy()
    d = d[np.isfinite(d[[f"f{i + 1}" for i in range(len(FEATURE_NAMES[kind]))]].astype(float)).all(axis=1)]
    out["n"] = int(len(d))
    dates = sorted(d["date"].astype(str).unique())
    out["n_dates"] = len(dates)
    if len(d) < MIN_ROWS or len(dates) < MIN_DATES:
        out["reason"] = f"données insuffisantes ({len(d)}/{MIN_ROWS} lignes, {len(dates)}/{MIN_DATES} dates)"
        return out
    if d["y"].nunique() < 2:
        out["reason"] = "une seule issue observée"
        return out
    d["date"] = d["date"].astype(str)
    X, y = _X(d, kind), d["y"].astype(int).values
    # fenêtre extensible sur les dates: 5 blocs de dates, test sur les blocs 1..4
    chunks = np.array_split(np.array(dates), 5)
    pr, pm, pk, yy = [], [], [], []
    for i in range(1, 5):
        tr = d["date"].isin(set(np.concatenate(chunks[:i]))).values
        te = d["date"].isin(set(chunks[i])).values
        if tr.sum() < 60 or te.sum() < 20 or len(set(y[tr])) < 2:
            continue
        m = _new_model().fit(X[tr], y[tr])
        pr.append(np.clip(m.predict_proba(X[te])[:, 1], 0.005, 0.995))
        pm.append(d["p_raw"].values[te])
        pk.append(d["p_mkt"].values[te])
        yy.append(y[te])
    if not yy:
        out["reason"] = "validation impossible (blocs trop petits)"
        return out
    yy = np.concatenate(yy)
    out["b_ml"], out["b_raw"], out["b_mkt"] = (_brier(yy, np.concatenate(pr)), _brier(yy, np.concatenate(pm)),
                                                _brier(yy, np.concatenate(pk)))
    out["oof_ok"] = out["b_ml"] < out["b_raw"] * (1.0 - MIN_REL_GAIN)
    out["model"] = _new_model().fit(X, y)
    out["reason"] = "validé hors échantillon" if out["oof_ok"] else "ML pas meilleur que le modèle brut hors échantillon"
    return out


def live_ok(state, kind):
    """Coupe-circuit: le ML ne doit pas être pire que p_raw sur les LIVE_WINDOW derniers marchés comparés en direct."""
    pairs = state.get("fam_live", {}).get(kind, [])[-LIVE_WINDOW:]
    if len(pairs) < LIVE_WINDOW:
        return True
    return float(np.mean([p[1] for p in pairs])) <= float(np.mean([p[0] for p in pairs])) * LIVE_TOL


def fit_all(path, state):
    """Entraîne les trois familles; ajoute 'active' (agit réellement) à chaque résultat."""
    df = load_rows(path)
    res = {}
    for kind in FEATURE_NAMES:
        r = fit(kind, df)
        r["live_ok"] = live_ok(state, kind)
        r["active"] = bool(r["model"] is not None and r["oof_ok"] and r["live_ok"])
        if r["oof_ok"] and not r["live_ok"]:
            r["reason"] = "coupe-circuit live: ML pire que le modèle brut sur les derniers marchés"
        res[kind] = r
    return res


def predict(fit_res, kind, ws, p_raw, p_mkt):
    """Probabilité corrigée (calculée même en mode ombre), ou None sans modèle / variables."""
    if not fit_res or fit_res.get("model") is None:
        return None
    f = feats(kind, ws)
    if f is None:
        return None
    X = np.array([[_logit(p_raw), _logit(p_mkt)] + f], float)
    if not np.isfinite(X).all():
        return None
    return _clip(fit_res["model"].predict_proba(X)[0, 1])


def act_prob(p_raw, p_ml, active, share=None):
    """Probabilité utilisée: p_raw tant que le ML n'est pas actif, sinon mélange logit z_raw + share*(z_ml - z_raw)."""
    if not active or p_ml is None:
        return p_raw
    share = ACT_SHARE if share is None else share
    return _clip(_sigmoid(_logit(p_raw) + share * (_logit(p_ml) - _logit(p_raw))))


def summary(fits):
    """Résumé JSON-compatible pour l'état et le rapport."""
    return {k: {"n": r["n"], "n_dates": r["n_dates"], "active": r["active"], "reason": r["reason"],
                "b_raw": None if r["b_raw"] is None else round(r["b_raw"], 4),
                "b_ml": None if r["b_ml"] is None else round(r["b_ml"], 4),
                "b_mkt": None if r["b_mkt"] is None else round(r["b_mkt"], 4)} for k, r in fits.items()}


# ---------- tests internes (sans réseau): python family_ml.py ----------
def selftest():
    import tempfile
    rng = np.random.default_rng(11)
    ws = {"unit": "C", "lo": 12, "hi": 12, "mu_c": 10.5, "sigma_c": 1.5, "lead": 1, "intraday": False}
    f = feats("weather", ws)
    assert len(f) == 6 and abs(f[4] - 1.0) < 1e-9 and f[3] == 0.0                              # (12-10.5)/1.5 = 1
    assert feats("weather", {**ws, "unit": "F", "lo": 54, "hi": 55})[4] < 1.5                    # °F converti
    assert feats("weather", {**ws, "hi": None})[3] == 1.0 and feats("weather", {"unit": "C"}) is None
    fc = feats("crypto", {"spot": 90000, "tau_h": 24, "vol_ann": 0.5, "mode": "above", "lo": 95000, "iv_ann": 0.5})
    assert len(fc) == 6 and fc[5] > 0 and fc[2] == 1.0 and fc[3] == 0.0
    fe = feats("equity", {"spot": 6000, "n_days": 1.0, "sigma_d": 0.01, "mode": "between", "lo": 5900, "hi": 6000, "atype": "index"})
    assert len(fe) == 5 and fe[3] == 1.0 and fe[2] == 0.0

    # données synthétiques: le modèle brut est trop confiant, le vrai signal = 0.4*z_raw + 0.5*z_mkt
    rows = []
    for i in range(480):
        zr, zm = rng.normal(0, 2.0), rng.normal(0, 1.5)
        y = int(rng.random() < _sigmoid(0.4 * zr + 0.5 * zm))
        w = {**ws, "mu_c": 10.0 + rng.normal(0, 1), "lo": 11 + int(rng.integers(0, 3)), "hi": 11 + int(rng.integers(0, 3)) + 1}
        snap = {"wspec": {**w, "date": f"2026-10-{1 + i // 24:02d}"}, "ts": 1.0 * i, "p_mkt": _sigmoid(zm), "weather": _sigmoid(zr)}
        r = row_from_snapshot("weather", f"m{i}", snap, y)
        assert r and r["p_raw"] == round(_sigmoid(zr), 5)
        rows.append(r)
    assert row_from_snapshot("weather", "x", {"wspec": None, "p_mkt": 0.5, "weather": 0.5}, 1) is None
    assert row_from_snapshot("weather", "x", {"wspec": {"unit": "C"}, "p_mkt": 0.5, "weather": 0.5}, 1) is None
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "sub", "train_fam.csv")
        append_rows(rows[:240], path)
        append_rows(rows[240:], path)
        append_rows(rows, path, dry=True)                                                      # dry-run: n'écrit rien
        df = load_rows(path)
        assert len(df) == 480 and list(df.columns) == COLS
        small = fit("weather", df.iloc[:60])
        assert small["model"] is None and "insuffisantes" in small["reason"]
        assert fit("crypto", df)["model"] is None                                              # aucune ligne crypto
        r = fit("weather", df)
        assert r["model"] is not None and r["n"] == 480 and r["n_dates"] == 20
        assert r["b_ml"] < r["b_raw"] and r["oof_ok"], r                                      # le ML corrige la sur-confiance
        res = fit_all(path, {})
        assert res["weather"]["active"] and not res["crypto"]["active"] and not res["equity"]["active"]
        assert summary(res)["weather"]["active"] is True
        p_ml = predict(res["weather"], "weather", rows[0] and {**ws, "mu_c": 10.0}, 0.99, 0.5)
        assert p_ml is not None and p_ml < 0.99                                                 # ramène la confiance excessive
        assert predict(None, "weather", ws, 0.5, 0.5) is None and predict(res["weather"], "weather", {"unit": "C"}, 0.5, 0.5) is None
        # un modèle brut déjà calibré: le ML ne doit pas s'activer
        rows_n = [dict(r_, y=int(rng.random() < r_["p_raw"])) for r_ in rows]                           # modèle brut déjà calibré
        pn = os.path.join(td, "noise.csv")
        append_rows(rows_n, pn)
        assert not fit("weather", load_rows(pn))["oof_ok"]

    # agir: seulement si actif, mélange logit
    assert act_prob(0.9, 0.5, False) == 0.9 and act_prob(0.9, None, True) == 0.9
    a = act_prob(0.9, 0.5, True, share=1.0)
    assert abs(a - 0.5) < 1e-6
    assert 0.5 < act_prob(0.9, 0.5, True, share=0.5) < 0.9

    # coupe-circuit live
    st = {"fam_live": {"weather": [[0.20, 0.10, 0.2]] * LIVE_WINDOW}}
    assert live_ok(st, "weather")                                                              # ML meilleur
    st = {"fam_live": {"weather": [[0.10, 0.20, 0.2]] * LIVE_WINDOW}}
    assert not live_ok(st, "weather") and live_ok(st, "crypto")
    assert live_ok({"fam_live": {"weather": [[0.10, 0.90, 0.2]] * (LIVE_WINDOW - 1)}}, "weather")   # pas assez de recul
    print("family_ml selftest OK")


if __name__ == "__main__":
    selftest()
