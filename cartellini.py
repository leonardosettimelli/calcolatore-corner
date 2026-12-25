"""
CARTELLINI (giallo 1, rosso 2): giocate in prova, annotate nei Conteggi senza notifica.

Metodo (backtest 25/12/2026, 1.454 partite del 2026): Snai e Goldbet aggiornano in ritardo rispetto a Pinnacle.
Nelle ultime 24 ore si prende, per ogni partita, la quota col vantaggio più alto: almeno l'8% sopra quella giusta
secondo Pinnacle e non oltre 5,00. Backtest: 463 giocate, 35% vinte, ROI +30% [+13; +47], CLV +15%.
Appena uscite le quote invece rendono molto meno, e i nostri attesi (squadre, arbitro) non battono Pinnacle.
"""
import json
import math
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

PIN = "pinnacle+30"
FILE_REG = "storico/registro.json"
DISPERSIONE = {"cart": 16.8, "cart_casa": 22.9, "cart_ospite": 32.3}
ORE, VALORE_MIN, VALORE_MAX, QUOTA_MAX, DIFF_MIN = 24, 0.08, 0.40, 5.0, 0.10


def p_over(L, mu, r):
    """Probabilità Over senza contare il rimborso delle linee intere (binomiale negativa)."""
    p = r / (r + mu)
    pmf = [math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1) + r * math.log(p) + k * math.log(1 - p))
           for k in range(int(math.floor(L)) + 1)]
    pari = pmf[-1] if L % 1 == 0 else 0
    return (1 - sum(pmf)) / (1 - pari)


def pinnacle(lati):
    o, u = (lati.get("over") or {}).get(PIN), (lati.get("under") or {}).get(PIN)
    return (1 / o) / (1 / o + 1 / u) if o and u and o > 1 and u > 1 else None


def attesi_pinnacle(linee, r):
    """Cartellini attesi secondo Pinnacle, dalla sua linea più vicina al 50%."""
    st = [(abs(p - 0.5), float(L), p) for L, lati in linee.items() if (p := pinnacle(lati)) is not None]
    if not st:
        return None
    _, L, p = min(st)
    lo, hi = 0.1, 20.0
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if p_over(L, m, r) < p else (lo, m)
    return (lo + hi) / 2


def migliore(cart):
    """La giocata col vantaggio più alto della partita, o None."""
    scelta = None
    for merc, linee in (cart or {}).items():
        if merc not in DISPERSIONE:
            continue
        r = DISPERSIONE[merc]
        mu = attesi_pinnacle(linee, r)
        if mu is None:
            continue
        for linea, lati in linee.items():
            L = float(linea)
            if L % 1 != 0.5:
                continue
            diretta = pinnacle(lati)
            po = diretta if diretta is not None else p_over(L, mu, r)
            for lato, p in (("over", po), ("under", 1 - po)):
                for book, q in (lati.get(lato) or {}).items():
                    if book == PIN or not 0.08 <= p <= 0.92 or not 1 < q <= QUOTA_MAX:
                        continue
                    v = q * p - 1
                    if VALORE_MIN <= v <= VALORE_MAX and q - 1 / p >= DIFF_MIN and (scelta is None or v > scelta["valore"]):
                        scelta = {"mercato": merc, "linea": linea, "lato": lato, "book": book, "quota": q,
                                  "reale": round(1 / p, 3), "valore": round(v, 4), "fonti": "P" if diretta is not None else "PE"}
    return scelta


def aggiorna(prossime, partite, ora):
    """Annota le giocate nuove, chiude quelle finite e restituisce l'elenco per la pagina."""
    reg = {}
    if os.path.exists(FILE_REG):
        with open(FILE_REG) as f:
            reg = json.load(f)
    voci, nuove = reg.setdefault("cartellini", {}), 0
    for p in prossime:
        ini = datetime.fromisoformat(p["inizio"].replace("Z", "+00:00"))
        k = "|".join([p["campionato"], p["casa"], p["trasferta"], p["inizio"][:10]])
        if k in voci or not timedelta(0) < ini - ora <= timedelta(hours=ORE):
            continue
        s = migliore(p.get("cart"))
        if s:
            voci[k] = {"campionato": p["campionato"], "casa": p["casa"], "trasferta": p["trasferta"], "inizio": p["inizio"],
                       **s, "visto": ora.isoformat(timespec="minutes"), "esito": None}
            nuove += 1
    par = partite.dropna(subset=["punti_cart_c", "punti_cart_t"])
    giorno = pd.to_datetime(par["data"]).dt.date
    for v in voci.values():
        ini = datetime.fromisoformat(v["inizio"].replace("Z", "+00:00"))
        if v["esito"] is not None or ora - ini < timedelta(hours=3):
            continue
        g = ini.astimezone(ZoneInfo("Europe/Rome")).date()
        r = par[(par.campionato == v["campionato"]) & (par.casa == v["casa"]) & (par.trasferta == v["trasferta"])
                & (giorno >= g - timedelta(days=1)) & (giorno <= g + timedelta(days=1))]
        if len(r):
            c, t = int(r.iloc[0].punti_cart_c), int(r.iloc[0].punti_cart_t)
            tot = {"cart": c + t, "cart_casa": c, "cart_ospite": t}[v["mercato"]]
            vinta = (tot > float(v["linea"])) == (v["lato"] == "over")
            v.update(esito="vinta" if vinta else "persa", cartellini=[c, t], profitto=round(v["quota"] - 1, 3) if vinta else -1)
        elif (ora - ini).days > 14:
            v.update(esito="non trovata", profitto=0)
    os.makedirs(os.path.dirname(FILE_REG), exist_ok=True)
    with open(FILE_REG, "w") as f:
        json.dump(reg, f, ensure_ascii=False, indent=0)
    n = sum(bool(p.get("cart")) for p in prossime)
    print(f"Cartellini in prova: quote per {n} partite, {len(voci)} giocate annotate ({nuove} nuove)")
    return sorted(voci.values(), key=lambda v: v["inizio"], reverse=True)
