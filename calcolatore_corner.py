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
from datetime import datetime, timedelta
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
  main { max-width: 1400px; margin: 0 auto; padding: 28px 20px 60px; }
  .layout { display: grid; grid-template-columns: minmax(0, 1fr) 400px; gap: 16px; align-items: start; }
  .lato-segn { position: sticky; top: 12px; max-height: calc(100vh - 24px); display: flex; flex-direction: column; margin: 0; }
  .lato-segn .prossime { overflow-y: auto; flex: 1; max-height: none; }
  .filtri { grid-template-columns: repeat(2, minmax(0, 1fr)) !important; }
  .mtabs { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-top: 10px; }
  .mtab { display: flex; flex-direction: column; gap: 2px; align-items: center; padding: 10px 6px; border-radius: 10px;
          border: 2px solid transparent; background: var(--accent-soft); color: var(--ink); font: inherit; cursor: pointer; min-height: 44px; }
  .mtab b { font-size: 15px; color: var(--accent); } .mtab span { font-size: 12px; color: var(--muted); }
  .mtab.sel { border-color: var(--accent); }
  .pinr { font-size: 14px; color: var(--ink); margin-top: 8px; padding: 6px 8px; border-radius: 8px;
          background: var(--bg); border: 1px solid var(--line); line-height: 1.35; }
  .pinr .tit { display: block; font-size: 12px; font-weight: 700; letter-spacing: .03em; color: var(--muted); text-transform: uppercase; }
  .pinr b { font-size: 16px; } .pinr.no { color: var(--muted); font-size: 12px; }
  details.bk { margin-top: 6px; font-size: 13px; }
  details.bk summary { cursor: pointer; color: var(--muted); list-style: none; padding: 4px 0; min-height: 28px; }
  details.bk summary::-webkit-details-marker { display: none; }
  details.bk summary::before { content: "▸ "; } details.bk[open] summary::before { content: "▾ "; }
  details.bk summary .ok { color: var(--accent); font-weight: 700; }
  .lato.dx details.bk summary { text-align: right; }
  .linea.liv-forte { background: #cfe8d6; box-shadow: inset 4px 0 0 #1f6b45; border-radius: 8px; }
  .linea.liv-buona { background: #e6f2e9; box-shadow: inset 4px 0 0 #5aa77a; border-radius: 8px; }
  .linea.liv-limite { background: #fbf1d6; box-shadow: inset 4px 0 0 #d9a520; border-radius: 8px; }
  .linea.liv-vicina { box-shadow: inset 4px 0 0 #c9c4b8; border-radius: 8px; }
  .lato.sel-forte .q, .lato.sel-buona .q { color: #1f6b45; }
  .badge-l { display: inline-block; margin-top: 4px; font-size: 12px; font-weight: 700; border-radius: 999px; padding: 2px 10px; }
  .badge-l.forte { background: #1f6b45; color: #fff; } .badge-l.buona { background: #5aa77a; color: #fff; }
  .badge-l.limite { background: #d9a520; color: #fff; } .badge-l.vicina { background: var(--line); color: var(--ink); }
  .linea.tre { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .legenda { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px 14px; margin: 0 0 12px; font-size: 12px; color: var(--muted); }
  .legenda .badge-l { margin: 0 4px 0 0; }
  @media (max-width: 600px) { .legenda { grid-template-columns: minmax(0, 1fr); } }
  @media (max-width: 600px) { .pinr { font-size: 12px; padding: 4px 6px; } .pinr b { font-size: 14px; } .pinr .tit { font-size: 11px; }
    details.bk { font-size: 12px; } }
  .h2h { width: 100%; border-collapse: collapse; font-size: 14px; font-variant-numeric: tabular-nums; }
  .h2h th { text-align: left; font-size: 12px; color: var(--muted); font-weight: 600; padding: 6px 4px; border-bottom: 1px solid var(--line); }
  .h2h td { padding: 8px 4px; border-bottom: 1px solid var(--line); text-align: left; }
  .h2h .n { text-align: right; } .h2h .su { color: var(--accent); font-weight: 700; } .h2h .giu { color: #b4532a; font-weight: 700; }
  .h2h-ris { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin-bottom: 12px; }
  .h2h-ris div { background: var(--bg); border: 1px solid var(--line); border-radius: 8px; padding: 8px; text-align: center; }
  .h2h-ris b { display: block; font-size: 20px; } .h2h-ris span { font-size: 12px; color: var(--muted); }
  @media (max-width: 600px) { .h2h .nasc { display: none; } }
  .tabs { display: flex; gap: 6px; margin-bottom: 10px; }
  .tab { flex: 1; padding: 9px 6px; border: 1px solid var(--line); border-radius: 8px; background: var(--bg);
         color: var(--ink); font: inherit; font-weight: 700; font-size: 14px; cursor: pointer; min-height: 44px; }
  .tab.sel { background: var(--accent); color: var(--card); border-color: var(--accent); }
  .tab small { font-weight: 400; }
  .giorno-s { font-size: 12px; font-weight: 700; color: var(--muted); padding: 10px 8px 4px; text-transform: capitalize; }
  .chk { display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--muted); grid-column: 1 / -1;
         text-transform: none; letter-spacing: 0; font-weight: 400; margin: 0; }
  .chk input { width: auto; }
  .book .no { opacity: .55; }
  @media (max-width: 1000px) {
    .layout { grid-template-columns: minmax(0, 1fr); }
    .lato-segn { position: static; max-height: none; order: -1; }
    .lato-segn .prossime { max-height: 60vh; }
  }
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
  .stat { text-align: center; padding: 14px 8px; border-radius: 10px; background: var(--accent-soft);
          border: 2px solid transparent; color: var(--ink); font: inherit; cursor: pointer; width: 100%; }
  .stat.sel { border-color: var(--accent); }
  .stat .v { font-size: 30px; font-weight: 700; color: var(--accent); font-variant-numeric: tabular-nums; }
  .stat .l { font-size: 13px; color: var(--muted); }
  .stat .t { font-size: 11px; color: var(--muted); margin-top: 2px; }
  .mercato-h { display: grid; grid-template-columns: 1fr 1.3fr 1fr; gap: 8px; font-size: 12px; font-weight: 600;
               color: var(--muted); padding: 0 4px 6px; border-bottom: 1px solid var(--line); }
  .mercato-h .c { text-align: center; } .mercato-h .d { text-align: right; }
  .linea { display: grid; grid-template-columns: 1fr 1.3fr 1fr; gap: 8px; align-items: center;
           padding: 10px 4px; border-bottom: 1px solid var(--line); }
  .linea.princ { background: var(--accent-soft); border-radius: 8px; }
  .lato .q { font-size: 20px; font-weight: 700; font-variant-numeric: tabular-nums; line-height: 1.1; }
  .lato .m { font-size: 13px; color: var(--muted); font-variant-numeric: tabular-nums; }
  .lato .m b { color: var(--ink); }
  .lato.dx { text-align: right; }
  .centro { text-align: center; }
  .centro .n { font-size: 17px; font-weight: 700; }
  .centro .tag { font-size: 11px; color: var(--accent); font-weight: 600; }
  .barra { display: flex; height: 22px; border-radius: 6px; overflow: hidden; margin-top: 4px; font-size: 12px;
           font-weight: 600; font-variant-numeric: tabular-nums; }
  .barra .o { background: var(--accent); color: var(--card); display: flex; align-items: center; padding-left: 6px; }
  .barra .u { background: var(--line); color: var(--ink); display: flex; align-items: center; justify-content: flex-end;
              padding-right: 6px; flex: 1; }
  @media (max-width: 680px) {
    .stats { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
    .stat { padding: 10px 4px; } .stat .v { font-size: 22px; } .stat .l { font-size: 12px; }
    .centro .n { font-size: 15px; } .lato .q { font-size: 18px; } .lato .m { font-size: 12px; }
    .linea, .mercato-h { grid-template-columns: 1fr 1.2fr 1fr; gap: 6px; }
    .ou { display: none; }
  }
  h2 { font-size: 16px; margin: 0 0 10px; }
  table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
  th, td { padding: 7px 8px; text-align: right; border-bottom: 1px solid var(--line); white-space: nowrap; }
  th:first-child, td:first-child { text-align: left; }
  th { font-size: 12px; color: var(--muted); font-weight: 600; }
  th.grp { text-align: center; border-bottom: none; padding-bottom: 0; }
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
  .segn { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px 12px; width: 100%; text-align: left;
          padding: 10px 8px; border: 0; border-bottom: 1px solid var(--line); background: none; color: var(--ink);
          font: inherit; cursor: pointer; min-height: 44px; }
  .segn:hover { background: var(--accent-soft); }
  .segn .g { font-weight: 700; } .segn .s { font-size: 13px; color: var(--muted); }
  .segn .d { font-weight: 700; color: var(--accent); text-align: right; font-variant-numeric: tabular-nums; }
  .segn .warn { font-size: 12px; }
  .filtri { grid-template-columns: repeat(4, minmax(0, 1fr)); margin-bottom: 8px; }
  @media (max-width: 680px) { .filtri { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  .badge { font-size: 12px; font-weight: 700; color: var(--card); background: var(--accent); border-radius: 999px; padding: 2px 8px; }
  .book { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 6px; font-size: 13px; font-variant-numeric: tabular-nums; }
  .lato.dx .book { justify-content: flex-end; }
  .book span { border: 1px solid var(--line); border-radius: 6px; padding: 2px 6px; color: var(--ink); background: var(--bg); }
  .book span b { font-weight: 400; color: var(--muted); font-size: 11px; margin-right: 3px; }
  .book .ok { color: var(--card); background: var(--accent); border-color: var(--accent); font-weight: 700; }
  .book .ok b { color: var(--card); }
  .riga-cerca > * { flex: 1 1 180px; }
  @media (max-width: 600px) { .p { display: none; } th, td { padding: 7px 5px; } }
  .scroll { overflow-x: auto; }
</style>
</head>
<body>
<main>
  <h1>Calcolatore corner</h1>
  <p class="sub" id="sub"></p>

  <div class="layout">
  <div class="col-main">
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
    <div class="grid g3 stats">
      <button class="stat" data-m="casa"><div class="v" id="mc">–</div><div class="l" id="mcl">Corner casa</div><div class="t">corner attesi</div></button>
      <button class="stat" data-m="osp"><div class="v" id="mt">–</div><div class="l" id="mtl">Corner ospite</div><div class="t">corner attesi</div></button>
      <button class="stat sel" data-m="tot"><div class="v" id="mtot">–</div><div class="l" id="mtotl">Corner totali</div><div class="t">corner attesi</div></button>
    </div>
    <div class="mtabs">
      <button class="mtab" data-m="1x2"><b>1X2 corner</b><span id="m1x2">chi batte più corner</span></button>
      <button class="mtab" data-m="hcp"><b>Handicap corner</b><span id="mhcp">differenza corner</span></button>
    </div>
    <p class="hint" id="info"></p>
  </section>

  <section class="card" id="sez-mercato">
    <h2 id="titolo-mercato"></h2>
    <p class="hint" style="margin:0 0 12px">Per ogni esito: in grande la <b>quota reale del modello</b>; nel riquadro <b>Pinnacle</b> la quota reale senza margine e il <b>"gioca da"</b> (reale + i filtri scelti). Apri <b>Bookmaker</b> per Snai, Eurobet, Goldbet e Betaland: in verde quelle sopra "gioca da".</p>
    <div class="mercato-h" id="testa-m"><span>OVER</span><span class="c">LINEA · PROBABILITÀ</span><span class="d">UNDER</span></div>
    <div id="righe"></div>
  </section>

  <section class="card" id="sez-h2h" hidden>
    <h2>Scontri diretti <small>ultimi 2 anni</small></h2>
    <div id="h2h"></div>
  </section>

  <section class="card note">
    <p style="margin:0 0 6px"><strong>Come si usa:</strong> se la quota di un bookmaker è uguale o superiore a "gioca da", secondo il modello c'è valore.</p>
    <p class="warn" style="margin:0">Nel backtest le quote reali di questo modello sono risultate precise <em>quanto</em> quelle dei bookmaker, non di più. Usalo in prova, senza soldi, e annota le quote trovate.</p>
  </section>
  </div>
  <aside class="card lato-segn" id="sez-segn" hidden>
    <div class="tabs">
      <button class="tab sel" data-v="pinnacle">Pinnacle <small id="n-pin"></small></button>
      <button class="tab" data-v="modello">Modello <small id="n-segn"></small></button>
      <button class="tab" data-v="betaland">Betaland <small id="n-bl"></small></button>
    </div>
    <p class="hint" id="spiega-segn" style="margin:0 0 8px"></p>
    <p class="hint" id="info-betaland" style="margin:0 0 8px"></p>
    <div class="grid filtri">
      <div><label for="f-diff">Vantaggio minimo</label><select id="f-diff">
        <option value="0.05">+0,05</option><option value="0.10">+0,10</option><option value="0.15" selected>+0,15</option>
        <option value="0.20">+0,20</option><option value="0.25">+0,25</option><option value="0.30">+0,30</option>
        <option value="0.40">+0,40</option><option value="0.50">+0,50</option></select></div>
      <div><label for="f-ev">Valore minimo %</label><select id="f-ev">
        <option value="0">nessuno</option><option value="5">+5%</option><option value="8" selected>+8%</option>
        <option value="10">+10%</option><option value="15">+15%</option><option value="20">+20%</option></select></div>
      <div><label for="f-qmin">Quota min</label><input id="f-qmin" inputmode="decimal" placeholder="es. 1.70"></div>
      <div><label for="f-qmax">Quota max</label><input id="f-qmax" inputmode="decimal" placeholder="es. 2.40"></div>
      <div><label for="f-merc">Mercato</label><select id="f-merc"><option value="">Tutti</option>
        <option value="corner">Corner totali</option><option value="corner_casa">Corner casa</option><option value="corner_ospite">Corner ospite</option>
        <option value="corner_1x2">1X2 corner</option><option value="corner_hcp">Handicap corner</option></select></div>
      <div><label for="f-lato">Over / Under</label><select id="f-lato"><option value="">Entrambi</option>
        <option value="over">Solo Over</option><option value="under">Solo Under</option></select></div>
      <div><label for="f-book">Bookmaker</label><select id="f-book"><option value="">Tutti</option>
        <option value="snai.it">Snai</option><option value="eurobet.it">Eurobet</option><option value="goldbet.it">Goldbet</option><option value="betaland.it">Betaland</option></select></div>
      <div><label for="f-camp">Campionato</label><select id="f-camp"><option value="">Tutti</option></select></div>
      <div><label for="f-dist">Linea vicina agli attesi</label><select id="f-dist">
        <option value="1">entro ±1 corner</option><option value="1.5">entro ±1,5 corner</option>
        <option value="2">entro ±2 corner</option><option value="99" selected>tutte</option></select></div>
      <label class="chk"><input type="checkbox" id="f-anom"> Mostra anche errori enormi (valore oltre +40%, quasi sempre dati sbagliati)</label>
    </div>
    <p class="hint" id="riep-segn" style="margin:10px 0 0"></p>
    <div class="prossime" id="lista-segn"></div>
  </aside>

  </div>
</main>

<script>
const DATI = /*DATI*/null;
let DIFF = 0.15, EV = 0.08;
const giocaDa = r => Math.max(r + DIFF, r * (1 + EV));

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

let mercato = "tot", ultimo = null, attuale = null;
const BOOK = {"snai.it": "Snai", "eurobet.it": "Eurobet", "goldbet.it": "Goldbet", "betaland.it": "Betaland"};
const PIN = "pinnacle+30";
const CHIAVE_M = {tot: "corner", casa: "corner_casa", osp: "corner_ospite", "1x2": "corner_1x2", hcp: "corner_hcp"};
const LIVELLI = ["", "vicina", "limite", "buona", "forte"];
const NOME_LIV = {forte: "★ Forte", buona: "Buona", limite: "Al limite", vicina: "Da controllare"};
function lineaDati(key) {
  return attuale === null ? null : DATI.prossime[attuale].corner?.[CHIAVE_M[mercato]]?.[key] || null;
}
function pinReale(key, lato) {
  const l = lineaDati(key);
  if (!l) return null;
  const q = Object.fromEntries(Object.entries(l).map(([k, v]) => [k, v?.[PIN]]).filter(([, v]) => v > 1));
  const servono = ["1", "X", "2"].some(k => k in l) ? 3 : 2;
  if (Object.keys(q).length < servono || !q[lato]) return null;
  const tot = Object.values(q).reduce((a, v) => a + 1 / v, 0);
  return 1 / ((1 / q[lato]) / tot);
}
// un lato di una linea: quota reale del modello, Pinnacle, bookmaker in tendina e livello di interesse
function lato(key, latoK, pMod, alLimite, dx) {
  const qm = 1 / pMod, pr = pinReale(key, latoK), rif = pr || qm, soglia = giocaDa(rif);
  const q = (lineaDati(key) || {})[latoK] || {};
  const bk = Object.keys(BOOK).filter(b => q[b] > 1);
  const best = bk.length ? bk.reduce((a, b) => q[b] > q[a] ? b : a) : null;
  let liv = "";
  if (best) {
    const v = q[best];
    if (v >= soglia) liv = alLimite ? "limite" : (pr && v * pMod - 1 > 0) || !pr ? "buona" : "limite";
    if (liv === "buona" && pr && v * pMod - 1 > 0 && !alLimite) liv = "forte";
    if (!liv && v >= rif * 0.97) liv = "vicina";
  }
  const pin = attuale === null ? "" : pr
    ? `<div class="pinr"><span class="tit">Pinnacle</span>quota ${f2(q[PIN])} → reale <b>${f2(pr)}</b><br>gioca da <b>${f2(soglia)}</b></div>`
    : `<div class="pinr no">Pinnacle: nessuna quota</div>`;
  const chips = Object.keys(BOOK).map(b => q[b] ? `<span class="${q[b] >= soglia ? "ok" : ""}"><b>${BOOK[b]}</b>${f2(q[b])}</span>`
                                                : `<span class="no"><b>${BOOK[b]}</b>–</span>`).join("");
  const sommario = best ? `Bookmaker · migliore <span class="${q[best] >= soglia ? "ok" : ""}">${BOOK[best]} ${f2(q[best])}${q[best] >= soglia ? " ✓" : ""}</span>`
                        : "Bookmaker · nessuna quota";
  const books = attuale === null ? "" : `<details class="bk"><summary>${sommario}</summary><div class="book">${chips}</div></details>`;
  return {liv, html: `<div class="lato ${dx ? "dx" : ""} ${liv ? "sel-" + liv : ""}"><div class="q">${f2(qm)}</div>
    <div class="m">modello · gioca da <b>${f2(giocaDa(qm))}</b></div>${pin}${books}</div>`};
}
const piu = (a, b) => LIVELLI.indexOf(a) >= LIVELLI.indexOf(b) ? a : b;
function badge(liv) { return liv ? `<div class="badge-l ${liv}">${NOME_LIV[liv]}</div>` : ""; }
function nbPmf(mu, r, kmax = 45) {
  const p = r / (r + mu), out = [];
  for (let k = 0; k < kmax; k++) out.push(Math.exp(lgamma(k + r) - lgamma(r) - lgamma(k + 1) + r * Math.log(p) + k * Math.log(1 - p)));
  return out;
}
function righe(mu, r) {
  const base = Math.round(mu) + 0.5;
  const linee = [-3, -2, -1, 0, 1, 2, 3].map(d => base + d).filter(x => x > 0);
  const princ = linee.reduce((a, L) => Math.abs(pOver(L, mu, r) - 0.5) < Math.abs(pOver(a, mu, r) - 0.5) ? L : a, linee[0]);
  return linee.map(L => {
    const po = pOver(L, mu, r), pu = 1 - po, n = L.toFixed(1).replace(".", ","), key = L.toFixed(1);
    const wo = Math.max(Math.min(Math.round(po * 100), 92), 8), limite = Math.abs(mu - L) < 0.6;
    const o = lato(key, "over", po, limite, false), u = lato(key, "under", pu, limite, true), liv = piu(o.liv, u.liv);
    return `<div class="linea ${L === princ ? "princ" : ""} ${liv ? "liv-" + liv : ""}">
      ${o.html}
      <div class="centro"><div class="n"><span class="ou">Over / Under </span>${n}</div>${L === princ ? `<div class="tag">linea principale</div>` : ""}
        <div class="barra"><span class="o" style="width:${wo}%">${Math.round(po * 100)}%</span><span class="u">${Math.round(pu * 100)}%</span></div>${badge(liv)}</div>
      ${u.html}
    </div>`;
  }).join("");
}
function righeHcp(u) {
  const pc = nbPmf(u.muC, u.c.r_casa), pt = nbPmf(u.muT, u.c.r_osp), d = u.muC - u.muT;
  const pCasa = h => { let s = 0; for (let a = 0; a < pc.length; a++) for (let b = 0; b < pt.length; b++) if (a + h > b) s += pc[a] * pt[b]; return Math.min(Math.max(s, 1e-4), 1 - 1e-4); };
  const base = -Math.round(d) + 0.5;
  const disp = Object.keys((attuale !== null && DATI.prossime[attuale].corner?.corner_hcp) || {}).map(Number);
  const linee = [...new Set([-2, -1, 0, 1, 2].map(x => base + x).concat(disp.filter(h => Math.abs(h - base) <= 3)))].sort((a, b) => a - b);
  const casa = $("casa").value, osp = $("osp").value, sg = h => (h > 0 ? "+" : "") + String(h).replace(".", ",");
  return linee.map(h => {
    const p = pCasa(h), key = h.toFixed(1), limite = Math.abs(d + h) < 0.6;
    const a = lato(key, "casa", p, limite, false), b = lato(key, "ospite", 1 - p, limite, true), liv = piu(a.liv, b.liv);
    const w = Math.max(Math.min(Math.round(p * 100), 92), 8);
    return `<div class="linea ${liv ? "liv-" + liv : ""}">${a.html}
      <div class="centro"><div class="n">Handicap ${sg(h)}</div><div class="tag">${esc(casa)} ${sg(h)} · ${esc(osp)} ${sg(-h)}</div>
        <div class="barra"><span class="o" style="width:${w}%">${Math.round(p * 100)}%</span><span class="u">${Math.round((1 - p) * 100)}%</span></div>${badge(liv)}</div>
      ${b.html}</div>`;
  }).join("");
}
function righe1x2(u) {
  const pc = nbPmf(u.muC, u.c.r_casa), pt = nbPmf(u.muT, u.c.r_osp);
  let p1 = 0, px = 0;
  for (let a = 0; a < pc.length; a++) for (let b = 0; b < pt.length; b++) { if (a > b) p1 += pc[a] * pt[b]; else if (a === b) px += pc[a] * pt[b]; }
  const p2 = Math.max(1 - p1 - px, 1e-4);
  const x = [["1", p1, `1 · ${$("casa").value}`], ["X", px, "X · stesso numero"], ["2", p2, `2 · ${$("osp").value}`]].map(([k, pr, nome]) => {
    const l = lato("0.0", k, pr, false, false);
    return {liv: l.liv, html: `<div><div class="n" style="font-weight:700;text-align:center">${esc(nome)}</div>
      <div style="text-align:center;font-size:12px;color:var(--muted)">probabilità ${Math.round(pr * 100)}%</div>${badge(l.liv)}${l.html}</div>`};
  });
  const liv = x.reduce((a, b) => piu(a, b.liv), "");
  return `<p class="hint" style="margin:0 0 10px">Quale squadra batte più corner (X = stesso numero). Attesi ${f2(u.muC)} contro ${f2(u.muT)}.</p>
    <div class="linea tre ${liv ? "liv-" + liv : ""}">${x.map(v => v.html).join("")}</div>`;
}
function mostraH2H() {
  const sez = $("sez-h2h");
  if (attuale === null) { sez.hidden = true; return; }
  const p = DATI.prossime[attuale], h = p.h2h || [];
  sez.hidden = false;
  if (!h.length) { $("h2h").innerHTML = `<div class="h2h-ris"><div><b>No data</b><span>attesi da scontri diretti</span></div></div>
    <p class="hint">Nessuno scontro diretto negli ultimi 2 anni.</p>`; return; }
  const media = a => a.length ? a.reduce((x, y) => x + y, 0) / a.length : null;
  const tot = h.map(x => x.cc + x.ct), att = h.filter(x => x.attesi !== null);
  const diff = att.length ? media(att.map(x => x.cc + x.ct - x.attesi)) : null;
  const diCasa = h.map(x => x.casa === p.casa ? x.cc : x.ct), diOsp = h.map(x => x.casa === p.trasferta ? x.cc : x.ct);
  const linea = ultimo ? Math.floor(ultimo.muC + ultimo.muT) + 0.5 : null;
  // attesi con scontri diretti = attesi di oggi + scostamento medio negli scontri diretti,
  // pesato per il numero di partite (6 partite = metà dello scostamento, per non esagerare col caso)
  const conAtt = h.filter(x => x.att_c !== null && x.att_t !== null);
  const peso = conAtt.length / (conAtt.length + 6);
  const scost = sel => conAtt.length ? media(conAtt.map(sel)) : 0;
  const sC = scost(x => x.casa === p.casa ? x.cc - x.att_c : x.ct - x.att_t);
  const sT = scost(x => x.casa === p.trasferta ? x.cc - x.att_c : x.ct - x.att_t);
  const hC = ultimo ? Math.max(0, ultimo.muC + peso * sC) : null, hT = ultimo ? Math.max(0, ultimo.muT + peso * sT) : null;
  const box = (v, m, nome) => `<div><b>${v === null ? "No data" : f2(v)}</b><span>${esc(nome)}<br>modello ${m === null ? "–" : f2(m)}</span></div>`;
  const attesiH2H = conAtt.length && ultimo ? `<h3 style="margin:0 0 8px;font-size:15px">Attesi con scontri diretti</h3>
    <div class="h2h-ris">${box(hC, ultimo.muC, p.casa)}${box(hT, ultimo.muT, p.trasferta)}${box(hC + hT, ultimo.muC + ultimo.muT, "Totale")}</div>
    <p class="hint" style="margin:-4px 0 12px">Attesi del modello corretti con quanto, negli scontri diretti, le squadre sono andate sopra o sotto gli attesi di allora. Con ${conAtt.length} partite la correzione pesa il ${Math.round(peso * 100)}%.</p>`
    : `<div class="h2h-ris"><div><b>No data</b><span>attesi da scontri diretti</span></div></div>`;
  const sopra = linea ? tot.filter(t => t > linea).length : null;
  $("h2h").innerHTML = attesiH2H + `<div class="h2h-ris">
      <div><b>${f2(media(tot))}</b><span>corner totali in media (${h.length} partite)</span></div>
      <div><b class="${diff > 0 ? "su" : "giu"}">${diff === null ? "–" : (diff > 0 ? "+" : "") + f2(diff)}</b><span>rispetto agli attesi di allora</span></div>
      <div><b>${linea ? `${sopra}/${h.length}` : "–"}</b><span>${linea ? `sopra ${String(linea).replace(".", ",")} (linea di oggi)` : ""}</span></div>
    </div>
    <p class="hint" style="margin:0 0 8px">Media corner di <b>${esc(p.casa)}</b>: ${f2(media(diCasa))} · di <b>${esc(p.trasferta)}</b>: ${f2(media(diOsp))}. Oggi il modello si aspetta ${ultimo ? f2(ultimo.muC) + " e " + f2(ultimo.muT) : "–"}.</p>
    <table class="h2h"><tr><th>Data</th><th>Partita</th><th class="n">Corner</th><th class="n">Totale</th><th class="n nasc">Attesi allora</th></tr>
    ${h.map(x => {
      const t = x.cc + x.ct, d = x.attesi === null ? null : t - x.attesi;
      return `<tr><td>${x.data.split("-").reverse().join("/")}</td><td>${esc(x.casa)} - ${esc(x.trasferta)}</td>
        <td class="n">${x.cc} - ${x.ct}</td><td class="n ${d === null ? "" : d > 0 ? "su" : "giu"}">${t}</td>
        <td class="n nasc">${x.attesi === null ? "–" : f2(x.attesi)}</td></tr>`;
    }).join("")}</table>
    <p class="hint" style="margin:8px 0 0">Solo da leggere: il modello non usa questi dati. Con 2–6 partite il caso pesa molto: usali come conferma, non come motivo per giocare.</p>`;
}

function mostraMercato() {
  mostraH2H();
  if (!ultimo) return;
  const u = ultimo, c = u.c;
  const leg = `<div class="legenda">
    <span><span class="badge-l forte">★ Forte</span> valore su Pinnacle e sul modello, lontano dagli attesi</span>
    <span><span class="badge-l buona">Buona</span> sopra "gioca da"</span>
    <span><span class="badge-l limite">Al limite</span> sopra "gioca da", ma vicina agli attesi o modello contrario</span>
    <span><span class="badge-l vicina">Da controllare</span> quasi sopra: guarda Betaland</span></div>`;
  if (mercato === "1x2" || mercato === "hcp") {
    $("titolo-mercato").innerHTML = mercato === "1x2" ? `1X2 corner <small>· ${esc($("casa").value)} ${f2(u.muC)} - ${f2(u.muT)} ${esc($("osp").value)}</small>`
      : `Handicap corner <small>· differenza attesa ${(u.muC - u.muT > 0 ? "+" : "") + f2(u.muC - u.muT)} per ${esc($("casa").value)}</small>`;
    $("righe").innerHTML = leg + (mercato === "1x2" ? righe1x2(u) : righeHcp(u));
    $("testa-m").innerHTML = mercato === "1x2" ? "" : `<span>${esc($("casa").value)} CON HANDICAP</span><span class="c">LINEA · PROBABILITÀ</span><span class="d">${esc($("osp").value)}</span>`;
  } else {
    const conf = {tot: ["Corner totali", u.tot, c.r_tot], casa: [`Corner ${$("casa").value} (squadra di casa)`, u.muC, c.r_casa],
                  osp: [`Corner ${$("osp").value} (squadra ospite)`, u.muT, c.r_osp]}[mercato];
    $("titolo-mercato").innerHTML = `${esc(conf[0])} <small>· attesi ${f2(conf[1])}</small>`;
    $("righe").innerHTML = leg + righe(conf[1], conf[2]);
    $("testa-m").innerHTML = `<span>OVER</span><span class="c">LINEA · PROBABILITÀ</span><span class="d">UNDER</span>`;
  }
  document.querySelectorAll("[data-m]").forEach(b => b.classList.toggle("sel", b.dataset.m === mercato));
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
  ultimo = {c, tot, muC, muT};
  mostraMercato();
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
    const idx = DATI.prossime.indexOf(p), ns = segnCorrenti.filter(x => x.i === idx).length;
    html += `<button class="partita" data-i="${idx}"><span class="ora">${ora}</span>
      <span class="nome">${esc(p.nome)}</span>${ns ? `<span class="badge">${ns}</span>` : ""}<span class="camp">${esc(p.campionato)}</span></button>`;
  });
  $("lista").innerHTML = html || `<p class="hint">Nessuna partita trovata.</p>`;
}
const NOME_M = {corner: "Corner totali", corner_casa: "Corner casa", corner_ospite: "Corner ospite",
                corner_1x2: "1X2 corner", corner_hcp: "Handicap corner"};
const M_DA_CHIAVE = {corner: "tot", corner_casa: "casa", corner_ospite: "osp", corner_1x2: "1x2", corner_hcp: "hcp"};
function etichetta(x, p) {
  const sg = h => (h > 0 ? "+" : "") + String(h).replace(".", ",");
  if (x.mercato === "corner_1x2") return `${x.lato} · ${x.lato === "1" ? p.casa + " più corner" : x.lato === "2" ? p.trasferta + " più corner" : "stesso numero di corner"}`;
  if (x.mercato === "corner_hcp") { const h = parseFloat(x.linea); return x.lato === "casa" ? `${p.casa} ${sg(h)} corner` : `${p.trasferta} ${sg(-h)} corner`; }
  return `${x.lato === "over" ? "Over" : "Under"} ${x.linea.replace(".", ",")}`;
}
const FILTRI = ["f-diff", "f-ev", "f-qmin", "f-qmax", "f-merc", "f-lato", "f-book", "f-camp", "f-dist", "f-anom"];
function leggiFiltri() {
  const n = id => { const v = parseFloat(String($(id).value).replace(",", ".")); return isFinite(v) ? v : null; };
  return {diff: parseFloat($("f-diff").value), ev: parseFloat($("f-ev").value) / 100, qmin: n("f-qmin"), qmax: n("f-qmax"), merc: $("f-merc").value,
          lato: $("f-lato").value, book: $("f-book").value, camp: $("f-camp").value,
          dist: parseFloat($("f-dist").value), anom: $("f-anom").checked};
}
let vista = "pinnacle";
function filtroBase(x, f) {
  return (!f.merc || x.mercato === f.merc) && (!f.lato || x.lato === f.lato) &&
    (!f.camp || x.campionato === f.camp) && x.dist <= f.dist + 1e-9;
}
const passa = (x, f) => x.diff >= f.diff - 1e-9 && x.quota / x.reale - 1 >= f.ev - 1e-9;
const ordina = el => el.slice().sort((a, b) => a.inizio.localeCompare(b.inizio) || b.diff - a.diff);
function segnFiltrate(metodo) {
  const f = leggiFiltri();
  return ordina((DATI.segnalazioni || []).filter(x => (x.metodo || "modello") === metodo && filtroBase(x, f) && passa(x, f) &&
    (f.qmin === null || x.quota >= f.qmin) && (f.qmax === null || x.quota <= f.qmax) &&
    (!f.book || x.bookmaker === f.book) && (f.anom || x.quota / x.reale - 1 <= 0.4)));
}
function daControllare() {
  // linee in cui nessun bookmaker ha valore, ma il migliore è vicino alla quota reale:
  // Betaland, che spesso paga di più, potrebbe superare "gioca da"
  const f = leggiFiltri(), gruppi = new Map();
  const conPin = new Set((DATI.segnalazioni || []).filter(x => x.metodo === "pinnacle").map(x => `${x.i}|${x.mercato}|${x.linea}|${x.lato}`));
  for (const x of DATI.segnalazioni || []) {
    if (!filtroBase(x, f)) continue;
    const k = `${x.i}|${x.mercato}|${x.linea}|${x.lato}`;
    if ((x.metodo || "modello") !== (conPin.has(k) ? "pinnacle" : "modello")) continue;
    const g = gruppi.get(k);
    if (!g) gruppi.set(k, {...x, quote: {[x.bookmaker]: x.quota}, ok: passa(x, f)});
    else { g.quote[x.bookmaker] = x.quota; g.ok = g.ok || passa(x, f); if (x.quota > g.quota) Object.assign(g, {quota: x.quota, bookmaker: x.bookmaker}); }
  }
  return ordina([...gruppi.values()].filter(g => {
    const soglia = Math.max(g.reale + f.diff, g.reale * (1 + f.ev));
    g.soglia = soglia;
    return !g.ok && !g.quote["betaland.it"] && (f.qmin === null || soglia >= f.qmin) && (f.qmax === null || soglia <= f.qmax);
  }));
}
function disegnaSegnalazioni() {
  DIFF = parseFloat($("f-diff").value); EV = parseFloat($("f-ev").value) / 100;
  const pinL = segnFiltrate("pinnacle"), val = segnFiltrate("modello"), bl = daControllare();
  $("n-pin").textContent = `· ${pinL.length}`; $("n-segn").textContent = `· ${val.length}`; $("n-bl").textContent = `· ${bl.length}`;
  const el = vista === "pinnacle" ? pinL : vista === "modello" ? val : bl;
  $("spiega-segn").innerHTML = vista === "pinnacle"
    ? "<b>Metodo principale.</b> Quota reale = quota Pinnacle senza margine. Un bookmaker italiano paga più della reale di almeno il vantaggio minimo <b>e</b> del valore minimo %. Solo partite e linee che Pinnacle quota."
    : vista === "modello"
    ? "Quota reale = il nostro modello statistico. Nei backtest il modello da solo non ha battuto i bookmaker: usalo come secondo parere."
    : "Nessun bookmaker ha valore, ma il migliore è vicino alla quota reale (Pinnacle se c'è, altrimenti modello). Apri Betaland: se paga almeno <b>gioca da</b>, c'è valore.";
  $("riep-segn").textContent = el.length ? "" : "Nessuna linea con questi filtri.";
  let giornoPrec = "";
  $("lista-segn").innerHTML = el.map((x, k) => {
    const d = new Date(x.inizio), p = DATI.prossime[x.i];
    const giorno = `${GIORNI[d.getDay()]} ${d.getDate()}/${d.getMonth() + 1}`;
    const testa = giorno !== giornoPrec ? `<div class="giorno-s">${giorno}</div>` : ""; giornoPrec = giorno;
    const quando = `${GIORNI[d.getDay()].slice(0, 3)} ${d.getDate()}/${d.getMonth() + 1} ${d.toLocaleTimeString("it-IT", {hour: "2-digit", minute: "2-digit"})}`;
    const squadra = x.mercato === "corner_casa" ? ` (${p.casa})` : x.mercato === "corner_ospite" ? ` (${p.trasferta})` : "";
    return testa + `<button class="segn" data-k="${k}">
      <span><span class="g">${esc(etichetta(x, p))} · ${NOME_M[x.mercato]}${esc(squadra)}</span><br>
      <span class="s">${quando.split(" ").pop()} · ${esc(x.partita)} · ${esc(x.campionato)}</span><br>
      <span class="s">${x.metodo === "pinnacle" ? "reale Pinnacle" : "quota reale"} ${f2(x.reale)}${x.attesi === null ? "" : x.mercato === "corner_hcp" ? ` · differenza attesa ${(x.attesi > 0 ? "+" : "") + f2(x.attesi)}` : ` · corner attesi ${f2(x.attesi)}`}</span></span>
      ${vista !== "betaland" ? `<span class="d">${BOOK[x.bookmaker] || esc(x.bookmaker)} ${f2(x.quota)}<br>
      <span class="s">+${f2(x.diff)} · valore +${Math.round((x.quota / x.reale - 1) * 100)}%</span>${x.sospetta ? `<br><span class="warn">controlla la linea</span>` : ""}</span>`
      : `<span class="d">Betaland da ${f2(x.soglia)}<br><span class="s">miglior: ${BOOK[x.bookmaker] || esc(x.bookmaker)} ${f2(x.quota)}</span></span>`}
    </button>`;
  }).join("");
  segnCorrenti = pinL.concat(val); vistaCorrente = el;
  if (DATI.prossime && DATI.prossime.length) disegnaLista();
  mostraMercato();
}
let segnCorrenti = [], vistaCorrente = [];
function avviaSegnalazioni() {
  if (!(DATI.segnalazioni || []).length) return;
  $("sez-segn").hidden = false;
  if (DATI.betaland) {
    const d = new Date(DATI.betaland);
    $("info-betaland").innerHTML = `Quote Betaland lette alle <b>${d.toLocaleTimeString("it-IT", {hour: "2-digit", minute: "2-digit"})}</b> del ${d.getDate()}/${d.getMonth() + 1}: ricontrolla la quota prima di giocare.`;
  } else $("info-betaland").textContent = "Quote Betaland non disponibili: lancia betaland.py sul Mac.";
  const camps = [...new Set(DATI.segnalazioni.map(x => x.campionato))].sort();
  $("f-camp").innerHTML += camps.map(c => `<option>${esc(c)}</option>`).join("");
  try {
    const salvati = JSON.parse(localStorage.getItem("filtri-corner") || "{}");
    for (const id of FILTRI) if (salvati[id] !== undefined) { if (id === "f-anom") $(id).checked = salvati[id]; else $(id).value = salvati[id]; }
  } catch (e) {}
  for (const id of FILTRI) $(id).addEventListener(id.startsWith("f-q") ? "input" : "change", () => {
    try { localStorage.setItem("filtri-corner", JSON.stringify(Object.fromEntries(FILTRI.map(i => [i, i === "f-anom" ? $(i).checked : $(i).value])))); } catch (e) {}
    disegnaSegnalazioni();
  });
  $("lista-segn").addEventListener("click", e => {
    const b = e.target.closest(".segn"); if (!b) return;
    const x = vistaCorrente[+b.dataset.k]; scegli(x.i, M_DA_CHIAVE[x.mercato]);
  });
  document.querySelectorAll(".tab").forEach(t => t.addEventListener("click", () => {
    vista = t.dataset.v;
    document.querySelectorAll(".tab").forEach(u => u.classList.toggle("sel", u === t));
    disegnaSegnalazioni();
  }));
  disegnaSegnalazioni();
}

function scegli(i, m) {
  const p = DATI.prossime[i];
  if (m) mercato = m;
  $("camp").value = p.campionato; riempiSquadre();
  $("casa").value = p.casa; $("osp").value = p.trasferta;
  for (const k of ["q1", "qx", "q2", "qo", "qu"]) $(k).value = p[k] ? String(p[k]) : "";
  document.querySelectorAll(".partita").forEach(b => b.classList.toggle("sel", b.dataset.i === String(i)));
  calcola();
  attuale = i; mostraMercato();
  $("mc").closest(".card").scrollIntoView({behavior: "smooth", block: "start"});
}

function avvio() {
  if (!DATI) { $("sub").textContent = "Dati mancanti: crea la pagina con calcolatore_corner.py"; return; }
  $("sub").textContent = `Modello corner dettagliato · ${Object.keys(DATI.campionati).length} campionati · aggiornato il ${DATI.aggiornato}`;
  $("camp").innerHTML = Object.keys(DATI.campionati).sort().map(n => `<option>${n}</option>`).join("");
  riempiSquadre();
  $("camp").addEventListener("change", () => { attuale = null; riempiSquadre(); calcola(); });
  for (const id of ["casa", "osp"]) $(id).addEventListener("change", () => { attuale = null; calcola(); });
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
    avviaSegnalazioni();
  }
  document.querySelectorAll("[data-m]").forEach(b => b.addEventListener("click", () => { mercato = b.dataset.m; mostraMercato(); }));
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


GIORNI_H2H = 730      # scontri diretti degli ultimi 2 anni


def aggiungi_scontri_diretti(prossime, partite, prev):
    """Per ogni prossima partita: gli scontri diretti delle ultime stagioni, con i corner
    reali e i corner che il modello si aspettava allora (solo da leggere: il modello non li usa)."""
    limite = (datetime.now() - timedelta(days=GIORNI_H2H)).strftime("%Y-%m-%d")
    recenti = partite[partite.data.astype(str) >= limite]
    attesi = prev[prev.statistica == "corner"][["data", "casa", "trasferta", "mu", "mu_c", "mu_t"]]
    recenti = recenti.merge(attesi, on=["data", "casa", "trasferta"], how="left")
    for p in prossime:
        a, b = p["casa"], p["trasferta"]
        h = recenti[((recenti.casa == a) & (recenti.trasferta == b)) | ((recenti.casa == b) & (recenti.trasferta == a))]
        h = h.dropna(subset=["corner_c", "corner_t"]).sort_values("data", ascending=False).head(6)
        p["h2h"] = [{"data": str(r.data)[:10], "casa": r.casa, "trasferta": r.trasferta,
                     "cc": int(r.corner_c), "ct": int(r.corner_t),
                     "attesi": None if pd.isna(r.mu) else round(float(r.mu), 2),
                     "att_c": None if pd.isna(r.mu_c) else round(float(r.mu_c), 2),
                     "att_t": None if pd.isna(r.mu_t) else round(float(r.mu_t), 2)} for r in h.itertuples()]


DIFF = 0.15
NOMI_MERCATO = {"corner": "Corner totali", "corner_casa": "Corner squadra casa", "corner_ospite": "Corner squadra ospite"}


def nb_over(linea, mu, r):
    p = r / (r + mu)
    cdf = sum(math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1)
                       + r * math.log(p) + k * math.log(1 - p)) for k in range(int(math.floor(linea)) + 1))
    return min(max(1 - cdf, 0.0001), 0.9999)


PIN = "pinnacle+30"


def prob_pinnacle(lati):
    """Probabilità senza margine dalle quote Pinnacle di tutti gli esiti della stessa linea."""
    q = {lato: (v or {}).get(PIN) for lato, v in lati.items()}
    q = {k: v for k, v in q.items() if v and v > 1}
    attesi = 3 if set(lati) & {"1", "X", "2"} else 2
    if len(q) < attesi:
        return None
    tot = sum(1 / v for v in q.values())
    return {k: (1 / v) / tot for k, v in q.items()}


def nb_pmf(mu, r, kmax=45):
    p = r / (r + mu)
    return [math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1)
                     + r * math.log(p) + k * math.log(1 - p)) for k in range(kmax)]


def prob_modello(merc, linea, mc_, rc, mt_, rt):
    """Probabilità del modello per ogni esito della linea."""
    if merc in ("corner", "corner_casa", "corner_ospite"):
        mu, r = {"corner": (mc_ + mt_, None), "corner_casa": (mc_, rc), "corner_ospite": (mt_, rt)}[merc]
        return None if r is None else {"over": nb_over(linea, mu, r), "under": 1 - nb_over(linea, mu, r)}
    pc, pt = nb_pmf(mc_, rc), nb_pmf(mt_, rt)
    if merc == "corner_1x2":
        p1 = sum(pc[a] * pt[b] for a in range(len(pc)) for b in range(len(pt)) if a > b)
        px = sum(pc[a] * pt[a] for a in range(min(len(pc), len(pt))))
        return {"1": p1, "X": px, "2": max(1 - p1 - px, 1e-4)}
    if merc == "corner_hcp":
        pcasa = sum(pc[a] * pt[b] for a in range(len(pc)) for b in range(len(pt)) if a + linea > b)
        return {"casa": pcasa, "ospite": 1 - pcasa}
    return None


def trova_segnalazioni(prossime, campionati, stato, bc, bt):
    """Linee in cui un bookmaker italiano paga più della quota reale.
    Due metodi: 'pinnacle' (quota reale = Pinnacle senza margine) e 'modello' (il nostro modello)."""
    import numpy as np
    out = []
    for i, p in enumerate(prossime):
        if not p.get("corner"):
            continue
        mod = None
        c = campionati.get(p["campionato"])
        if c is not None:
            p1, p2, pg = 0.45, 0.28, 0.55
            if p.get("q1") and p.get("qx") and p.get("q2"):
                s_ = 1 / p["q1"] + 1 / p["qx"] + 1 / p["q2"]
                p1, p2 = (1 / p["q1"]) / s_, (1 / p["q2"]) / s_
            if p.get("qo") and p.get("qu"):
                pg = (1 / p["qo"]) / (1 / p["qo"] + 1 / p["qu"])
            f = mc.riga_futura(stato, p["campionato"], p["casa"], p["trasferta"], p1, p2, math.log(mc.gol_attesi(pg)))
            if f is not None:
                mod = (float(np.exp(mc.matrice(f, "c") @ bc)[0]), c["r_casa"],
                       float(np.exp(mc.matrice(f, "t") @ bt)[0]), c["r_osp"], c["r_tot"])
        for merc, linee in p["corner"].items():
            for linea, lati in linee.items():
                L = float(linea)
                riferimenti, attesi, dist = [], None, 0
                if mod:
                    mc_, rc, mt_, rt, rtot = mod
                    if merc == "corner":
                        po = nb_over(L, mc_ + mt_, rtot)
                        probs = {"over": po, "under": 1 - po}
                    else:
                        probs = prob_modello(merc, L, mc_, rc, mt_, rt)
                    if probs:
                        riferimenti.append(("modello", probs))
                    attesi = {"corner": mc_ + mt_, "corner_casa": mc_, "corner_ospite": mt_}.get(merc)
                    if attesi is not None:
                        dist = abs(L - attesi)
                    elif merc == "corner_hcp":
                        attesi, dist = mc_ - mt_, abs(mc_ - mt_ + L)
                pin = prob_pinnacle(lati)
                if pin:
                    riferimenti.append(("pinnacle", pin))
                for metodo, probs in riferimenti:
                    for lato, quote in lati.items():
                        prob = probs.get(lato)
                        if prob is None or not 0.08 <= prob <= 0.92:
                            continue
                        reale = 1 / prob
                        for book, q in quote.items():
                            if book == PIN or q < reale * 0.97:   # poco sotto: servono per la lista Betaland
                                continue
                            out.append({"i": i, "partita": p["nome"], "inizio": p["inizio"], "campionato": p["campionato"],
                                        "metodo": metodo, "mercato": merc, "linea": linea, "lato": lato,
                                        "bookmaker": book, "quota": q, "reale": round(reale, 3),
                                        "diff": round(q - reale, 3),
                                        "attesi": None if attesi is None else round(attesi, 2),
                                        "dist": round(dist, 2), "sospetta": q / reale - 1 > 0.4})
    out.sort(key=lambda x: (x["inizio"], -x["diff"]))
    print(f"Segnalazioni: {sum(x['metodo'] == 'pinnacle' for x in out)} Pinnacle, "
          f"{sum(x['metodo'] == 'modello' for x in out)} modello")
    return out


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
    prossime, betaland = [], None
    if os.path.exists("dati/partite_future.json"):
        with open("dati/partite_future.json") as f:
            pf_dati = json.load(f)
            betaland = pf_dati.get("betaland")
            prossime = [p for p in pf_dati["partite"]
                        if p["campionato"] in campionati
                        and p["casa"] in campionati[p["campionato"]]["squadre"]
                        and p["trasferta"] in campionati[p["campionato"]]["squadre"]]
    try:
        aggiungi_scontri_diretti(prossime, partite, prev)
    except Exception as e:
        print(f"ATTENZIONE scontri diretti non calcolati: {type(e).__name__}: {e}")
    try:
        segnalazioni = trova_segnalazioni(prossime, campionati, stato, bc, bt)
    except Exception as e:  # senza segnalazioni il sito si aggiorna lo stesso
        print(f"ATTENZIONE segnalazioni non calcolate: {type(e).__name__}: {e}")
        segnalazioni = []
    dati = {"bc": list(map(float, bc)), "bt": list(map(float, bt)), "campionati": campionati,
            "segnalazioni": segnalazioni, "betaland": betaland,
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
