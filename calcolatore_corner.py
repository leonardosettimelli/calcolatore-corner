"""
Crea calcolatore_corner.html: corner attesi e quote reali per qualunque partita
dei 16 campionati (modello corner dettagliato).

Uso:   python3 calcolatore_corner.py                 -> crea calcolatore_corner.html
       python3 calcolatore_corner.py docs/index.html -> (usato da GitHub) crea la pagina del sito
Se esiste dati/partite_future.json (da partite_future.py) mostra anche le prossime partite.
Aggiorna ogni settimana, dopo:  python3 scarica_dati.py && python3 modello.py && python3 modello_corner.py
"""
import json
import math
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

import modello_corner as mc

FILE_PREV = "dati/previsioni_storiche.csv"
TEMPLATE = r'''<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Calcolatore corner</title>
<style>
  :root {
    --bg: #f6f5f2; --card: #ffffff; --ink: #1d1d1b; --muted: #6b6a66; --line: #e4e2dc;
    --accent: #2f6f5e; --accent-soft: #e5f0ec; --warn: #9a5b13;
  }
  @media (prefers-color-scheme: dark) {
    :root { --bg: #161615; --card: #1f1f1d; --ink: #ecebe6; --muted: #9c9a93; --line: #34332f;
            --accent: #6fc2a8; --accent-soft: #23332d; --warn: #e0a85a; }
  }
  * { box-sizing: border-box; min-width: 0; }
  body { margin: 0; background: var(--bg); color: var(--ink);
         font: 15px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
  main { max-width: 980px; margin: 0 auto; padding: 28px 20px 60px; }
  h1 { font-size: 24px; margin: 0 0 4px; letter-spacing: -0.01em; }
  .sub { color: var(--muted); margin: 0 0 22px; }
  .card { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 18px; margin-bottom: 16px; }
  .grid { display: grid; gap: 12px; }
  .g3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .g5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
  @media (max-width: 680px) { .g3, .g5 { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  label { display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; font-weight: 600;
          text-transform: uppercase; letter-spacing: 0.04em; }
  select, input { width: 100%; padding: 9px 10px; border: 1px solid var(--line); border-radius: 8px;
                  background: var(--bg); color: var(--ink); font: inherit; }
  input::placeholder { color: var(--muted); }
  .hint { font-size: 13px; color: var(--muted); margin: 10px 0 0; }
  .stat { text-align: center; padding: 14px 8px; border-radius: 10px; background: var(--accent-soft); }
  .stat .v { font-size: 30px; font-weight: 700; color: var(--accent); font-variant-numeric: tabular-nums; }
  .stat .l { font-size: 13px; color: var(--muted); }
  h2 { font-size: 16px; margin: 0 0 10px; }
  table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
  th, td { padding: 7px 8px; text-align: right; border-bottom: 1px solid var(--line); white-space: nowrap; }
  th:first-child, td:first-child { text-align: left; }
  th { font-size: 12px; color: var(--muted); font-weight: 600; }
  th.grp { text-align: center; border-bottom: none; padding-bottom: 0; }
  td.min { font-weight: 700; }
  td.dim { color: var(--muted); font-weight: 400; }
  tr.focus td { background: var(--accent-soft); }
  .note { font-size: 13px; color: var(--muted); }
  .warn { color: var(--warn); }
  .tables { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; }
  main { overflow-x: clip; }
  .salti { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
  .salti a { padding: 8px 12px; border-radius: 999px; border: 1px solid var(--line); color: var(--accent); text-decoration: none; font-size: 14px; font-weight: 600; }
  h2 small { color: var(--muted); font-weight: 400; }
  .prossime { max-height: 340px; overflow-y: auto; border-top: 1px solid var(--line); margin-top: 10px; }
  .giorno { font-size: 12px; font-weight: 600; color: var(--muted); padding: 10px 2px 4px; text-transform: capitalize; }
  .partita { display: flex; gap: 10px; align-items: center; width: 100%; text-align: left; padding: 10px 8px;
             border: 0; border-bottom: 1px solid var(--line); background: none; color: var(--ink); font: inherit;
             cursor: pointer; min-height: 44px; }
  .partita:hover, .partita.sel { background: var(--accent-soft); }
  .partita .ora { color: var(--muted); font-variant-numeric: tabular-nums; width: 44px; flex: none; }
  .partita .nome { flex: 1; font-weight: 600; }
  .partita .camp { color: var(--muted); font-size: 13px; }
  .riga-cerca { display: flex; gap: 10px; flex-wrap: wrap; }
  .riga-cerca > * { flex: 1 1 180px; }
  @media (max-width: 600px) { .p { display: none; } th, td { padding: 7px 5px; } }
  .scroll { overflow-x: auto; }
</style>
</head>
<body>
<main>
  <h1>Calcolatore corner</h1>
  <p class="sub" id="sub"></p>

  <section class="card" id="sez-prossime" hidden>
    <h2>Prossime partite <small id="n-prossime"></small></h2>
    <div class="riga-cerca">
      <div><label for="cerca">Cerca squadra</label><input id="cerca" placeholder="es. Inter"></div>
      <div><label for="filtro">Campionato</label><select id="filtro"><option value="">Tutti</option></select></div>
    </div>
    <div class="prossime" id="lista"></div>
    <p class="hint">Clicca una partita: squadre e quote 1X2 / Over-Under 2,5 vengono inserite da sole.</p>
  </section>

  <section class="card">
    <div class="grid g3">
      <div><label for="camp">Campionato</label><select id="camp"></select></div>
      <div><label for="casa">Squadra di casa</label><select id="casa"></select></div>
      <div><label for="osp">Squadra ospite</label><select id="osp"></select></div>
    </div>
    <div class="grid g5" style="margin-top:12px">
      <div><label for="q1">Quota 1</label><input id="q1" inputmode="decimal" placeholder="es. 1.85"></div>
      <div><label for="qx">Quota X</label><input id="qx" inputmode="decimal" placeholder="es. 3.60"></div>
      <div><label for="q2">Quota 2</label><input id="q2" inputmode="decimal" placeholder="es. 4.20"></div>
      <div><label for="qo">Over 2,5</label><input id="qo" inputmode="decimal" placeholder="es. 1.90"></div>
      <div><label for="qu">Under 2,5</label><input id="qu" inputmode="decimal" placeholder="es. 1.90"></div>
    </div>
    <p class="hint">Inserisci le quote 1X2 e Over/Under 2,5 di un qualsiasi bookmaker: dicono chi è favorito e quanti gol ci si aspetta, e migliorano molto la stima. Senza quote il calcolatore usa valori medi.</p>
  </section>

  <section class="card">
    <div class="grid g3">
      <div class="stat"><div class="v" id="mc">–</div><div class="l" id="mcl">Corner casa</div></div>
      <div class="stat"><div class="v" id="mt">–</div><div class="l" id="mtl">Corner ospite</div></div>
      <div class="stat"><div class="v" id="mtot">–</div><div class="l" id="mtotl">Corner totali</div></div>
    </div>
    <p class="hint" id="info"></p>
    <nav class="salti"><a href="#t-tot">Corner totali</a><a href="#t-casa" id="l-casa">Corner squadra casa</a><a href="#t-osp" id="l-osp">Corner squadra ospite</a></nav>
  </section>

  <div class="tables" id="tabelle"></div>

  <section class="card note">
    <p style="margin:0 0 6px"><strong>Come si usa:</strong> confronta la quota del bookmaker con la <strong>quota minima</strong> (quota reale + 0,15). Sul telefono la colonna "Prob." è nascosta. Le righe evidenziate sono quelle con quota minima tra 1,70 e 2,40.</p>
    <p class="warn" style="margin:0">Nel backtest le quote reali di questo modello sono risultate precise <em>quanto</em> quelle dei bookmaker, non di più. Usalo in prova, senza soldi, e annota le quote trovate.</p>
  </section>
</main>

<script>
const DATI = /*DATI*/null;
const DIFF = 0.15, QMIN = 1.70, QMAX = 2.40;

function lgamma(x) {
  const g = 7, c = [0.99999999999980993, 676.5203681218851, -1259.1392167224028, 771.32342877765313,
    -176.61502916214059, 12.507343278686905, -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7];
  if (x < 0.5) return Math.log(Math.PI / Math.sin(Math.PI * x)) - lgamma(1 - x);
  x -= 1; let a = c[0]; const t = x + g + 0.5;
  for (let i = 1; i < g + 2; i++) a += c[i] / (x + i);
  return 0.5 * Math.log(2 * Math.PI) + (x + 0.5) * Math.log(t) - t + Math.log(a);
}
function pOver(linea, mu, r) {
  const p = r / (r + mu); let cdf = 0;
  for (let k = 0; k <= Math.floor(linea); k++)
    cdf += Math.exp(lgamma(k + r) - lgamma(r) - lgamma(k + 1) + r * Math.log(p) + k * Math.log(1 - p));
  return Math.min(Math.max(1 - cdf, 0.0001), 0.9999);
}
function golAttesi(pOver25) {
  let lo = 0.3, hi = 7.0;
  for (let i = 0; i < 50; i++) {
    const m = (lo + hi) / 2, p = 1 - Math.exp(-m) * (1 + m + m * m / 2);
    if (p < pOver25) lo = m; else hi = m;
  }
  return (lo + hi) / 2;
}
const num = id => { const v = parseFloat(String(document.getElementById(id).value).replace(",", ".")); return v > 1 ? v : null; };
const $ = id => document.getElementById(id);
const f2 = x => x.toFixed(2).replace(".", ",");
const esc = t => String(t).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));

function riempiSquadre() {
  const c = DATI.campionati[$("camp").value];
  const nomi = Object.keys(c.squadre).sort();
  for (const id of ["casa", "osp"]) {
    const sel = $(id), prima = sel.value;
    sel.innerHTML = nomi.map(n => `<option>${n}</option>`).join("");
    if (nomi.includes(prima)) sel.value = prima;
  }
  if ($("casa").value === $("osp").value && nomi.length > 1) $("osp").value = nomi[1];
}

function tabella(id, titolo, mu, r, linee) {
  let righe = "";
  for (const L of linee) {
    const po = pOver(L, mu, r), pu = 1 - po;
    const ro = 1 / po, ru = 1 / pu, mo = ro + DIFF, mu_ = ru + DIFF;
    const okO = mo >= QMIN && mo <= QMAX, okU = mu_ >= QMIN && mu_ <= QMAX;
    righe += `<tr class="${okO || okU ? "focus" : ""}"><td>${L.toFixed(1).replace(".", ",")}</td>
      <td class="p">${Math.round(po * 100)}%</td><td>${f2(ro)}</td><td class="min ${okO ? "" : "dim"}">${f2(mo)}</td>
      <td class="p">${Math.round(pu * 100)}%</td><td>${f2(ru)}</td><td class="min ${okU ? "" : "dim"}">${f2(mu_)}</td></tr>`;
  }
  return `<section class="card" id="${id}"><h2>${titolo}</h2><div class="scroll"><table>
    <tr><th>Linea</th><th class="p">Prob. Over</th><th>Over<br>reale</th><th>Over<br>minima</th><th class="p">Prob. Under</th><th>Under<br>reale</th><th>Under<br>minima</th></tr>
    ${righe}</table></div></section>`;
}

function calcola() {
  const c = DATI.campionati[$("camp").value];
  const h = c.squadre[$("casa").value], a = c.squadre[$("osp").value];
  if (!h || !a) return;
  let p1 = 0.45, p2 = 0.28, pg = 0.55, conQuote = false, conGol = false;
  const q1 = num("q1"), qx = num("qx"), q2 = num("q2"), qo = num("qo"), qu = num("qu");
  if (q1 && qx && q2) { const s = 1 / q1 + 1 / qx + 1 / q2; p1 = (1 / q1) / s; p2 = (1 / q2) / s; conQuote = true; }
  if (qo && qu) { pg = (1 / qo) / (1 / qo + 1 / qu); conGol = true; }
  const lgol = Math.log(golAttesi(pg));
  const bc = DATI.bc, bt = DATI.bt;
  const xc = [1, c.lmc, h.cf, a.ca, h.tf, a.ta, p1 - p2, lgol];
  const xt = [1, c.lmt, a.cf, h.ca, a.tf, h.ta, p2 - p1, lgol];
  const muC = Math.exp(xc.reduce((s, v, i) => s + v * bc[i], 0));
  const muT = Math.exp(xt.reduce((s, v, i) => s + v * bt[i], 0));
  const tot = muC + muT;
  $("mc").textContent = f2(muC).replace(/,(\d)0$/, ",$1");
  $("mt").textContent = f2(muT).replace(/,(\d)0$/, ",$1");
  $("mtot").textContent = f2(tot).replace(/,(\d)0$/, ",$1");
  $("mcl").textContent = `Corner ${$("casa").value}`;
  $("mtl").textContent = `Corner ${$("osp").value}`;
  $("info").innerHTML = `Media del campionato: ${f2(c.media_tot)} corner a partita. ` +
    (conQuote ? `Favorito: casa ${Math.round(p1 * 100)}% · ospite ${Math.round(p2 * 100)}%. ` : `<span class="warn">Senza quote 1X2: favorito stimato con valori medi.</span> `) +
    (conGol ? `Gol attesi: ${f2(golAttesi(pg))}.` : "");
  const centro = m => { const b = Math.round(m) + 0.5; return [-3, -2, -1, 0, 1, 2, 3].map(d => b + d).filter(x => x > 0); };
  $("tabelle").innerHTML =
    tabella("t-tot", `Corner totali <small>· attesi ${f2(tot)}</small>`, tot, c.r_tot, centro(tot)) +
    tabella("t-casa", `Corner squadra casa: ${esc($("casa").value)} <small>· attesi ${f2(muC)}</small>`, muC, c.r_casa, centro(muC)) +
    tabella("t-osp", `Corner squadra ospite: ${esc($("osp").value)} <small>· attesi ${f2(muT)}</small>`, muT, c.r_osp, centro(muT));
  $("l-casa").textContent = `Corner ${$("casa").value}`;
  $("l-osp").textContent = `Corner ${$("osp").value}`;
}

const GIORNI = ["domenica", "lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato"];
function disegnaLista() {
  const testo = $("cerca").value.trim().toLowerCase(), camp = $("filtro").value;
  const el = DATI.prossime.filter(p => (!camp || p.campionato === camp) &&
    (!testo || p.nome.toLowerCase().includes(testo) || p.casa.toLowerCase().includes(testo) || p.trasferta.toLowerCase().includes(testo)));
  let html = "", ultimo = "";
  el.forEach(p => {
    const d = new Date(p.inizio);
    const g = `${GIORNI[d.getDay()]} ${d.getDate()}/${d.getMonth() + 1}`;
    if (g !== ultimo) { html += `<div class="giorno">${g}</div>`; ultimo = g; }
    const ora = d.toLocaleTimeString("it-IT", {hour: "2-digit", minute: "2-digit"});
    html += `<button class="partita" data-i="${DATI.prossime.indexOf(p)}"><span class="ora">${ora}</span>
      <span class="nome">${esc(p.nome)}</span><span class="camp">${esc(p.campionato)}</span></button>`;
  });
  $("lista").innerHTML = html || `<p class="hint">Nessuna partita trovata.</p>`;
}
function scegli(i) {
  const p = DATI.prossime[i];
  $("camp").value = p.campionato; riempiSquadre();
  $("casa").value = p.casa; $("osp").value = p.trasferta;
  for (const k of ["q1", "qx", "q2", "qo", "qu"]) $(k).value = p[k] ? String(p[k]) : "";
  document.querySelectorAll(".partita").forEach(b => b.classList.toggle("sel", b.dataset.i === String(i)));
  calcola();
  $("mc").closest(".card").scrollIntoView({behavior: "smooth", block: "start"});
}

function avvio() {
  if (!DATI) { $("sub").textContent = "Dati mancanti: crea la pagina con calcolatore_corner.py"; return; }
  $("sub").textContent = `Modello corner dettagliato · ${Object.keys(DATI.campionati).length} campionati · aggiornato il ${DATI.aggiornato}`;
  $("camp").innerHTML = Object.keys(DATI.campionati).sort().map(n => `<option>${n}</option>`).join("");
  riempiSquadre();
  $("camp").addEventListener("change", () => { riempiSquadre(); calcola(); });
  for (const id of ["casa", "osp", "q1", "qx", "q2", "qo", "qu"]) {
    $(id).addEventListener("input", calcola); $(id).addEventListener("change", calcola);
  }
  if (DATI.prossime && DATI.prossime.length) {
    $("sez-prossime").hidden = false;
    $("n-prossime").textContent = `· ${DATI.prossime.length} nei prossimi 7 giorni`;
    const camps = [...new Set(DATI.prossime.map(p => p.campionato))].sort();
    $("filtro").innerHTML += camps.map(c => `<option>${esc(c)}</option>`).join("");
    $("cerca").addEventListener("input", disegnaLista);
    $("filtro").addEventListener("change", disegnaLista);
    $("lista").addEventListener("click", e => { const b = e.target.closest(".partita"); if (b) scegli(+b.dataset.i); });
    disegnaLista();
  }
  calcola();
}
avvio();
</script>
</body>
</html>
'''


def r_recente(prev, stat, camp, default=20.0):
    g = prev[(prev.statistica == stat) & (prev.campionato == camp)].dropna(subset=["r"])
    return float(g.r.iloc[-1]) if len(g) else default


def main():
    if not os.path.exists(mc.FILE_DATI) or not os.path.exists(FILE_PREV):
        sys.exit("Mancano i dati: lancia scarica_dati.py, modello.py e modello_corner.py")
    print("Alleno il modello corner su tutti i dati...")
    stato, bc, bt = mc.prepara_futuro()
    partite = pd.read_csv(mc.FILE_DATI)
    partite["stagione"] = partite.stagione.astype(str).str.zfill(4)
    prev = pd.read_csv(FILE_PREV)

    campionati = {}
    for camp, lg in sorted(stato.items()):
        if lg["n"] < 40:
            continue
        att = partite[partite.campionato == camp]
        ultima = att.stagione.max()
        attuali = sorted(set(att[att.stagione == ultima].casa) | set(att[att.stagione == ultima].trasferta))
        m = lg["m"]
        squadre = {}
        for nome in attuali:
            t = lg["sq"].get(nome)
            if t is None:
                continue
            squadre[nome] = {k: round(math.log(t[k].rapp()), 5) for k in ("cf", "ca", "tf", "ta")}
        campionati[camp] = {
            "lmc": math.log(m["cc"].s / m["cc"].w), "lmt": math.log(m["ct"].s / m["ct"].w),
            "r_tot": r_recente(prev, "corner", camp), "r_casa": r_recente(prev, "corner_casa", camp),
            "r_osp": r_recente(prev, "corner_ospite", camp), "squadre": squadre,
            "media_tot": round(m["cc"].s / m["cc"].w + m["ct"].s / m["ct"].w, 2)}
    prossime = []
    if os.path.exists("dati/partite_future.json"):
        with open("dati/partite_future.json") as f:
            prossime = [p for p in json.load(f)["partite"]
                        if p["campionato"] in campionati
                        and p["casa"] in campionati[p["campionato"]]["squadre"]
                        and p["trasferta"] in campionati[p["campionato"]]["squadre"]]
    dati = {"bc": list(map(float, bc)), "bt": list(map(float, bt)), "campionati": campionati,
            "aggiornato": datetime.now(ZoneInfo("Europe/Rome")).strftime("%d/%m/%Y %H:%M"),
            "prossime": prossime}

    html = TEMPLATE.replace("/*DATI*/null", json.dumps(dati, ensure_ascii=False))
    uscita = sys.argv[1] if len(sys.argv) > 1 else "calcolatore_corner.html"
    if os.path.dirname(uscita):
        os.makedirs(os.path.dirname(uscita), exist_ok=True)
    with open(uscita, "w") as f:
        f.write(html)
    print(f"Creato {uscita} ({len(campionati)} campionati, {len(prossime)} prossime partite).")


if __name__ == "__main__":
    main()
