import sys, os, math, random
sys.path.insert(0, "stubs"); sys.path.insert(0, ".")
os.environ["NICHE"] = "1"; os.environ["NICHE_LIST"] = "econ,baserate"
import polymarket_agent as a
import niche_markets as nm
from datetime import datetime, timezone
a.DRY_RUN = True
now = datetime.now(timezone.utc); ts = now.timestamp() + 5*86400

# 1. parsing
sp = nm.parse_niche_question("Will US CPI YoY be above 3.0% in October?", "", ts, now, ["econ"])
assert sp and sp["series"] == "CPIAUCSL" and sp["mode"] == "above" and sp["thr"] == 3.0, sp
sp2 = nm.parse_niche_question("Will the unemployment rate be below 4.5%?", "", ts, now, ["econ"])
assert sp2["series"] == "UNRATE" and sp2["mode"] == "below"
sp3 = nm.parse_niche_question("Will nonfarm payrolls be over 0.2 million?", "", ts, now, ["econ"])
assert sp3["series"] == "PAYEMS" and sp3["thr"] == 200.0
print("parse ok", sp3)

# 2. modèle FRED avec série synthétique
random.seed(1)
idx = [100.0]
for i in range(119): idx.append(idx[-1] * (1 + 0.0025 + random.gauss(0, 0.0007)))
fake = lambda s: [(f"2016-{i:03d}", v) for i, v in enumerate(idx)]
last_yoy = 100 * (idx[-1] / idx[-13] - 1)
r = nm.prob_econ({**sp, "thr": round(last_yoy, 1) - 1.0}, {}, None, 0, series_fn=fake)
assert r and r["p"] > 0.9, r
r2 = nm.prob_econ({**sp, "thr": round(last_yoy, 1) + 1.0}, {}, None, 0, series_fn=fake)
assert r2 and r2["p"] < 0.1, r2
print("econ prob ok", round(r["p"], 3), round(r2["p"], 3), "last_yoy", round(last_yoy, 2))

# 3. évaluation d'un snapshot niche (ne doit pas planter: pas d'icao) + unités + verdict
def snap(p_mkt, pn, unit):
    return {"ts": 1.0, "p_mkt": p_mkt, "niche_econ": pn, "gemini": None, "final": pn, "x": None,
            "wspec": {"kind": "niche", "niche": "econ", "unit": unit}}
st = {"eval": {}, "pending_eval": {f"m{i}": snap(0.5, 0.8, f"2026-{i:03d}") for i in range(45)}, "niche_units": {}}
for i in range(45):
    a.evaluate_snapshot(st, f"m{i}", "YES" if i % 5 else "NO")   # 80% YES: p=0.8 bat 0.5
assert len(st["niche_units"]["econ"]) == 45 and len(st["eval"]["niche_econ"]) == 45
assert "weather_events" not in st and "weather_cal" not in st
v = a.niche_verdict(st, "econ"); print("verdict", v)
assert v[0] == "CANDIDATE", v
w = a.niche_weights(st); assert 0 < w["niche_econ"] <= a.W_NICHE_MAX and w["niche_baserate"] == a.NICHE_EXPLORE_W, w
# niche perdante -> éliminée, poids 0
st2 = {"eval": {}, "pending_eval": {f"m{i}": snap(0.5, 0.2, f"d{i}") for i in range(45)}, "niche_units": {}}
for i in range(45): a.evaluate_snapshot(st2, f"m{i}", "YES" if i % 5 else "NO")
assert a.niche_verdict(st2, "econ")[0] == "ÉLIMINÉE" and a.niche_weights(st2)["niche_econ"] == 0.0
print("verdicts ok")

# 4. blend + audit_context + sizing
p = a.blend(0.5, {"niche_econ": 0.7, "gemini": None}, {"niche_econ": 0.15}); assert 0.5 < p < 0.7
mk = {"q": "Q", "desc": "", "p": 0.5, "spread": 0.02, "liq": 5000, "days_left": 3, "event": "e", "id": "1"}
ctx = a.audit_context({"positions": {}}, mk, ("YES", 0.52, 0.6, 0.08), 5.0, {"niche_econ": 0.7}, {"niche_econ": 0.15},
                      {**sp, "mu": 3.1, "sigma": 0.2})
assert ctx["family"] == "niche_econ" and ctx["niche"]["series"] == "CPIAUCSL" and "weather" not in ctx
mk2 = {**mk, "ask": 0.5, "bid": 0.48}
s1 = a.stake_for({"cash": 1000, "positions": {}}, mk2, ("YES", 0.40, 0.60, 0.2), 1000.0, pos_frac=0.01)
s2 = a.stake_for({"cash": 1000, "positions": {}}, mk2, ("YES", 0.40, 0.60, 0.2), 1000.0)
print("stake niche vs normal", s1, s2); assert 0 < s1 < s2
# 5. rapport
a.NICHE_LIST[:] = ["econ", "baserate"]
st["bankroll0"] = 1000.0; st.update({"cash": 1000.0, "closed": [], "positions": {}})
rep = a.build_report(st, 1000.0, {"stat": 0, "ml": 0, "gemini": 0})
assert "Niche econ: CANDIDATE" in rep.replace("**", ""), rep
print("report ok"); print("ALL OK")
