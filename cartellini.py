"""
CARTELLINI: giocate vere con notifica e ¼ di stake.

REGOLA "MAX 2 PER GIOCATORE" (Leonardo, 26/12/2026; regolamento Snai pag. 432): sull'Under/Over Snai e Sisal hanno solo questo
mercato, dove il rosso vale 1 e il doppio giallo + rosso 2 (nel conteggio normale 2 e 3): ogni rosso toglie un punto.
Il prezzo giusto lo prendiamo da Pinnacle (conteggio normale), quindi su Snai e Sisal l'Under vale un po' di più e l'Over un po' di meno.

Metodo (backtest 26/12/2026, 1.454 partite del 2026, contando i rossi come fa Snai): nelle ultime 24 ore, per ogni partita,
la quota tra 1,60 e 3,00 col vantaggio più alto, almeno l'8% sopra quella giusta di Pinnacle.
- DA GIOCARE: Under su Snai/Sisal, Over e Under sugli altri. 80 giocate, 54% vinte, +39% prudente [+13; +67], +15% gen-set, +47% ott-dic.
- IN TEST, senza notifica: Over su Snai/Sisal, col prezzo di Pinnacle corretto per i rossi (35 giocate, +9% [-32; +49]);
  quote tra 3 e 5 (171 giocate, +18% [-7; +45], calo massimo 15 stake).
Per gli Under il prezzo di Pinnacle NON si corregge: il vantaggio dei rossi resta come margine in più (correggendolo entrano
giocate peggiori: 202 giocate, +7%).
I nostri attesi si mostrano ma non decidono: più pesano, peggiore è il risultato (Pinnacle da solo è il migliore).
"""
import json
import math
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests

PIN = "pinnacle+30"
FILE_REG = "storico/registro.json"
DISPERSIONE = {"cart": 16.8, "cart_casa": 22.9, "cart_ospite": 32.3}
ORE, VALORE_MIN, VALORE_MAX, DIFF_MIN = 24, 0.08, 0.40, 0.10
QUOTE = (1.60, 3.0)          # le giocate vere e proprie
QUOTE_ALTE = (3.0, 5.0)      # in test
STAKE = 0.25
MAX2 = ("snai.it", "sisal.it")   # sull'U/O cartellini hanno solo il mercato "max 2 per giocatore"
TENUTA = 0.96                    # punti "max 2" rispetto ai punti normali: i rossi tolgono in media il 4%
BETALAND = "betaland.it"          # conteggio normale (regolamento StarYes pag. 60), ma senza quote passate: solo in test
PROVE_BETALAND = []
PROVE_1X2 = []               # 1X2 cartellini in test, per la pagina
NUOVE = []                   # giocate nuove di questo giro: calcolatore_corner.py ne manda la notifica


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


def over_max2(po, linea, r):
    """Dalla probabilità Over di Pinnacle (conteggio normale) a quella del mercato "max 2 per giocatore"."""
    lo, hi = 0.05, 25.0
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if p_over(linea, m, r) < po else (lo, m)
    return p_over(linea, (lo + hi) / 2 * TENUTA, r)


def segna_quota(v, p, ora):
    """Quota di adesso dello stesso bookmaker: l'ultima vista prima dell'inizio fa da chiusura finché
    partite_future.py non legge quella esatta dallo storico (v["q_def"])."""
    if p.get("fid"):
        v["fid"] = p["fid"]
    q = (((p.get("cart" if v["mercato"].startswith("cart") else "corner") or {}).get(v["mercato"]) or {}).get(v["linea"]) or {}).get(v["lato"]) or {}
    if q.get(v["book"]):
        v.update(q_ch=q[v["book"]], q_ch_ora=ora.isoformat(timespec="minutes"))


class Media:
    """Media che pesa di più le partite recenti."""
    def __init__(self, decad):
        self.d, self.s, self.p = decad, 0.0, 0.0

    def add(self, x):
        self.s, self.p = self.s * self.d + x, self.p * self.d + 1

    def rapp(self, prudenza=25):
        return (self.s + prudenza) / (self.p + prudenza)


def variabili(mia, altra, p_mia, p_altra):
    """Forza cartellini delle due squadre, equilibrio della partita e quanto la squadra è favorita."""
    return [1.0, math.log(mia) - 0.7, math.log(altra) - 0.7, 0.3 - abs(p_mia - p_altra), p_mia - 0.38, (p_mia - 0.38) ** 2]


def poisson(X, y, freno=5.0):
    b = np.zeros(X.shape[1])
    b[0] = np.log(y.mean())
    pen = freno * np.diag([0.0] + [1.0] * (X.shape[1] - 1))
    for _ in range(15):
        m = np.exp(np.clip(X @ b, -3, 4))
        b = b + np.linalg.solve(X.T @ (X * m[:, None]) + pen, X.T @ (y - m) - pen @ b)
    return b


class Attesi:
    """Cartellini attesi per squadra, imparati da tutte le partite già giocate (l'arbitro si sa troppo tardi)."""
    def __init__(self, partite):
        d = 0.5 ** (1 / 20)
        self.leghe, righe, y = {}, {"c": [], "t": []}, {"c": [], "t": []}
        par = partite.dropna(subset=["punti_cart_c", "punti_cart_t"]).sort_values("data", kind="stable")
        self.camp = sorted(par.campionato.unique())
        nuova = lambda: {"att": Media(d), "dif": Media(d)}
        for r in par.itertuples(index=False):
            l = self.leghe.setdefault(r.campionato, {"c": Media(d ** 0.1), "t": Media(d ** 0.1), "sq": {}, "n": 0})
            c, t = l["sq"].setdefault(r.casa, nuova()), l["sq"].setdefault(r.trasferta, nuova())
            if l["n"] >= 50:
                mc, mt = l["c"].s / l["c"].p, l["t"].s / l["t"].p
                ac, at = mc * c["att"].rapp() * t["dif"].rapp(), mt * t["att"].rapp() * c["dif"].rapp()
                p1, p2 = self.prob(r.quota_1, r.quota_x, r.quota_2)
                fisse = [float(r.campionato == k) for k in self.camp]
                righe["c"].append(variabili(ac, at, p1, p2) + fisse); y["c"].append(r.punti_cart_c)
                righe["t"].append(variabili(at, ac, p2, p1) + fisse); y["t"].append(r.punti_cart_t)
                c["att"].add(r.punti_cart_c / mc); t["dif"].add(r.punti_cart_c / mc)
                t["att"].add(r.punti_cart_t / mt); c["dif"].add(r.punti_cart_t / mt)
            l["c"].add(r.punti_cart_c); l["t"].add(r.punti_cart_t); l["n"] += 1
        self.b = {k: poisson(np.array(righe[k]), np.array(y[k], float)) for k in "ct"}

    @staticmethod
    def prob(q1, qx, q2):
        if not all(isinstance(q, (int, float)) and q > 1 for q in (q1, qx, q2)):
            return 0.38, 0.38
        t = 1 / q1 + 1 / qx + 1 / q2
        return 1 / q1 / t, 1 / q2 / t

    def partita(self, p):
        """{mercato: cartellini attesi} o None se manca una squadra."""
        l = self.leghe.get(p["campionato"])
        if not l or l["n"] < 50 or p["casa"] not in l["sq"] or p["trasferta"] not in l["sq"]:
            return None
        c, t = l["sq"][p["casa"]], l["sq"][p["trasferta"]]
        ac = l["c"].s / l["c"].p * c["att"].rapp() * t["dif"].rapp()
        at = l["t"].s / l["t"].p * t["att"].rapp() * c["dif"].rapp()
        p1, p2 = self.prob(p.get("q1"), p.get("qx"), p.get("q2"))
        fisse = [float(p["campionato"] == k) for k in self.camp]
        mc = math.exp(float(np.dot(variabili(ac, at, p1, p2) + fisse, self.b["c"])))
        mt = math.exp(float(np.dot(variabili(at, ac, p2, p1) + fisse, self.b["t"])))
        return {"cart": mc + mt, "cart_casa": mc, "cart_ospite": mt}


def per_pagina(att, media, cart):
    """Cartellini attesi da mostrare nella partita: i nostri, quelli di Pinnacle e la media del campionato.
    Controllo 25/12/2026 su 8.259 partite mai viste dal modello: attesi 4,43 contro 4,45 veri, Over giusti entro 1,5 punti."""
    pin = {m: mu for m, k in DISPERSIONE.items() if (mu := attesi_pinnacle((cart or {}).get(m) or {}, k))}
    if not att and not pin:
        return None
    con_r = lambda d: {m: [round(mu, 2), DISPERSIONE[m]] for m, mu in (d or {}).items()}
    return {"mod": con_r(att), "pin": con_r(pin), "media": round(media, 2) if media else None}


def d_accordo(attesi, merc, linea, lato, quota, book=""):
    """La quota è un vantaggio anche secondo i nostri attesi?"""
    if not attesi:
        return False
    po = p_over(float(linea), attesi[merc] * (TENUTA if book in MAX2 else 1), DISPERSIONE[merc])
    return quota * (po if lato == "over" else 1 - po) >= 1


def prob_ora(cart, merc, linea, lato, book=""):
    """Probabilità di Pinnacle adesso per una giocata già annotata, o None."""
    linee = (cart or {}).get(merc) or {}
    po = pinnacle(linee.get(linea) or {})
    if po is None:
        mu = attesi_pinnacle(linee, DISPERSIONE[merc])
        po = p_over(float(linea), mu, DISPERSIONE[merc]) if mu else None
    if po is not None and lato == "over" and book in MAX2:
        po = over_max2(po, float(linea), DISPERSIONE[merc])
    return None if po is None else po if lato == "over" else 1 - po


def migliore(cart, quote=QUOTE, over2=None, solo=None):
    """La giocata col vantaggio più alto della partita, o None. over2: False = senza gli Over "max 2" (da giocare),
    True = solo quelli (in test), None = tutte. Gli Over "max 2" usano il prezzo corretto per i rossi.
    solo: cerca soltanto su quel bookmaker; altrimenti Betaland resta fuori (è un metodo in test a parte)."""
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
            po2 = over_max2(po, L, r)
            for lato in ("over", "under"):
                for book, q in (lati.get(lato) or {}).items():
                    m2 = lato == "over" and book in MAX2
                    if book != solo if solo else book == BETALAND:
                        continue
                    if over2 is not None and m2 != over2:
                        continue
                    p = po2 if m2 else po if lato == "over" else 1 - po
                    if book == PIN or not 0.08 <= p <= 0.92 or not quote[0] <= q <= quote[1]:
                        continue
                    v = q * p - 1
                    if VALORE_MIN <= v <= VALORE_MAX and q - 1 / p >= DIFF_MIN and (scelta is None or v > scelta["valore"]):
                        scelta = {"mercato": merc, "linea": linea, "lato": lato, "book": book, "quota": q,
                                  "reale": round(1 / p, 3), "valore": round(v, 4), "fonti": "P" if diretta is not None else "PE"}
    return scelta


def pinnacle_1x2(lati):
    """Probabilità 1, X, 2 di Pinnacle senza margine (metodo della potenza), o None."""
    qq = {s: (lati.get(s) or {}).get(PIN) for s in ("1", "X", "2")}
    if not all(q and q > 1 for q in qq.values()):
        return None
    lo, hi = 0.5, 3.0
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if sum(q ** -m for q in qq.values()) > 1 else (lo, m)
    return {s: q ** -lo for s, q in qq.items()}


def annota_1x2(voci, prossime, ora):
    """1X2 cartellini (chi ne prende di più), in test senza notifica: stessa regola dei Cartellini, solo segni 1 e 2.
    Backtest contando i rossi come Snai: 37 giocate, +25% prudente [-13; +62]. Con soglie più basse o quote più alte perde."""
    for p in prossime:
        lati = ((p.get("cart") or {}).get("cart_1x2") or {}).get("0.0") or {}
        pin = pinnacle_1x2(lati)
        ini = datetime.fromisoformat(p["inizio"].replace("Z", "+00:00"))
        if not pin or ini <= ora:
            continue
        k = "|".join([p["campionato"], p["casa"], p["trasferta"], p["inizio"][:10]])
        if k not in voci and ini - ora <= timedelta(hours=ORE):
            scelte = [(q * pin[s] - 1, s, b, q) for s in ("1", "2") for b, q in (lati.get(s) or {}).items()
                      if b not in (PIN, BETALAND) and QUOTE[0] <= q <= QUOTE[1] and VALORE_MIN <= q * pin[s] - 1 <= VALORE_MAX]
            if scelte:
                val, s, b, q = max(scelte)
                voci[k] = {"campionato": p["campionato"], "casa": p["casa"], "trasferta": p["trasferta"], "inizio": p["inizio"],
                           "mercato": "cart_1x2", "linea": "0.0", "lato": s, "book": b, "quota": q, "reale": round(1 / pin[s], 3),
                           "valore": round(val, 4), "fonti": "P", "stake": STAKE, "visto": ora.isoformat(timespec="minutes"), "esito": None}
        v = voci.get(k)
        if v and v["esito"] is None:
            segna_quota(v, p, ora)
            v.update(pin_ch=round(1 / pin[v["lato"]], 3), clv=round(v["quota"] * pin[v["lato"]] - 1, 4))


def stessa(a, b):
    """È ancora la stessa giocata? Un segnale in test può essere sostituito da uno migliore della stessa partita."""
    return bool(a and b) and all(a.get(c) == b.get(c) for c in ("mercato", "linea", "lato"))


# ---------------------------------------------------------------------------
# RISULTATI LA SERA STESSA: football-data pubblica solo un paio di volte a settimana, quindi corner e cartellini si leggono
# prima da ESPN (pubblico, senza chiave). Controllo 26/12/2026 su 446 partite di dicembre: corner uguali nel 96% dei casi e,
# quando no, sempre UNO in piu' in una sola squadra; cartellini uguali nel 99%. Quando arriva football-data si ricontrolla.
# ESPN dice anche CHI prende i cartellini: in football-data un doppio giallo sono 2 gialli + 1 rosso, cioe' un punto di troppo.
# ---------------------------------------------------------------------------
ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer/"
LEGHE = {"Premier League": "eng.1", "Championship": "eng.2", "League One": "eng.3", "Scottish Premiership": "sco.1", "Serie A": "ita.1",
         "Serie B": "ita.2", "Bundesliga": "ger.1", "2. Bundesliga": "ger.2", "La Liga": "esp.1", "La Liga 2": "esp.2", "Ligue 1": "fra.1",
         "Ligue 2": "fra.2", "Eredivisie": "ned.1", "Primeira Liga": "por.1", "Jupiler League": "bel.1", "Super Lig": "tur.1"}
_LETTE = {}


def _espn(percorso, **params):
    k = percorso + str(params)
    if k not in _LETTE:
        try:
            r = requests.get(ESPN + percorso, params=params, timeout=15)
            r.raise_for_status()
            _LETTE[k] = r.json()
        except (requests.RequestException, ValueError) as e:
            print(f"  risultati veloci non letti ({percorso}): {type(e).__name__}")
            _LETTE[k] = {}
    return _LETTE[k]


def risultato_veloce(v):
    """Corner e, se affidabili, cartellini (gialli, rossi, doppi gialli per squadra) di una partita finita; None se non c'e'."""
    try:
        return _risultato_veloce(v)
    except Exception as e:          # mai bloccare i conteggi per colpa della seconda fonte
        print(f"  risultato veloce non letto ({v['casa']} - {v['trasferta']}): {type(e).__name__}: {e}")
        return None


def _risultato_veloce(v):
    from partite_future import somiglianza
    lega, ini = LEGHE.get(v["campionato"]), datetime.fromisoformat(v["inizio"].replace("Z", "+00:00"))
    if not lega:
        return None
    trovata = None
    for e in _espn(f"{lega}/scoreboard", dates=ini.astimezone(ZoneInfo("America/New_York")).strftime("%Y%m%d"), limit=200).get("events", []):
        sq = {c["homeAway"]: c for c in e["competitions"][0]["competitors"]}
        s = min(somiglianza(v["casa"], sq["home"]["team"]["displayName"]), somiglianza(v["trasferta"], sq["away"]["team"]["displayName"]))
        if s >= 0.5 and (trovata is None or s > trovata[0]):
            trovata = (s, e, sq)
    if not trovata or not trovata[1]["status"]["type"].get("completed"):
        return None
    _, e, sq = trovata
    corner = [next((int(float(x["displayValue"])) for x in sq[l].get("statistics", []) if x["name"] == "wonCorners"), None) for l in ("home", "away")]
    out = {"corner": corner if None not in corner and sum(corner) else None, "cart": None}
    scheda = _espn(f"{lega}/summary", event=e["id"])
    gialli = {str(t["team"]["id"]): next((int(float(x["displayValue"])) for x in t["statistics"] if x["name"] == "yellowCards"), None)
              for t in (scheda.get("boxscore") or {}).get("teams", [])}
    cart = []
    for l in ("home", "away"):
        chi = str(sq[l]["team"]["id"])
        ev = [("red" in x["type"]["type"], [p["athlete"]["displayName"] for p in x.get("participants", [])]) for x in scheda.get("keyEvents", [])
              if "card" in x["type"]["type"] and str((x.get("team") or {}).get("id")) == chi]
        amm = [n for rosso, nn in ev if not rosso for n in nn]
        y, r = sum(not rosso for rosso, _ in ev), sum(rosso for rosso, _ in ev)
        doppi = sum(n in amm for rosso, nn in ev if rosso for n in nn)
        if gialli.get(chi) is None or not y - doppi <= gialli[chi] <= y:       # eventi e scheda non d'accordo: si aspetta football-data
            break
        cart.append((y, r, doppi))
    if len(cart) == 2 and scheda.get("keyEvents"):
        out["cart"] = cart
    return out


def corner_veloci(v):
    """Tutti i risultati possibili dei corner: quello letto e, visto che ESPN a volte ne conta uno in piu', quelli con uno in meno."""
    r = risultato_veloce(v)
    if not r or not r["corner"]:
        return []
    c, t = r["corner"]
    return [(c, t)] + ([(c - 1, t)] if c else []) + ([(c, t - 1)] if t else [])


def punti_cartellini(v, r):
    """(punti casa, punti ospite, visti da football-data) secondo la regola del bookmaker, o None. r = riga di football-data o None.
    Giocatore: giallo 1, rosso 2, giallo + rosso 3; "max 2": giallo 1, rosso 1, giallo + rosso 2."""
    rosso = 1 if v["book"] in MAX2 else 2
    vel = (risultato_veloce(v) or {}).get("cart")
    if r is None:
        return (*(y + rosso * ro for y, ro, _ in vel), False) if vel else None
    out = []
    for i, l in enumerate("ct"):
        gi, ro = int(r[f"gialli_{l}"]), int(r[f"rossi_{l}"])
        if vel and vel[i][1] == ro and vel[i][0] <= gi <= vel[i][0] + vel[i][2]:
            gi = vel[i][0]                    # le due fonti sono d'accordo: si toglie il secondo giallo, contato due volte
        out.append(gi + rosso * ro)
    return (*out, True)


def gambe_staccate(reg):
    """Giocate delle doppie il cui segnale nel registro è stato sostituito: quota, Pinnacle e risultato si seguono a parte."""
    out = []
    for d in ("doppie", "doppie_test"):
        for x in reg.get(d, {}).values():
            for g in x["gambe"]:
                g.setdefault("book", x["book"])
                if g.get("tipo") == "cartellini" and not stessa(g, reg["cartellini"].get(g.get("ref"))):
                    out.append(g)
    return out


def annota_betaland(voci, prossime, ora):
    """Over e Under cartellini di Betaland, in test senza notifica: stessa regola dei Cartellini."""
    for p in prossime:
        ini = datetime.fromisoformat(p["inizio"].replace("Z", "+00:00"))
        if ini <= ora:
            continue
        k = "|".join([p["campionato"], p["casa"], p["trasferta"], p["inizio"][:10]])
        if k not in voci and ini - ora <= timedelta(hours=ORE):
            s = migliore(p.get("cart"), solo=BETALAND)
            if s:
                voci[k] = {"campionato": p["campionato"], "casa": p["casa"], "trasferta": p["trasferta"], "inizio": p["inizio"],
                           **s, "stake": STAKE, "visto": ora.isoformat(timespec="minutes"), "esito": None}
        v = voci.get(k)
        if v and v["esito"] is None:
            segna_quota(v, p, ora)
            q = prob_ora(p.get("cart"), v["mercato"], v["linea"], v["lato"], v["book"])
            if q:
                v.update(pin_ch=round(1 / q, 3), clv=round(v["quota"] * q - 1, 4))


def aggiorna(prossime, partite, ora):
    """Annota le giocate nuove, chiude quelle finite e restituisce l'elenco per la pagina."""
    reg = {}
    if os.path.exists(FILE_REG):
        with open(FILE_REG) as f:
            reg = json.load(f)
    voci, nuove = reg.setdefault("cartellini", {}), 0
    NUOVE.clear()
    modello = Attesi(partite) if prossime else None
    for p in prossime:
        ini = datetime.fromisoformat(p["inizio"].replace("Z", "+00:00"))
        k = "|".join([p["campionato"], p["casa"], p["trasferta"], p["inizio"][:10]])
        att = modello.partita(p) if modello else None
        lega = modello.leghe.get(p["campionato"]) if modello else None
        pagina = per_pagina(att, lega["c"].s / lega["c"].p + lega["t"].s / lega["t"].p if lega and lega["n"] >= 50 else None, p.get("cart"))
        if pagina:
            p["att_cart"] = pagina
        v = voci.get(k)
        if v and "alta" not in v:                  # annotata prima del 25/12 sera, senza divisione per quota
            v["alta"] = v["quota"] > QUOTE[1]
        if v and "accordo" not in v and att:
            v.update(accordo=d_accordo(att, v["mercato"], v["linea"], v["lato"], v["quota"], v["book"]), attesi=round(att[v["mercato"]], 2))
        futura = ini > ora
        if v and futura and v["esito"] is None:    # quota Pinnacle di adesso sulla stessa linea: l'ultima vale come chiusura (CLV)
            if v["lato"] == "over" and v["book"] in MAX2 and not v["alta"]:
                v["gruppo"] = "over2"              # annotata prima del 26/12 come da giocare: ora è in test
            segna_quota(v, p, ora)
            q = prob_ora(p.get("cart"), v["mercato"], v["linea"], v["lato"], v["book"])
            if q:
                v.update(pin_ch=round(1 / q, 3), clv=round(v["quota"] * q - 1, 4))
        # quelle senza stake sono di prima delle notifiche: se la quota c'è ancora si riannotano e si avvisa
        if (v and not v["alta"] and v.get("gruppo") != "over2" and "stake" in v) or not timedelta(0) < ini - ora <= timedelta(hours=ORE):
            continue
        s = migliore(p.get("cart"), over2=False)                      # da giocare
        if not s and not v:                                           # in test: Over "max 2", poi quote alte
            s = migliore(p.get("cart"), over2=True)
            if s:
                s["gruppo"] = "over2"
            else:
                s = migliore(p.get("cart"), QUOTE_ALTE)
        if s:
            s["alta"] = s["quota"] > QUOTE[1]
            if att:
                s.update(attesi=round(att[s["mercato"]], 2),
                         accordo=d_accordo(att, s["mercato"], s["linea"], s["lato"], s["quota"], s["book"]))
            voci[k] = {"campionato": p["campionato"], "casa": p["casa"], "trasferta": p["trasferta"], "inizio": p["inizio"],
                       **s, "stake": STAKE, "visto": ora.isoformat(timespec="minutes"), "esito": None}
            segna_quota(voci[k], p, ora)
            nuove += 1
            if not s["alta"] and "gruppo" not in s:
                NUOVE.append(dict(voci[k], livello="cartellini"))
    segni = reg.setdefault("cart_1x2", {})
    annota_1x2(segni, prossime, ora)
    beta = reg.setdefault("cart_betaland", {})
    annota_betaland(beta, prossime, ora)
    for v in voci.values():
        v.setdefault("stake", STAKE)
    staccate = gambe_staccate(reg)
    indice = {"|".join([p["campionato"], p["casa"], p["trasferta"], p["inizio"][:10]]): p for p in prossime}
    for g in staccate:
        p = indice.get("|".join([g["campionato"], g["casa"], g["trasferta"], g["inizio"][:10]]))
        q = prob_ora(p.get("cart"), g["mercato"], g["linea"], g["lato"], g["book"]) if p and datetime.fromisoformat(g["inizio"].replace("Z", "+00:00")) > ora else None
        if q:
            g["pin_ch"] = round(1 / q, 3)
    par = partite.dropna(subset=["punti_cart_c", "punti_cart_t"])
    giorno = pd.to_datetime(par["data"]).dt.date
    for v in [*voci.values(), *segni.values(), *beta.values(), *staccate]:
        ini = datetime.fromisoformat(v["inizio"].replace("Z", "+00:00"))
        if (v.get("esito") is not None and not v.get("provvisorio")) or ora - ini < timedelta(hours=3):
            continue
        g = ini.astimezone(ZoneInfo("Europe/Rome")).date()
        r = par[(par.campionato == v["campionato"]) & (par.casa == v["casa"]) & (par.trasferta == v["trasferta"])
                & (giorno >= g - timedelta(days=1)) & (giorno <= g + timedelta(days=1))]
        if v.get("provvisorio") and not len(r):
            if (ora - ini).days > 14:
                v.pop("provvisorio")
            continue
        punti = punti_cartellini(v, r.iloc[0] if len(r) else None)
        if punti:
            c, t, ufficiale = punti
            if v["mercato"] == "cart_1x2":
                vinta = v["lato"] == ("1" if c > t else "2" if t > c else "X")
            else:
                tot = {"cart": c + t, "cart_casa": c, "cart_ospite": t}[v["mercato"]]
                vinta = (tot > float(v["linea"])) == (v["lato"] == "over")
            v.update(esito="vinta" if vinta else "persa", cartellini=[c, t],
                     profitto=round(v.get("stake", 0) * (v["quota"] - 1), 3) if vinta else -v.get("stake", 0))
            v["provvisorio"] = True
            if ufficiale:
                v.pop("provvisorio")
        elif (ora - ini).days > 14:
            v.update(esito="non trovata", profitto=0)
    os.makedirs(os.path.dirname(FILE_REG), exist_ok=True)
    with open(FILE_REG, "w") as f:
        json.dump(reg, f, ensure_ascii=False, indent=0)
    PROVE_1X2[:] = segni.values()
    PROVE_BETALAND[:] = beta.values()
    n = sum(bool(p.get("cart")) for p in prossime)
    n12 = sum(pinnacle_1x2(((p.get("cart") or {}).get("cart_1x2") or {}).get("0.0") or {}) is not None for p in prossime)
    print(f"Cartellini: quote per {n} partite, {len(voci)} annotate ({nuove} nuove, {len(NUOVE)} da giocare); 1X2 cartellini: {n12} partite con Pinnacle, {len(segni)} in test; Betaland: {len(beta)} in test")
    return sorted(voci.values(), key=lambda v: v["inizio"], reverse=True)
