"""
Modello corner DETTAGLIATO (versione 2).

Per ogni partita stima separatamente i corner della squadra di casa e di quella ospite
usando SOLO informazioni disponibili prima del calcio d'inizio:
  1. corner fatti/concessi da ciascuna squadra (recenti pesano di più)
  2. tiri fatti/concessi (pressione offensiva: spiega i corner meglio dei corner stessi)
  3. chi è favorito (quote 1X2 pre-partita, senza margine)
  4. gol attesi (quota Over/Under 2.5 pre-partita)
  5. media corner del campionato in casa / fuori
Il peso di ogni fattore è stimato con una regressione di Poisson, ricalcolata ogni mese
usando solo le partite precedenti. Il totale segue una binomiale negativa.

Uso:
  python3 modello_corner.py        -> valida il modello e aggiorna dati/previsioni_storiche.csv
                                      (le vecchie previsioni corner vanno in previsioni_corner_v1.csv)
Poi:  python3 backtest.py

Richiede dati/partite.csv creato dalla versione aggiornata di scarica_dati.py (con le quote).
"""
import math
import os
import sys

import numpy as np
import pandas as pd

FILE_DATI = "dati/partite.csv"
FILE_PREV = "dati/previsioni_storiche.csv"
EMIVITA = 30          # partite dopo cui il peso si dimezza
PRUDENZA = 10         # partite "fittizie" alla media per le squadre con pochi dati
MIN_ALLENAMENTO = 1500
STAGIONI_VALIDAZIONE = ["2324", "2425", "2526", "2627"]


# ---------- strumenti ----------
def nb_logpmf(k, mu, r):
    p = r / (r + mu)
    return (math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1)
            + r * math.log(p) + k * math.log(1 - p))


def nb_prob_over(linea, mu, r):
    return max(0.0, 1 - sum(math.exp(nb_logpmf(k, mu, r)) for k in range(int(math.floor(linea)) + 1)))


def gol_attesi(p_over25):
    """Media di gol (Poisson) che dà quella probabilità di Over 2.5."""
    lo, hi = 0.3, 7.0
    for _ in range(50):
        m = (lo + hi) / 2
        p = 1 - math.exp(-m) * (1 + m + m * m / 2)
        lo, hi = (m, hi) if p < p_over25 else (lo, m)
    return (lo + hi) / 2


def poisson_glm(X, y, iterazioni=30):
    """Regressione di Poisson (log-link) con IRLS e una piccola penalità per stabilità."""
    beta = np.zeros(X.shape[1])
    beta[0] = math.log(max(y.mean(), 0.1))
    pen = np.eye(X.shape[1]) * 1.0
    pen[0, 0] = 0
    for _ in range(iterazioni):
        mu = np.exp(np.clip(X @ beta, -10, 10))
        z = X @ beta + (y - mu) / mu
        W = mu
        nuovo = np.linalg.solve(X.T @ (X * W[:, None]) + pen, X.T @ (W * z))
        if np.max(np.abs(nuovo - beta)) < 1e-7:
            beta = nuovo
            break
        beta = nuovo
    return beta


def dispersione(y, mu):
    eccesso = np.mean((y - mu) ** 2) - np.mean(mu)
    return 1000.0 if eccesso <= 0 else max(2.0, np.mean(mu ** 2) / eccesso)


class Media:
    def __init__(self, decad):
        self.d, self.s, self.w = decad, 0.0, 0.0

    def add(self, x):
        self.s, self.w = self.s * self.d + x, self.w * self.d + 1

    def rapp(self):
        return (self.s + PRUDENZA) / (self.w + PRUDENZA)


# ---------- costruzione delle caratteristiche (solo passato) ----------
def caratteristiche(p):
    decad = 0.5 ** (1 / EMIVITA)
    voci = ["cf", "ca", "tf", "ta"]          # corner fatti/concessi, tiri fatti/concessi
    righe = []
    stato = {}
    for r in p.itertuples(index=False):
        lg = stato.setdefault(r.campionato, {"n": 0, "m": {k: Media(decad ** 0.1) for k in
                                                          ("cc", "ct", "tc", "tt")}, "sq": {}})
        sq = lg["sq"]
        h = sq.setdefault(r.casa, {k: Media(decad) for k in voci})
        a = sq.setdefault(r.trasferta, {k: Media(decad) for k in voci})
        m = lg["m"]
        pronta = lg["n"] >= 40
        riga = {"i": r.idx}
        if pronta:
            mcc, mct = m["cc"].s / m["cc"].w, m["ct"].s / m["ct"].w
            mtc, mtt = m["tc"].s / m["tc"].w, m["tt"].s / m["tt"].w
            riga.update(lmc=math.log(mcc), lmt=math.log(mct),
                        h_cf=math.log(h["cf"].rapp()), h_ca=math.log(h["ca"].rapp()),
                        h_tf=math.log(h["tf"].rapp()), h_ta=math.log(h["ta"].rapp()),
                        a_cf=math.log(a["cf"].rapp()), a_ca=math.log(a["ca"].rapp()),
                        a_tf=math.log(a["tf"].rapp()), a_ta=math.log(a["ta"].rapp()))
        righe.append(riga)
        dati_ok = not any(pd.isna(v) for v in (r.corner_c, r.corner_t, r.tiri_c, r.tiri_t))
        if dati_ok:
            if pronta:
                h["cf"].add(r.corner_c / mcc); a["ca"].add(r.corner_c / mcc)
                a["cf"].add(r.corner_t / mct); h["ca"].add(r.corner_t / mct)
                h["tf"].add(r.tiri_c / mtc); a["ta"].add(r.tiri_c / mtc)
                a["tf"].add(r.tiri_t / mtt); h["ta"].add(r.tiri_t / mtt)
            m["cc"].add(r.corner_c); m["ct"].add(r.corner_t)
            m["tc"].add(r.tiri_c); m["tt"].add(r.tiri_t)
            lg["n"] += 1
    return pd.DataFrame(righe).set_index("i"), stato


def riga_futura(stato, campionato, casa, trasferta, p1, p2, lgol):
    """Caratteristiche di una partita FUTURA dallo stato finale (per segnali.py)."""
    lg = stato.get(campionato)
    if not lg or casa not in lg["sq"] or trasferta not in lg["sq"] or lg["n"] < 40:
        return None
    m, h, a = lg["m"], lg["sq"][casa], lg["sq"][trasferta]
    return pd.DataFrame([{
        "lmc": math.log(m["cc"].s / m["cc"].w), "lmt": math.log(m["ct"].s / m["ct"].w),
        "h_cf": math.log(h["cf"].rapp()), "h_ca": math.log(h["ca"].rapp()),
        "h_tf": math.log(h["tf"].rapp()), "h_ta": math.log(h["ta"].rapp()),
        "a_cf": math.log(a["cf"].rapp()), "a_ca": math.log(a["ca"].rapp()),
        "a_tf": math.log(a["tf"].rapp()), "a_ta": math.log(a["ta"].rapp()),
        "p1": p1, "p2": p2, "lgol": lgol}])


def prepara_futuro():
    """Allena il modello su TUTTI i dati e restituisce (stato, beta_casa, beta_ospite)."""
    p = pd.read_csv(FILE_DATI, parse_dates=["data"]).sort_values("data").reset_index(drop=True)
    p["idx"] = p.index
    car, stato = caratteristiche(p)
    df = p.join(car).join(quote_features(p)).dropna(subset=["lmc", "corner_c", "corner_t"])
    bc = poisson_glm(matrice(df, "c"), df.corner_c.values)
    bt = poisson_glm(matrice(df, "t"), df.corner_t.values)
    return stato, bc, bt


def quote_features(p):
    f = pd.DataFrame(index=p.index)
    inv = 1 / p[["quota_1", "quota_x", "quota_2"]]
    tot = inv.sum(axis=1)
    f["p1"], f["p2"] = inv.quota_1 / tot, inv.quota_2 / tot
    io, iu = 1 / p.quota_over25, 1 / p.quota_under25
    pov = io / (io + iu)
    f["lgol"] = [math.log(gol_attesi(x)) if pd.notna(x) else np.nan for x in pov]
    f["ha_quote"] = f[["p1", "p2", "lgol"]].notna().all(axis=1).astype(float)
    f["p1"] = f.p1.fillna(0.45); f["p2"] = f.p2.fillna(0.28); f["lgol"] = f.lgol.fillna(math.log(2.7))
    return f


def matrice(df, lato):
    """Caratteristiche per i corner della squadra di casa (lato='c') o ospite (lato='t')."""
    if lato == "c":
        cols = [df.lmc, df.h_cf, df.a_ca, df.h_tf, df.a_ta, df.p1 - df.p2, df.lgol]
    else:
        cols = [df.lmt, df.a_cf, df.h_ca, df.a_tf, df.h_ta, df.p2 - df.p1, df.lgol]
    return np.column_stack([np.ones(len(df))] + [np.asarray(c, float) for c in cols])


NOMI = ["costante", "media campionato", "corner fatti", "corner concessi avversario",
        "tiri fatti", "tiri concessi avversario", "favorito (p1-p2)", "gol attesi"]


def main():
    if not os.path.exists(FILE_DATI):
        sys.exit("Manca dati/partite.csv: lancia scarica_dati.py")
    p = pd.read_csv(FILE_DATI, parse_dates=["data"]).sort_values("data").reset_index(drop=True)
    p["stagione"] = p["stagione"].astype(str).str.zfill(4)
    if "quota_1" not in p:
        sys.exit("partite.csv non ha le quote: scarica la nuova versione di scarica_dati.py e rilancialo.")
    p["idx"] = p.index
    print(f"Partite: {len(p)} | con quote pre-partita: {p.quota_1.notna().mean():.0%}")

    car, _ = caratteristiche(p)
    df = p.join(car).join(quote_features(p))
    df["mese"] = df.data.dt.to_period("M")
    pronte = df.dropna(subset=["lmc", "corner_c", "corner_t"])

    mu_c = pd.Series(np.nan, index=df.index)
    mu_t = pd.Series(np.nan, index=df.index)
    beta_finale = None
    for mese in sorted(pronte.mese.unique()):
        train = pronte[pronte.mese < mese]
        test = pronte[pronte.mese == mese]
        if len(train) < MIN_ALLENAMENTO:
            continue
        bc = poisson_glm(matrice(train, "c"), train.corner_c.values)
        bt = poisson_glm(matrice(train, "t"), train.corner_t.values)
        mu_c[test.index] = np.exp(matrice(test, "c") @ bc)
        mu_t[test.index] = np.exp(matrice(test, "t") @ bt)
        beta_finale = (bc, bt)

    out = df[["data", "campionato", "stagione", "casa", "trasferta"]].copy()
    out["y"] = df.corner_c + df.corner_t
    out["mu_c"], out["mu_t"] = mu_c, mu_t
    out["mu"] = mu_c + mu_t
    # dispersione per campionato e stagione, stimata solo sulle stagioni precedenti
    out["r"] = np.nan
    for camp, g in out.groupby("campionato"):
        for s in sorted(g.stagione.unique()):
            prima = g[(g.stagione < s)].dropna(subset=["mu", "y"])
            if len(prima) > 200:
                out.loc[(out.campionato == camp) & (out.stagione == s), "r"] = dispersione(prima.y.values, prima.mu.values)
    out["statistica"] = "corner"

    # corner della singola squadra (per i mercati "corner squadra casa / ospite")
    squadre = []
    for stat, mu_col, y_col in (("corner_casa", "mu_c", "corner_c"), ("corner_ospite", "mu_t", "corner_t")):
        s_df = out[["data", "campionato", "stagione", "casa", "trasferta"]].copy()
        s_df["y"], s_df["mu"] = df[y_col], out[mu_col]
        s_df["r"] = np.nan
        for camp, g in s_df.groupby("campionato"):
            for st in sorted(g.stagione.unique()):
                prima = g[g.stagione < st].dropna(subset=["mu", "y"])
                if len(prima) > 200:
                    s_df.loc[(s_df.campionato == camp) & (s_df.stagione == st), "r"] = \
                        dispersione(prima.y.values, prima.mu.values)
        s_df["statistica"] = stat
        squadre.append(s_df)

    if beta_finale is not None:
        print("\nPeso dei fattori (ultimo mese; positivo = più corner):")
        print(pd.DataFrame({"casa": beta_finale[0], "ospite": beta_finale[1]}, index=NOMI).round(3).to_string())

    # confronto con il modello precedente
    val = out[out.stagione.isin(STAGIONI_VALIDAZIONE)].dropna(subset=["mu", "r", "y"])
    ll2 = np.mean([nb_logpmf(int(y), m, r) for y, m, r in zip(val.y, val.mu, val.r)])
    msg = f"\nLog-likelihood modello dettagliato: {ll2:.4f}"
    file_v1 = "dati/previsioni_corner_v1.csv" if os.path.exists("dati/previsioni_corner_v1.csv") else FILE_PREV
    if os.path.exists(file_v1):
        prev = pd.read_csv(file_v1)
        prev["data"] = pd.to_datetime(prev.data, format="mixed").dt.normalize()
        prev["stagione"] = prev["stagione"].astype(str).str.zfill(4)
        val = val.assign(data=pd.to_datetime(val.data).dt.normalize())
        v1 = prev[(prev.statistica == "corner")].merge(
            val[["data", "casa", "trasferta"]], on=["data", "casa", "trasferta"]).dropna(subset=["mu", "r", "y"])
        if len(v1):
            ll1 = np.mean([nb_logpmf(int(y), m, r) for y, m, r in zip(v1.y, v1.mu, v1.r)])
            msg += f" | modello precedente: {ll1:.4f} -> {'MEGLIO' if ll2 > ll1 else 'PEGGIO'} ({ll2 - ll1:+.4f})"
    print(msg)

    val = val.assign(p=[nb_prob_over(9.5, m, r) for m, r in zip(val.mu, val.r)], over=(val.y > 9.5).astype(int))
    val["fascia"] = pd.cut(val.p, [0, .3, .4, .5, .6, .7, 1])
    tab = val.groupby("fascia", observed=True).agg(partite=("over", "size"), prob_modello=("p", "mean"),
                                                   freq_reale=("over", "mean"))
    print("\nCalibrazione Over 9.5 (in %):")
    print((tab * [1, 100, 100]).round(1).to_string())

    # salva: sostituisce le previsioni corner nel file usato dal backtest
    out["data"] = pd.to_datetime(out.data).dt.strftime("%Y-%m-%d")
    for s_df in squadre:
        s_df["data"] = pd.to_datetime(s_df.data).dt.strftime("%Y-%m-%d")
    if os.path.exists(FILE_PREV):
        prev = pd.read_csv(FILE_PREV)
        if not os.path.exists("dati/previsioni_corner_v1.csv"):
            prev[prev.statistica == "corner"].to_csv("dati/previsioni_corner_v1.csv", index=False)
        prev = prev[~prev.statistica.isin(["corner", "corner_casa", "corner_ospite"])]
        out = pd.concat([prev, out] + squadre, ignore_index=True)
    else:
        out = pd.concat([out] + squadre, ignore_index=True)
    out.to_csv(FILE_PREV, index=False)
    print(f"\nPrevisioni corner aggiornate in {FILE_PREV}. Ora lancia:  python3 backtest.py")


if __name__ == "__main__":
    main()
