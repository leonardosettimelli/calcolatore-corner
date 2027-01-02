"""
Passo 2 - Scarica le statistiche partita dei top 5 campionati da football-data.co.uk
e crea un unico file pronto per il modello dei mercati secondari.

Uso:   pip install pandas requests
       python scarica_dati.py

Output (nella cartella "dati/"):
  - partite.csv    -> una riga per partita con tutte le statistiche
  - copertura.csv  -> % di partite con ogni statistica, per campionato e stagione
"""
import io
import os
import time

import numpy as np
import pandas as pd
import requests

CAMPIONATI = {
    "E0": "Premier League",
    "SP1": "La Liga",
    "I1": "Serie A",
    "D1": "Bundesliga",
    "F1": "Ligue 1",
    # campionati extra (per la conferma su partite mai viste e più giocate)
    "E1": "Championship",
    "E2": "League One",
    "I2": "Serie B",
    "D2": "2. Bundesliga",
    "F2": "Ligue 2",
    "N1": "Eredivisie",
    "P1": "Primeira Liga",
    "B1": "Jupiler League",
    "SC0": "Scottish Premiership",
    "T1": "Super Lig",
    "SP2": "La Liga 2",
}
# codici stagione football-data: "2122" = 2021/22 ... "2627" = stagione in corso
STAGIONI = ["2122", "2223", "2324", "2425", "2526", "2627"]
URL = "https://www.football-data.co.uk/mmz4281/{stagione}/{div}.csv"

# colonne football-data -> nomi italiani
COLONNE = {
    "Div": "div", "Date": "data", "HomeTeam": "casa", "AwayTeam": "trasferta",
    "Referee": "arbitro",
    "HS": "tiri_c", "AS": "tiri_t",
    "HST": "tiri_porta_c", "AST": "tiri_porta_t",
    "HC": "corner_c", "AC": "corner_t",
    "HF": "falli_c", "AF": "falli_t",
    "HO": "fuorigioco_c", "AO": "fuorigioco_t",
    "HY": "gialli_c", "AY": "gialli_t",
    "HR": "rossi_c", "AR": "rossi_t",
}
# quote pre-partita (media dei bookmaker, altrimenti Bet365) per il modello corner dettagliato
QUOTE = {"quota_1": ["AvgH", "B365H"], "quota_x": ["AvgD", "B365D"], "quota_2": ["AvgA", "B365A"],
         "quota_over25": ["Avg>2.5", "B365>2.5"], "quota_under25": ["Avg<2.5", "B365<2.5"]}
STATISTICHE = ["tiri", "tiri_porta", "corner", "falli", "fuorigioco", "gialli", "rossi"]


def scarica(div: str, stagione: str) -> pd.DataFrame | None:
    url = URL.format(stagione=stagione, div=div)
    try:
        r = requests.get(url, timeout=30)
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"  ! {div} {stagione}: non scaricato ({e})")
        return None
    try:
        testo = r.content.decode("utf-8-sig")
    except UnicodeDecodeError:
        testo = r.content.decode("latin-1")
    df = pd.read_csv(io.StringIO(testo), on_bad_lines="skip")
    # toglie caratteri invisibili (BOM) e spazi dai nomi delle colonne
    df.columns = [str(c).replace("\ufeff", "").replace("ï»¿", "").strip() for c in df.columns]
    return df


def pulisci(df: pd.DataFrame, div: str, stagione: str) -> pd.DataFrame:
    df = df.dropna(how="all")
    df = df[df.get("HomeTeam").notna()] if "HomeTeam" in df else df.iloc[0:0]
    out = pd.DataFrame({nuovo: df[vecchio] if vecchio in df else pd.NA
                        for vecchio, nuovo in COLONNE.items()})
    out["div"] = div  # preso dal nome del file, non dalla colonna
    for nuovo, fonti in QUOTE.items():
        valori = pd.Series(np.nan, index=df.index)
        for f in fonti:
            if f in df:
                valori = valori.fillna(pd.to_numeric(df[f], errors="coerce"))
        out[nuovo] = valori.values
    out["stagione"] = stagione
    out["campionato"] = out["div"].map(CAMPIONATI)
    out["data"] = pd.to_datetime(out["data"], dayfirst=True, errors="coerce")
    for s in STATISTICHE:
        for lato in ("c", "t"):
            out[f"{s}_{lato}"] = pd.to_numeric(out[f"{s}_{lato}"], errors="coerce")
        out[f"{s}_tot"] = out[f"{s}_c"] + out[f"{s}_t"]

    # Punti cartellini (regola Betaland da confermare): giallo 1, rosso 2,
    # doppio giallo + rosso = 3.
    # Nei dati europei il doppio giallo è registrato come 1 giallo + 1 rosso -> 1+2 = 3 (corretto).
    # In Inghilterra il primo giallo NON è registrato -> risulta 2 invece di 3
    # (piccola sottostima: le espulsioni sono rare).
    for lato in ("c", "t"):
        out[f"punti_cart_{lato}"] = out[f"gialli_{lato}"] + 2 * out[f"rossi_{lato}"]
    out["punti_cart_tot"] = out["punti_cart_c"] + out["punti_cart_t"]
    return out


def copertura(partite: pd.DataFrame) -> pd.DataFrame:
    campi = [f"{s}_tot" for s in STATISTICHE] + ["arbitro"]
    tab = (partite.groupby(["campionato", "stagione"])[campi]
           .apply(lambda g: g.notna().mean().mul(100).round(0)))
    tab.insert(0, "partite", partite.groupby(["campionato", "stagione"]).size())
    return tab.reset_index()


def main():
    os.makedirs("dati", exist_ok=True)
    blocchi = []
    for div, nome in CAMPIONATI.items():
        for stagione in STAGIONI:
            for prova in range(3):       # a volte il file arriva vuoto: si riprova
                grezzo = scarica(div, stagione)
                if grezzo is not None and not grezzo.empty:
                    break
                time.sleep(5)
            if grezzo is None or grezzo.empty:
                print(f"  ! {nome} {stagione}: file vuoto o mancante")
                continue
            pulito = pulisci(grezzo, div, stagione)
            print(f"  {nome:15} {stagione}: {len(pulito)} partite")
            blocchi.append(pulito)

    if not blocchi:
        print("Nessun dato scaricato: controlla la connessione.")
        return
    partite = pd.concat(blocchi, ignore_index=True).sort_values("data")
    partite.to_csv("dati/partite.csv", index=False)
    cop = copertura(partite)
    cop.to_csv("dati/copertura.csv", index=False)

    print("\nCOPERTURA (% partite con il dato):")
    print(cop.to_string(index=False))
    print("\nMedie per partita (tutte le stagioni):")
    medie = partite.groupby("campionato")[
        [f"{s}_tot" for s in ["corner", "tiri", "tiri_porta", "falli", "fuorigioco"]]
        + ["punti_cart_tot"]].mean().round(2)
    print(medie.to_string())
    print("\nFile salvati in dati/partite.csv e dati/copertura.csv")


if __name__ == "__main__":
    main()
