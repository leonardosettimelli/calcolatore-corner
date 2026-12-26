"""
Prossime partite dei 16 campionati con quote 1X2 e Over/Under 2,5 (da OddsPapi).
Le quote servono al calcolatore corner per stimare favorito e gol attesi.

Uso:  python3 partite_future.py
      La chiave si legge dalla variabile ODDSPAPI_KEY (su GitHub: un Secret);
      se manca, la chiede a schermo.
Output: dati/partite_future.json
Richieste OddsPapi: al massimo 18 per esecuzione (4 Pinnacle + 3 per ogni gruppo di 5 campionati con partite + 1 mercati + 1 nomi;
fino a 16 in più solo se l'elenco unico delle partite non basta).
Alla fine legge dallo storico, che è gratuito, la quota di chiusura dei segnali già iniziati.
"""
import getpass
import json
import os
import sys
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher

import pandas as pd
import requests

BASE = "https://api.oddspapi.io/v4"
TORNEI = {23: "Serie A", 17: "Premier League", 8: "La Liga", 35: "Bundesliga", 34: "Ligue 1",
          18: "Championship", 24: "League One", 53: "Serie B", 44: "2. Bundesliga", 182: "Ligue 2",
          37: "Eredivisie", 238: "Primeira Liga", 38: "Jupiler League", 36: "Scottish Premiership",
          52: "Super Lig", 54: "La Liga 2"}
BOOKMAKER = ["pinnacle+30", "pinnacle", "snai.it"]     # il primo che risponde con quote (1X2, O/U 2,5)
BOOK_CORNER = ["snai.it", "eurobet.it", "goldbet.it", "pinnacle+30"]  # pinnacle+30 = riferimento  # quote corner da confrontare con il modello
TIPI_CORNER = {"totals-corners": "corner", "teamtotals-corners-team1": "corner_casa",
               "teamtotals-corners-team2": "corner_ospite",
               "1x2-corners": "corner_1x2",          # chi batte più corner: 1 / X / 2
               "spreads-corners": "corner_hcp"}      # handicap corner (linea = handicap della squadra di casa)
TIPI_CART = {"totals-bookings": "cart", "teamtotals-bookings-team1": "cart_casa", "teamtotals-bookings-team2": "cart_ospite",
             "1x2-bookings": "cart_1x2"}
_MERCATI = None
GIORNI = 7
FILE_OUT = "dati/partite_future.json"

PAROLE_INUTILI = {"fc", "ac", "as", "ssc", "sc", "cf", "afc", "calcio", "club", "us", "acf", "turin",
                  "rcd", "sd", "ud", "cd", "ogc", "sv", "vfl", "vfb", "tsg", "fsv", "bc", "rc", "stade",
                  "olympique", "de", "the", "and", "hotspur", "albion", "sk", "fk", "jk", "kv", "krc",
                  "rsc", "sad", "kulubu"}
SOSTITUZIONI = {"man ": "manchester ", "nott'm": "nottingham", "ath ": "athletic ", "ein ": "eintracht ",
                "m'gladbach": "monchengladbach", "mgladbach": "monchengladbach", "paris sg": "paris saint germain", "sp ": "sporting ",
                "wolves": "wolverhampton", "spurs": "tottenham", "inter": "internazionale inter",
                "betis": "real betis", "sociedad": "real sociedad", "leverkusen": "bayer leverkusen",
                "dortmund": "borussia dortmund", "st. gilloise": "union saint gilloise",
                "st ": "saint ", "for sittard": "fortuna sittard", "sp lisbon": "sporting lisbon",
                "sp braga": "braga", "sp gijon": "sporting gijon", "peterboro": "peterborough",
                # nomi italiani usati da Betaland
                "bayern monaco": "bayern munich", "siviglia": "sevilla", "colonia": "koln", "friburgo": "freiburg",
                "magonza": "mainz", "norimberga": "nurnberg", "amburgo": "hamburg", "stoccarda": "stuttgart",
                "francoforte": "eintracht frankfurt", "lipsia": "leipzig", "brema": "werder bremen",
                "maiorca": "mallorca", "saragozza": "zaragoza", "nizza": "nice", "marsiglia": "marseille",
                "lione": "lyon", "tolosa": "toulouse", "strasburgo": "strasbourg", "lilla": "lille",
                "psg": "paris saint germain", "anversa": "antwerp", "bruges": "club brugge", "gand": "gent",
                "siviglia ": "sevilla ", "atletico madrid": "atletico madrid", "celta vigo": "celta",
                "real saragozza": "zaragoza", "dusseldorf": "fortuna dusseldorf"}


# nomi interi che la somiglianza da sola sbaglia o non riconosce (controllo del 26/12/2026 sui 16 campionati): nome -> nome nei nostri dati
NOMI = {"queens park rangers": "QPR", "heart midlothian": "Hearts", "heart of midlothian": "Hearts", "istanbul basaksehir": "Buyuksehyr",
        "basaksehir": "Buyuksehyr", "amed sportif faaliyetler": "Amedspor", "amed sfk": "Amedspor", "sporting cp": "Sp Lisbon",
        "sporting": "Sp Lisbon", "sporting clube portugal": "Sp Lisbon", "vitoria": "Guimaraes", "athletic": "Ath Bilbao",
        "atl madrid": "Ath Madrid", "betis siviglia": "Betis", "espanyol barcelona": "Espanol", "espanyol barcellona": "Espanol",
        "deportivo": "La Coruna", "real racing": "Santander", "lazio roma": "Lazio", "royale union sg": "St. Gilloise",
        "union sg": "St. Gilloise", "malines": "Mechelen", "nec": "Nijmegen", "dynamo dresda": "Dresden", "augusta": "Augsburg",
        "cologne": "FC Koln"}


def pulito(nome):
    s = unicodedata.normalize("NFKD", str(nome)).encode("ascii", "ignore").decode().lower()
    s = s.replace("-", " ").replace(".", " ") + " "
    for a, b in SOSTITUZIONI.items():
        s = s.replace(a, b)
    return " ".join(w for w in s.split() if w not in PAROLE_INUTILI and not w.isdigit())


_NOMI = {}


def normalizza(nome):
    """Nome ripulito; se è uno di quelli in NOMI, quello usato nei nostri dati."""
    if not _NOMI:
        _NOMI.update({pulito(k): pulito(v) for k, v in NOMI.items()})
    s = pulito(nome)
    return _NOMI.get(s, s)


def somiglianza(a, b):
    a, b = normalizza(a), normalizza(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    pa, pb = set(a.split()), set(b.split())
    if pa <= pb or pb <= pa:          # tutte le parole di un nome sono nell'altro
        return 0.95
    return SequenceMatcher(None, a, b).ratio()


def chiama(path, chiave, **params):
    time.sleep(1.0)
    params["apiKey"] = chiave
    for _ in range(6):
        try:
            r = requests.get(f"{BASE}{path}", params=params, timeout=90)
        except requests.RequestException as e:
            print(f"  ! connessione ({type(e).__name__}), riprovo")
            time.sleep(10)
            continue
        if r.status_code == 429:
            try:
                time.sleep(r.json()["error"]["retryMs"] / 1000 + 1)
            except (ValueError, KeyError, TypeError):
                time.sleep(5)
            continue
        if r.status_code == 401:
            sys.exit("Chiave OddsPapi rifiutata (401).")
        if r.status_code != 200:
            print(f"  ! {path}: HTTP {r.status_code} {r.text[:200]}")
            return None
        return r.json()
    return None


_QUOTE = {}


def quote_tornei(chiave, book, gruppo):
    """Quote di un bookmaker per un gruppo di campionati; la stessa richiesta non viene mai ripetuta."""
    if (book, gruppo) not in _QUOTE:
        dati = chiama("/odds-by-tournaments", chiave, bookmaker=book, tournamentIds=gruppo)
        if dati is None:
            return None
        _QUOTE[book, gruppo] = dati
    return _QUOTE[book, gruppo]


CHIAVI_QUOTE = ("bookmakerOdds", "bookmakers", "odds")


def quote_di(fx):
    for k in CHIAVI_QUOTE:
        if isinstance(fx.get(k), dict):
            return fx[k]
    return {}


def trova_partite(dati):
    if isinstance(dati, dict):
        if "fixtureId" in dati and any(k in dati for k in CHIAVI_QUOTE):
            return [dati]
        return [p for v in dati.values() for p in trova_partite(v)]
    if isinstance(dati, list):
        return [p for v in dati for p in trova_partite(v)]
    return []


def prezzo(giocatori):
    g = giocatori.get("0", next(iter(giocatori.values()), None)) if isinstance(giocatori, dict) else \
        (giocatori[-1] if isinstance(giocatori, list) and giocatori else None)
    if isinstance(g, list):
        g = g[-1] if g else None
    if not isinstance(g, dict) or not g.get("active", True):
        return None
    return g.get("price")


def elenco_mercati(chiave):
    global _MERCATI
    if _MERCATI is None:
        _MERCATI = chiama("/markets", chiave, language="en") or []
    return _MERCATI


def lato_corner(tipo, nome):
    n = str(nome).strip().lower()
    if tipo == "1x2-corners":
        return {"1": "1", "home": "1", "x": "X", "draw": "X", "2": "2", "away": "2"}.get(n)
    if tipo == "spreads-corners":
        if n in ("1", "home") or n.startswith("1 ") or "home" in n:
            return "casa"
        if n in ("2", "away") or n.startswith("2 ") or "away" in n:
            return "ospite"
        return None
    return "over" if "over" in n else "under" if "under" in n else None


def mercati_corner(chiave):
    """marketId -> (mercato, linea, periodo, {outcomeId: lato}) per i corner a tempo pieno."""
    out, esempi = {}, set()
    for m in elenco_mercati(chiave):
        if m.get("sportId") != 10 or m.get("playerProp") or m.get("period") not in ("fulltime", "result"):
            continue
        tipo, linea = m.get("marketType"), m.get("handicap")
        if tipo not in TIPI_CORNER:
            continue
        linea = 0.0 if tipo == "1x2-corners" else (None if linea is None else float(linea))
        if linea is None or (tipo != "1x2-corners" and abs(linea) % 1 != 0.5):
            continue
        esiti = {str(o["outcomeId"]): lato_corner(tipo, o.get("outcomeName", "")) for o in m.get("outcomes", [])}
        out[str(m["marketId"])] = (TIPI_CORNER[tipo], linea, m.get("period"), esiti)
        if tipo in ("1x2-corners", "spreads-corners") and tipo not in esempi:
            esempi.add(tipo)
            print(f"Esempio {tipo}: {m.get('marketName')} | handicap {m.get('handicap')} | esiti "
                  f"{[o.get('outcomeName') for o in m.get('outcomes', [])]}")
    return out


def mercati_cartellini(chiave):
    """Come mercati_corner, per i cartellini (stesse richieste dei corner: non costano nulla in più)."""
    out = {}
    for m in elenco_mercati(chiave):
        if m.get("sportId") != 10 or m.get("playerProp") or m.get("period") not in ("fulltime", "result") \
                or m.get("marketType") not in TIPI_CART:
            continue
        segno = m["marketType"] == "1x2-bookings"      # 1X2: chi prende più cartellini, senza linea
        if not segno and (m.get("handicap") is None or float(m["handicap"]) % 1 not in (0, 0.5)):
            continue
        out[str(m["marketId"])] = (TIPI_CART[m["marketType"]], 0.0 if segno else float(m["handicap"]), m.get("period"),
                                   {str(o["outcomeId"]): lato_corner("1x2-corners" if segno else "", o.get("outcomeName", "")) for o in m.get("outcomes", [])})
    return out


def link_sicuro(u):
    """Il link alla pagina del bookmaker, solo se è un indirizzo web vero."""
    return u if isinstance(u, str) and u.startswith("https://") and len(u) < 600 else None


# OddsPapi per Snai dà un link al sito Sisal, che apre solo la pagina iniziale: qui la pagina del campionato su Snai
SNAI_CAMPIONATI = {"Serie A": "serie-a", "Serie B": "serie-b", "Premier League": "inghilterra/premier-league",
                   "Championship": "inghilterra/championship", "League One": "inghilterra/league-one", "La Liga": "spagna/liga",
                   "Bundesliga": "germania/bundesliga", "Ligue 1": "francia/ligue-1", "Scottish Premiership": "scozia/premiership",
                   "Jupiler League": "belgio/pro-league", "Primeira Liga": "portogallo/primeira-liga"}


def link_snai(campionato):
    c = SNAI_CAMPIONATI.get(campionato)
    return "https://www.snai.it/scommesse/" + (f"quote/calcio/{c}" if c else "sport/calcio")


def link_carrello(giocatori):
    g = giocatori.get("0", next(iter(giocatori.values()), None)) if isinstance(giocatori, dict) else None
    return link_sicuro(g.get("betslip")) if isinstance(g, dict) else None


def quote_corner(chiave, partite):
    """Aggiunge a ogni partita le quote corner dei bookmaker italiani:
    partite[fid]['corner'][mercato]['9.5']['over'][bookmaker] = quota"""
    info = {**mercati_corner(chiave), **mercati_cartellini(chiave)}
    attivi = {str(p["torneo"]) for p in partite.values()}      # i campionati fermi non si chiedono
    for book in BOOK_CORNER:
        n = n_cart = n_link = n_slip = 0
        esempio = ""
        # Pinnacle è già stato scaricato per tutti i campionati: stessi gruppi, nessuna nuova richiesta
        ids = list(TORNEI) if any(b == book for b, _ in _QUOTE) else [t for t in TORNEI if str(t) in attivi]
        for i in range(0, len(ids), 5):
            gruppo = ",".join(str(t) for t in ids[i:i + 5])
            for fx in trova_partite(quote_tornei(chiave, book, gruppo) or []):
                p = partite.get(fx["fixtureId"])
                if p is None:
                    continue
                for bk, cont in quote_di(fx).items():
                    lk = link_snai(TORNEI.get(p["torneo"])) if bk == "snai.it" else link_sicuro(cont.get("fixturePath"))
                    if lk and not bk.startswith("pinnacle"):
                        p.setdefault("link", {})[bk] = lk
                        n_link, esempio = n_link + 1, esempio or lk
                    for mid, mk in (cont.get("markets") or {}).items():
                        if str(mid) not in info:
                            continue
                        merc, linea, periodo, esiti = info[str(mid)]
                        for oid, es in (mk.get("outcomes") or {}).items():
                            lato = esiti.get(str(oid))
                            pr = prezzo(es.get("players")) if isinstance(es, dict) else None
                            if lato and pr and pr > 1:
                                cart = merc.startswith("cart")
                                (p.setdefault("cart" if cart else "corner", {}).setdefault(merc, {})
                                  .setdefault(f"{linea:.1f}", {}).setdefault(lato, {}))[bk] = pr
                                n, n_cart = n + (not cart), n_cart + cart
                                sl = None if bk.startswith("pinnacle") else link_carrello(es.get("players"))
                                if sl:
                                    p.setdefault("slip", {})[f"{merc}|{linea:.1f}|{lato}|{bk}"] = sl
                                    n_slip += 1
        print(f"Quote corner {book}: {n} | cartellini: {n_cart} | link partita: {n_link} | link carrello: {n_slip}" + (f" | es. {esempio}" if esempio else ""))


FILE_REG = "storico/registro.json"
BOOK_STORICO = [b for b in BOOK_CORNER if b != "pinnacle+30"]
MAX_CHIUSURE = 25          # partite per giro: lo storico non consuma la quota mensile, ma vuole 5 secondi tra una e l'altra


def ultima_quota(storico, info, v):
    """Ultima quota attiva prima dell'inizio, dallo storico di una partita: (quota, ora) oppure None."""
    inizio, migliore = pd.Timestamp(v["inizio"]), None
    mercati_book = ((storico.get("bookmakers") or {}).get(v["book"]) or {}).get("markets") or {}
    for mid, mk in mercati_book.items():
        merc, linea, _, esiti = info.get(str(mid), (None, 0, None, {}))
        if merc != v["mercato"] or f"{linea:.1f}" != f"{float(v['linea']):.1f}":
            continue
        for oid, es in (mk.get("outcomes") or {}).items():
            if esiti.get(str(oid)) != v["lato"]:
                continue
            for lista in (es.get("players") or {}).values():
                for e in lista if isinstance(lista, list) else []:
                    if not e.get("createdAt") or not e.get("active", True) or not e.get("price") or e["price"] <= 1.01:
                        continue
                    t = pd.Timestamp(e["createdAt"])
                    t = t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
                    if t <= inizio and (migliore is None or t > migliore[1]):
                        migliore = (e["price"], t)
    return migliore


def chiusura_betaland(voci, ora):
    """Betaland non è nello storico: per i segnali iniziati senza nessuna quota vista vale l'ultima lettura fatta dal Mac prima dell'inizio."""
    mancano = [v for v in voci if v["book"] == "betaland.it" and not v.get("q_ch") and pd.Timestamp(v["inizio"]) <= ora]
    if not mancano or not os.path.exists(FILE_BETALAND):
        return 0
    with open(FILE_BETALAND) as f:
        dati = json.load(f)
    letta, trovate = pd.Timestamp(dati["aggiornato"]).tz_convert("UTC"), 0
    for v in mancano:
        t = pd.Timestamp(v["inizio"])
        for b in dati["partite"]:
            if letta > t or b.get("campionato") != v["campionato"] or not b.get("inizio") or " - " not in b.get("nome", "") \
                    or abs((pd.Timestamp(b["inizio"]) - t).total_seconds()) > 3 * 3600:
                continue
            casa, tras = b["nome"].split(" - ", 1)
            q = (((b.get("cart" if v["mercato"].startswith("cart") else "corner") or {}).get(v["mercato"]) or {}).get(v["linea"]) or {}).get(v["lato"])
            if q and min(somiglianza(casa, v["casa"]), somiglianza(tras, v["trasferta"])) >= 0.55:
                v.update(q_ch=q, q_ch_ora=letta.isoformat(timespec="minutes"))
                trovate += 1
                break
    return trovate


def quote_chiusura(chiave, ora):
    """Per ogni segnale annotato di una partita già iniziata scrive nel registro la quota di chiusura del suo bookmaker."""
    if not os.path.exists(FILE_REG):
        return
    with open(FILE_REG) as f:
        reg = json.load(f)
    voci = [v for v in reg.get("voci", {}).values() if v["livello"] in ("errore", "forte", "buona")]
    for d in ("doppie", "doppie_test"):                    # anche ogni giocata dentro le doppie
        for x in reg.get(d, {}).values():
            for g in x["gambe"]:
                g.setdefault("book", x["book"])
                voci.append(g)
    voci += [v for k in ("candidato_1x2", "candidato_hcp", "cartellini", "cart_1x2", "cart_betaland") for v in reg.get(k, {}).values()]
    voci += [v for v in reg.get("voci", {}).values() if v["livello"] not in ("errore", "forte", "buona")]   # per ultimi i metodi tolti
    betaland = chiusura_betaland(voci, ora)
    da_fare = [v for v in voci if v["book"] in BOOK_STORICO and not v.get("q_def") and (v.get("q_prove", 0) < 3 or not v.get("fid"))
               and timedelta(minutes=5) < ora - pd.Timestamp(v["inizio"]) < timedelta(days=6)]
    if not da_fare:
        if betaland:
            with open(FILE_REG, "w") as f:
                json.dump(reg, f, ensure_ascii=False, indent=0)
        return
    # annotate prima che si salvasse il codice della partita: si cerca nell'elenco, al massimo 3 volte
    senza = [v for v in da_fare if not v.get("fid") and v.get("fid_prove", 0) < 3]
    if senza:
        giorni = sorted(v["inizio"][:10] for v in senza)
        elenco = trova_fixture(chiama("/fixtures", chiave, sportId=10, **{"from": giorni[0], "to": (pd.Timestamp(giorni[-1]) + timedelta(days=1)).date().isoformat()}) or [])
        for v in senza:
            t = pd.Timestamp(v["inizio"])
            for fx in elenco:
                if (TORNEI.get(fx.get("tournamentId")) == v["campionato"] and fx.get("startTime")
                        and abs((pd.to_datetime(fx["startTime"], utc=True) - t).total_seconds()) < 3600
                        and min(somiglianza(fx.get("participant1Name"), v["casa"]), somiglianza(fx.get("participant2Name"), v["trasferta"])) >= 0.55):
                    v["fid"] = fx["fixtureId"]
                    break
            else:
                v["fid_prove"] = v.get("fid_prove", 0) + 1
    info = {**mercati_corner(chiave), **mercati_cartellini(chiave)}
    partite = {}
    for v in da_fare:
        if v.get("fid"):
            partite.setdefault(v["fid"], []).append(v)
    trovate = 0
    for fid, vv in list(partite.items())[:MAX_CHIUSURE]:
        time.sleep(4)
        st = chiama("/historical-odds", chiave, fixtureId=fid, bookmakers=",".join(BOOK_STORICO)) or {}
        for v in vv:
            u = ultima_quota(st, info, v)
            if u:
                v.update(q_ch=u[0], q_ch_ora=u[1].isoformat(timespec="minutes"), q_def=True)
                trovate += 1
            else:
                v["q_prove"] = min(v.get("q_prove", 0), 2) + 1
    with open(FILE_REG, "w") as f:
        json.dump(reg, f, ensure_ascii=False, indent=0)
    print(f"Quote di chiusura: {trovate} su {sum(map(len, partite.values()))} segnali ({len(partite)} partite iniziate)")


def mercati(chiave):
    """marketId -> (tipo, {outcomeId: nome}) per 1X2 e Over/Under 2,5 a tempo pieno."""
    out = {}
    for m in elenco_mercati(chiave):
        if m.get("sportId") != 10 or m.get("period") not in ("fulltime", "result") or m.get("playerProp"):
            continue
        tipo = m.get("marketType")
        if tipo == "1x2" or (tipo == "totals" and m.get("handicap") == 2.5):
            out[str(m["marketId"])] = ("1x2" if tipo == "1x2" else "ou25",
                                       {str(o["outcomeId"]): str(o.get("outcomeName", "")).lower()
                                        for o in m.get("outcomes", [])})
    return out


def nomi_partite(chiave, ora, servono):
    """fixtureId -> (casa, ospite), dall'elenco partite dei prossimi giorni.
    Prima prova con UNA richiesta per tutto il calcio; se non basta, una per campionato."""
    nomi = {}
    da, a = ora.date().isoformat(), (ora + timedelta(days=GIORNI + 1)).date().isoformat()      # l'ultimo giorno è escluso

    def aggiungi(lista):
        for fx in trova_fixture(lista):
            if fx.get("participant1Name") and fx.get("participant2Name"):
                nomi[fx["fixtureId"]] = (fx["participant1Name"], fx["participant2Name"])

    aggiungi(chiama("/fixtures", chiave, sportId=10, **{"from": da, "to": a}) or [])
    mancano = [f for f in servono if f not in nomi]
    print(f"Nomi squadre (richiesta unica): {len(servono) - len(mancano)} su {len(servono)} partite")
    if len(mancano) > 0.2 * len(servono):
        for t in TORNEI:
            aggiungi(chiama("/fixtures", chiave, tournamentId=t, **{"from": da, "to": a}) or [])
        print(f"Nomi squadre (per campionato): {len(nomi)} partite")
    return nomi


def trova_fixture(dati):
    if isinstance(dati, dict):
        if "fixtureId" in dati:
            return [dati]
        return [p for v in dati.values() for p in trova_fixture(v)]
    if isinstance(dati, list):
        return [p for v in dati for p in trova_fixture(v)]
    return []


# pagina del campionato sul prenotatore Betaland (quella della singola partita, aperta da fuori, mostra comunque l'elenco)
BETALAND_ID = {"Serie A": (31, 33), "Serie B": (31, 34), "Premier League": (1, 1), "Championship": (1, 2), "League One": (1, 3),
               "La Liga": (32, 36), "La Liga 2": (32, 37), "Bundesliga": (30, 42), "2. Bundesliga": (30, 41), "Ligue 1": (7, 4),
               "Ligue 2": (7, 19), "Eredivisie": (35, 39), "Primeira Liga": (44, 52), "Jupiler League": (33, 38),
               "Scottish Premiership": (22, 54), "Super Lig": (46, 62)}
FILE_BETALAND = "dati/betaland.json"
ORE_VALIDITA_BETALAND = 12


def unisci_betaland(risultato, ora, perse=None):
    """Aggiunge le quote corner e cartellini Betaland (caricate dal Mac con betaland.py) alle partite."""
    if not os.path.exists(FILE_BETALAND):
        print("Betaland: nessun file di quote.")
        return None
    with open(FILE_BETALAND) as f:
        dati = json.load(f)
    quando = pd.Timestamp(dati["aggiornato"]).tz_convert("UTC")
    if ora - quando > timedelta(hours=ORE_VALIDITA_BETALAND):
        print(f"Betaland: quote troppo vecchie ({quando}), non le uso.")
        return None
    unite, usate = 0, set()
    for r in risultato:
        t = pd.Timestamp(r["inizio"])
        migliore, punti_max = None, 0.0
        for b in dati["partite"]:
            if b.get("campionato") != r["campionato"] or not b.get("inizio") or " - " not in b.get("nome", ""):
                continue
            if abs((pd.Timestamp(b["inizio"]) - t).total_seconds()) > 3 * 3600:
                continue
            casa_b, tras_b = b["nome"].split(" - ", 1)
            nomi_c = r["nome"].split(" - ", 1) if " - " in r["nome"] else [r["casa"], r["trasferta"]]
            pc = max(somiglianza(casa_b, nomi_c[0]), somiglianza(casa_b, r["casa"]))
            pt = max(somiglianza(tras_b, nomi_c[1]), somiglianza(tras_b, r["trasferta"]))
            if min(pc, pt) >= 0.45 and pc + pt > punti_max:
                migliore, punti_max = b, pc + pt
        if migliore is None or punti_max < 1.1:
            continue
        unite += 1
        usate.add(id(migliore))
        if r["campionato"] in BETALAND_ID:
            diretto = str(migliore.get("link") or "")      # pagina della partita su StarYes, il nuovo sito di Betaland
            r.setdefault("link", {})["betaland.it"] = diretto if diretto.startswith("https://www.staryes.it/") else "https://prenotatore.betaland.it/sport/calcio/campionato_1_%d_%d" % BETALAND_ID[r["campionato"]]
        for gruppo in ("corner", "cart"):
            for merc, linee in (migliore.get(gruppo) or {}).items():
                for linea, lati in linee.items():
                    for lato, q in lati.items():
                        (r.setdefault(gruppo, {}).setdefault(merc, {}).setdefault(linea, {})
                          .setdefault(lato, {}))["betaland.it"] = q
    for b in dati["partite"]:          # partite lette ma non trovate sul sito, tra quelle che il sito dovrebbe avere
        if id(b) not in usate and b.get("inizio") and ora < pd.Timestamp(b["inizio"]) < ora + timedelta(days=GIORNI) and perse is not None:
            perse.append(f"{b.get('campionato')}: {b.get('nome')} (Betaland)")
    print(f"Betaland: quote unite a {unite} partite su {len(risultato)} (file delle {dati['aggiornato']}).")
    return dati["aggiornato"]


def main():
    chiave = os.environ.get("ODDSPAPI_KEY") or getpass.getpass("API key OddsPapi: ").strip()
    info = mercati(chiave)
    if not info:
        sys.exit("Elenco mercati non ricevuto.")
    print("Mercati 1X2 / O-U 2,5 riconosciuti:", {k: v[0] for k, v in info.items()})
    storico = pd.read_csv("dati/partite.csv")
    storico["stagione"] = storico.stagione.astype(str).str.zfill(4)
    ora = datetime.now(timezone.utc)
    ids = list(TORNEI)
    partite = {}
    for book in BOOKMAKER:
        for i in range(0, len(ids), 5):
            gruppo = ",".join(str(t) for t in ids[i:i + 5])
            dati = quote_tornei(chiave, book, gruppo)
            trovate = trova_partite(dati or [])
            n_quote = 0
            print(f"[{book}] tornei {gruppo}: risposta {type(dati).__name__}, partite trovate {len(trovate)}")
            if dati and not trovate:
                testo = json.dumps(dati)[:600]
                print(f"   inizio risposta: {testo}")
            for fx in trovate:
                fid = fx["fixtureId"]
                inizio = pd.Timestamp(fx.get("startTime"))
                inizio = inizio.tz_localize("UTC") if inizio.tzinfo is None else inizio.tz_convert("UTC")
                if not (ora < inizio < ora + timedelta(days=GIORNI)) or fid in partite:
                    continue
                q = {}
                for _, cont in quote_di(fx).items():
                    for mid, mk in (cont.get("markets") or {}).items():
                        if str(mid) not in info:
                            continue
                        tipo, esiti = info[str(mid)]
                        for oid, es in (mk.get("outcomes") or {}).items():
                            pr = prezzo(es.get("players"))
                            nome = esiti.get(str(oid), "")
                            if not pr or pr <= 1:
                                continue
                            if tipo == "1x2":
                                k = {"1": "q1", "home": "q1", "x": "qx", "draw": "qx", "2": "q2", "away": "q2"}.get(nome)
                            else:
                                k = "qo" if "over" in nome else "qu" if "under" in nome else None
                            if k:
                                q[k] = pr
                if not {"q1", "qx", "q2"} <= set(q):
                    if n_quote == 0:
                        mk = list((next(iter(quote_di(fx).values()), {}) or {}).get("markets", {}))[:15]
                        print(f"   senza quote 1X2: {fx.get('participant1Name')} - {fx.get('participant2Name')} | mercati: {mk}")
                    n_quote += 1
                    continue
                partite[fid] = {"torneo": fx.get("tournamentId"), "casa_op": fx.get("participant1Name"),
                                "trasferta_op": fx.get("participant2Name"), "inizio": inizio.isoformat(),
                                "bookmaker": book, **q}
        if partite:
            break          # basta il primo bookmaker che ha quote

    try:
        quote_corner(chiave, partite)
    except Exception as e:  # le quote corner non devono bloccare l'aggiornamento del sito
        print(f"ATTENZIONE quote corner non scaricate: {type(e).__name__}: {e}")

    if any(not p["casa_op"] for p in partite.values()):
        nomi = nomi_partite(chiave, ora, [f for f, p in partite.items() if not p["casa_op"]])
        for fid, p in partite.items():
            if not p["casa_op"] and fid in nomi:
                p["casa_op"], p["trasferta_op"] = nomi[fid]

    risultato, saltate = [], []
    for fid, p in partite.items():
        camp = TORNEI.get(p["torneo"])
        if camp is None:
            continue
        att = storico[storico.campionato == camp]
        att = att[att.stagione == att.stagione.max()]
        elenco = sorted(set(att.casa) | set(att.trasferta))

        def abbina(nome):
            punti = sorted(((somiglianza(nome, s), s) for s in elenco), reverse=True)
            return punti[0][1] if punti and punti[0][0] >= 0.55 else None
        casa, tras = abbina(p["casa_op"]), abbina(p["trasferta_op"])
        if not casa or not tras or casa == tras:
            saltate.append(f"{camp}: {p['casa_op']} - {p['trasferta_op']}")
            continue
        risultato.append({"campionato": camp, "casa": casa, "trasferta": tras,
                          "nome": f"{p['casa_op']} - {p['trasferta_op']}", "inizio": p["inizio"], "fid": fid,
                          **{k: p.get(k) for k in ("q1", "qx", "q2", "qo", "qu")}, "fonte": p["bookmaker"],
                          "corner": p.get("corner", {}), "cart": p.get("cart", {}), "link": p.get("link", {}), "slip": p.get("slip", {})})
    risultato.sort(key=lambda x: x["inizio"])
    betaland_ora = None
    try:
        betaland_ora = unisci_betaland(risultato, ora, saltate)
    except Exception as e:  # Betaland non deve bloccare l'aggiornamento
        print(f"ATTENZIONE quote Betaland non unite: {type(e).__name__}: {e}")
    os.makedirs("dati", exist_ok=True)
    with open(FILE_OUT, "w") as f:
        json.dump({"aggiornato": ora.isoformat(), "betaland": betaland_ora, "perse": saltate, "partite": risultato},
                  f, ensure_ascii=False, indent=1)
    print(f"Prossime partite: {len(risultato)} salvate in {FILE_OUT}")
    if saltate:
        print(f"Non abbinate ai dati statistici ({len(saltate)}):")
        for s in saltate:
            print("  ", s)
    try:
        quote_chiusura(chiave, ora)
    except Exception as e:  # le chiusure non devono bloccare l'aggiornamento
        print(f"ATTENZIONE quote di chiusura non lette: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
