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
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

import modello_corner as mc
from cartellini import corner_veloci, segna_quota, stessa

FILE_PREV = "dati/previsioni_storiche.csv"
TEMPLATE = r'''<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Calcolatore corner</title>
<style>
  /* OGNI COLORE HA UN SOLO SIGNIFICATO
     blu = corner, pulsanti e link · viola = cartellini · petrolio = doppie · arancione = errore di linea
     verde = da giocare, conviene, vinta, in guadagno · rosso = solo persa o in perdita · grigio = stake, neutro, in test (tratteggiato) */
  :root {
    --bg: #f6f5f2; --card: #ffffff; --ink: #1d1d1b; --muted: #65645f; --line: #e4e2dc;
    --accent: #2c5c8f; --accent-soft: #e6eef7;
    --err: #b4500a; --err-bg: #fcebdc; --err-t: #8f3f07; --for: #1f6b45; --for-bg: #d6ecdd; --for-t: #17573a;
    --buo: #38805a; --buo-bg: #e8f3eb; --buo-t: #2c6b45; --lim: #6b6a66; --lim-bg: #efede7; --lim-t: #1d1d1b;
    --win-bg: #d6ecdd; --win-t: #17573a; --win: #2a7d52; --lose-bg: #fbe3e1; --lose-t: #9b1f18; --lose: #b3261e;
    --cart: #6d5ba3; --cart-t: #58468c; --cart-bg: #eeeaf7; --dop: #14707c; --dop-t: #0f5f69; --dop-bg: #e0f0f2;
    --vic: #b9b4a8; --stake: #4a4943;
  }
  @media (prefers-color-scheme: dark) {
    :root { --bg: #161615; --card: #1f1f1d; --ink: #ecebe6; --muted: #a3a19a; --line: #34332f;
            --accent: #8dbbea; --accent-soft: #1f2d3c;
            --err: #b8560f; --err-bg: #3a2614; --err-t: #ffb27a; --for: #257a4b; --for-bg: #17321f; --for-t: #7fd9a2;
            --buo: #38805a; --buo-bg: #1d2e23; --buo-t: #9fd8b3; --lim: #6b6a66; --lim-bg: #2a2a27; --lim-t: #ecebe6;
            --win-bg: #17321f; --win-t: #7fd9a2; --win: #3f9c6a; --lose-bg: #3b1f1c; --lose-t: #ff9a90; --lose: #d9564c;
            --cart: #7a67b5; --cart-t: #bfb0ee; --cart-bg: #2a2540; --dop: #17757f; --dop-t: #77cbd3; --dop-bg: #17302f;
            --vic: #5a5850; --stake: #5b5a54; }
  }
  .fam-cart, #box-cart { --accent: var(--cart-t); --accent-soft: var(--cart-bg); }   /* dentro i cartellini il blu diventa viola */
  * { box-sizing: border-box; min-width: 0; }
  body { margin: 0; background: var(--bg); color: var(--ink);
         font: 15px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
  main { max-width: 1400px; margin: 0 auto; padding: 28px 20px 60px; }
  .layout { display: grid; grid-template-columns: minmax(0, 1fr) 400px; gap: 16px; align-items: start; }
  /* alta quanto il suo contenuto: scorre insieme alla pagina, senza restare incollata né uscire dal riquadro */
  .lato-segn { margin: 0; align-self: start; min-width: 0; }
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
  details.bk summary .ok { color: var(--win-t); font-weight: 700; }
  .lato.dx details.bk summary { text-align: right; }
  .linea.liv-errore { box-shadow: inset 5px 0 0 var(--err); border-radius: 8px; }
  .linea.liv-forte { box-shadow: inset 5px 0 0 var(--for); border-radius: 8px; }
  .linea.liv-buona { box-shadow: inset 5px 0 0 var(--buo); border-radius: 8px; }
  .linea.liv-errprova { box-shadow: inset 2px 0 0 var(--err); border-radius: 8px; }
  .linea.liv-limite { box-shadow: inset 5px 0 0 var(--lim); border-radius: 8px; }
  .linea.liv-vicina { box-shadow: inset 5px 0 0 var(--vic); border-radius: 8px; }
  .linea .lato { border-radius: 10px; padding: 6px; border: 2px solid transparent; }
  .lato.sel-errore { background: var(--err-bg); border-color: var(--err) !important; }
  .lato.sel-forte { background: var(--for-bg); border-color: var(--for) !important; }
  .lato.sel-buona { background: var(--buo-bg); border-color: var(--buo) !important; }
  .lato.sel-cartellini { background: var(--cart-bg); border-color: var(--cart) !important; }
  .lato.sel-errprova { border: 1px dashed var(--err) !important; }
  .lato.sel-limite { background: var(--lim-bg); border-color: var(--lim) !important; }
  .lato.sel-vicina { background: var(--bg); border-color: var(--vic) !important; border-style: dashed !important; }
  .vtag { font-size: 13px; font-weight: 700; border-radius: 6px; padding: 4px 8px; margin-bottom: 6px; color: #fff; text-align: left; line-height: 1.35; }
  .vtag.scart { background: var(--bg); color: var(--muted); border: 1px dashed var(--line); font-weight: 600; }
  .vtag .perche { display: block; font-weight: 400; font-size: 11px; opacity: .9; margin-top: 2px; }
  .vtag.errore { background: var(--err); } .vtag.forte { background: var(--for); } .vtag.buona { background: var(--buo); }
  .vtag.errprova, .occ.errprova { background: transparent; color: var(--err-t); border: 1px dashed var(--err); }
  .vtag.limite { background: var(--lim); } .vtag.vicina { background: var(--line); color: var(--ink); font-weight: 600; }
  .occ { display: inline-block; margin: 6px auto 0; font-size: 12px; font-weight: 700; border-radius: 999px; padding: 2px 8px; color: #fff; }
  .occ.errore { background: var(--err); } .occ.forte { background: var(--for); } .occ.buona { background: var(--buo); }
  .occ.limite { background: var(--lim); }
  .mtab .occ { color: #fff; font-size: 12px; }
  #occ-partita { border: 2px solid var(--line); border-radius: 12px; padding: 10px 12px; margin-bottom: 16px; background: var(--bg); }
  #occ-partita h3 { margin: 0 0 8px; font-size: 15px; }
  .op { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; gap: 10px; align-items: center; width: 100%; text-align: left;
        padding: 8px 10px; margin: 4px 0; border-radius: 8px; border: 1px solid var(--line); background: var(--card); color: var(--ink);
        font: inherit; cursor: pointer; min-height: 44px; }
  .op:hover { border-color: var(--accent); }
  .op.errore { border-left: 5px solid var(--err); } .op.forte { border-left: 5px solid var(--for); }
  .op.buona { border-left: 5px solid var(--buo); } .op.limite { border-left: 5px solid var(--lim); } .op.errprova { border-left: 5px dashed var(--err); }
  .op .g { font-weight: 700; } .op .s { font-size: 12px; color: var(--muted); } .op .q { font-weight: 700; text-align: right; white-space: nowrap; }
  .op.sel { outline: 2px solid var(--accent); }
  #righe.ha-valore .linea:not(.liv-errore):not(.liv-errprova):not(.liv-forte):not(.liv-buona):not(.liv-limite) { opacity: .45; }
  #righe.ha-valore .linea:not(.liv-errore):not(.liv-errprova):not(.liv-forte):not(.liv-buona):not(.liv-limite):hover { opacity: 1; }
  .linea.lampo { animation: lampo 1.6s ease-out; }
  @keyframes lampo { 0% { outline: 3px solid var(--accent); outline-offset: 2px; } 100% { outline: 3px solid transparent; outline-offset: 2px; } }
  .partita .occ { margin: 0 6px; white-space: nowrap; }
  .partita.con-errore { box-shadow: inset 4px 0 0 var(--err); } .partita.con-forte { box-shadow: inset 4px 0 0 var(--for); }
  .partita.con-errprova { box-shadow: inset 2px 0 0 var(--err); }
  .partita.con-buona { box-shadow: inset 4px 0 0 var(--buo); } .partita.con-limite { box-shadow: inset 4px 0 0 var(--lim); }
  @media (max-width: 600px) {
    .linea { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) !important; grid-template-areas: "c c" "a b"; gap: 8px !important; }
    .linea > .lato:not(.dx) { grid-area: a; } .linea > .centro { grid-area: c; } .linea > .lato.dx { grid-area: b; }
    .linea.tre { grid-template-columns: minmax(0, 1fr) !important; grid-template-areas: none; }
    .vtag { font-size: 12px; } .pinr .tit { font-size: 10px; }
  }
  .badge-l { display: inline-block; margin-top: 4px; font-size: 12px; font-weight: 700; border-radius: 999px; padding: 2px 10px; }
  .badge-l.forte { background: var(--for); color: #fff; } .badge-l.errore { background: var(--err); color: #fff; }
  .segn.liv-errore { background: var(--err-bg); } .segn.liv-forte { background: var(--for-bg); } .segn.liv-buona { background: var(--buo-bg); } .segn.liv-cartellini { background: var(--cart-bg); } .segn.liv-vicina { opacity: .8; }
  .segn .badge-l { margin: 0 0 4px; }
  .pinr .fonti { display: block; font-size: 11px; color: var(--muted); margin-top: 2px; }
  .pinr b { font-size: 18px; } .badge-l.buona { background: var(--buo); color: #fff; }
  .badge-l.errprova { background: transparent; color: var(--err-t); border: 1px dashed var(--err); }
  .badge-l.limite { background: var(--lim); color: #fff; } .badge-l.vicina { background: var(--line); color: var(--ink); }
  .linea.tre { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .legenda { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px 14px; margin: 0 0 12px; font-size: 12px; color: var(--muted); }
  .legenda .badge-l { margin: 0 4px 0 0; }
  @media (max-width: 600px) { .legenda { grid-template-columns: minmax(0, 1fr); } }
  @media (max-width: 600px) { .pinr { font-size: 12px; padding: 4px 6px; } .pinr b { font-size: 14px; } .pinr .tit { font-size: 11px; }
    details.bk { font-size: 12px; } }
  .h2h { width: 100%; border-collapse: collapse; font-size: 14px; font-variant-numeric: tabular-nums; }
  .h2h th { text-align: left; font-size: 12px; color: var(--muted); font-weight: 600; padding: 6px 4px; border-bottom: 1px solid var(--line); }
  .h2h td { padding: 8px 4px; border-bottom: 1px solid var(--line); text-align: left; }
  .h2h .n { text-align: right; } .h2h .su, .h2h-ris .su { color: var(--accent); font-weight: 700; } .h2h .giu, .h2h-ris .giu { color: var(--muted); font-weight: 700; }
  .h2h-ris { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin-bottom: 12px; }
  .h2h-ris div { background: var(--bg); border: 1px solid var(--line); border-radius: 8px; padding: 8px; text-align: center; }
  .h2h-ris b { display: block; font-size: 20px; } .h2h-ris span { font-size: 12px; color: var(--muted); }
  @media (max-width: 600px) { .h2h .nasc { display: none; } }
  .tip { position: relative; cursor: help; outline: none; }
  .info-l { display: inline-block; font-weight: 400; font-size: 14px; line-height: 1; padding: 4px; margin: -4px; opacity: .85; }
  .info-l:focus-visible { outline: 2px solid currentColor; border-radius: 6px; }
  #tooltip { position: fixed; z-index: 100; max-width: 320px; white-space: pre-line; text-align: left; background: #1f2421; color: #f4f1ea;
    font-size: 12px; font-weight: 400; line-height: 1.45; padding: 10px 12px; border-radius: 8px; box-shadow: 0 6px 20px rgba(0,0,0,.25);
    pointer-events: none; display: none; }
  .sub-err { display: inline-block; font-size: 11px; font-weight: 700; border-radius: 4px; padding: 0 6px; margin-bottom: 3px; border: 1px solid var(--err); color: var(--err-t); }
  .sub-prova { display: inline-block; font-size: 11px; font-weight: 700; border-radius: 4px; padding: 0 6px; margin-bottom: 3px; border: 1px dashed var(--lim); color: var(--lim-t); }
  .sub-err.confermato { background: var(--err); color: #fff; }
  .sub-err.debole { border-style: dashed; opacity: .85; }
  .tardi { color: var(--lim-t); }
  .stake { display: inline-block; margin-top: 3px; font-size: 12px; font-weight: 700; color: #fff; background: var(--stake); border-radius: 6px; padding: 1px 7px; }
  details.box { border: 1px solid var(--line); border-radius: 8px; padding: 6px 10px; margin: 6px 0; }
  details.box > summary { cursor: pointer; font-weight: 700; font-size: 14px; min-height: 32px; display: flex; align-items: center; }
  details.box .filtri { margin-top: 8px; }
  .riass { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 6px; margin: 6px 0; }
  .riass div { border-radius: 8px; padding: 6px 4px; text-align: center; color: #fff; font-size: 11px; font-weight: 600; }
  .riass b { display: block; font-size: 20px; line-height: 1.1; }
  .riass .errore { background: var(--err); } .riass .forte { background: var(--for); } .riass .buona { background: var(--buo); } .riass .limite { background: var(--lim); }
  .gruppo { margin-top: 10px; } .gruppo > summary, .gruppo-t { cursor: pointer; font-weight: 700; font-size: 14px; padding: 8px 4px;
    border-bottom: 2px solid var(--line); list-style: none; display: flex; justify-content: space-between; }
  .gruppo-t.errore { border-color: var(--err); color: var(--err-t); } .gruppo-t.forte { border-color: var(--for); color: var(--for-t); }
  .gruppo-t.errprova { border-color: var(--err); border-style: dashed; color: var(--err-t); }
  .gruppo-t.buona { border-color: var(--buo); color: var(--buo-t); } .gruppo-t.limite { border-color: var(--lim); color: var(--lim-t); }
  .gruppo-t.vicina { color: var(--muted); }
  .segn .riga1 { display: flex; justify-content: space-between; gap: 8px; align-items: baseline; }
  .segn .punti { font-size: 12px; font-weight: 700; border-radius: 999px; padding: 1px 8px; background: var(--bg); border: 1px solid var(--line); white-space: nowrap; }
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
    .lato-segn { order: -1; align-self: stretch; }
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
  #box-cart { border-top: 1px solid var(--line); margin-top: 14px; padding-top: 12px; } #box-cart[hidden], .stat .occ[hidden], .mtab .occ[hidden] { display: none; }
  #box-cart h3 { margin: 0 0 8px; font-size: 16px; } #box-cart h3 small { font-weight: 400; color: var(--muted); font-size: 13px; }
  .mtabs.uno { grid-template-columns: 1fr; } .vtag.cartellini { background: var(--cart); }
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
  .warn { color: var(--ink); }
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
  .segn .d { font-weight: 700; color: var(--ink); text-align: right; font-variant-numeric: tabular-nums; }
  .segn .warn { font-size: 12px; }
  .filtri { grid-template-columns: repeat(4, minmax(0, 1fr)); margin-bottom: 8px; }
  @media (max-width: 680px) { .filtri { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  .badge { font-size: 12px; font-weight: 700; color: var(--card); background: var(--accent); border-radius: 999px; padding: 2px 8px; }
  .book { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 6px; font-size: 13px; font-variant-numeric: tabular-nums; }
  .lato.dx .book { justify-content: flex-end; }
  .book span, .book a { border: 1px solid var(--line); border-radius: 6px; padding: 2px 6px; color: var(--ink); background: var(--bg); }
  .book span b, .book a b { font-weight: 400; color: var(--muted); font-size: 11px; margin-right: 3px; }
  .book .ok { color: #fff; background: var(--for); border-color: var(--for); font-weight: 700; }
  .book .ok b { color: #fff; }
  .riga-cerca > * { flex: 1 1 180px; }
  @media (max-width: 600px) { .p { display: none; } th, td { padding: 7px 5px; } }
  .scroll { overflow-x: auto; }
  #vista-home[hidden], #vista-conteggi[hidden] { display: none !important; }
  .schede { display: flex; gap: 6px; margin: 0 0 18px; border-bottom: 1px solid var(--line); }
  .scheda { font: inherit; font-weight: 700; background: none; border: none; border-bottom: 3px solid transparent; color: var(--muted); padding: 8px 14px; cursor: pointer; }
  .scheda.on { color: var(--ink); border-bottom-color: var(--accent); }
  .pos { color: var(--win-t); font-weight: 700; } .neg { color: var(--lose-t); font-weight: 700; }
  #c-tab td.liv { font-weight: 700; } #c-tab tr.tot td { border-top: 2px solid var(--line); font-weight: 700; }
  .reg { display: flex; justify-content: space-between; gap: 10px; padding: 10px 2px; border-bottom: 1px solid var(--line); }
  .reg .s { color: var(--muted); font-size: 13px; } .reg .dx { text-align: right; white-space: nowrap; }
  @media (max-width: 600px) { .reg { flex-direction: column; gap: 4px; } .reg .dx { text-align: left; white-space: normal; } #c-tab th, #c-tab td { padding: 7px 4px; font-size: 13px; } }
  .esito { display: inline-block; font-size: 12px; font-weight: 700; border-radius: 6px; padding: 1px 8px; }
  .esito.vinta { background: var(--win-bg); color: var(--win-t); } .esito.persa { background: var(--lose-bg); color: var(--lose-t); }
  select.esm { font: inherit; font-size: 12px; width: auto; max-width: 100%; min-height: 32px; border: 1px solid var(--line); border-radius: 8px; background: var(--card, transparent); color: var(--ink); padding: 2px 6px; margin-top: 4px; cursor: pointer; } select.esm.on { border-color: var(--ink); font-weight: 700; }
  .esito.attesa, .esito.altro { background: var(--line); color: var(--ink); }
  details.manuale > summary { cursor: pointer; font-weight: 700; font-size: 16px; list-style: none; }
  details.manuale > summary::-webkit-details-marker { display: none; }
  details.manuale > summary::before { content: "▸ "; color: var(--muted); } details.manuale[open] > summary::before { content: "▾ "; }
  details.manuale > summary small { color: var(--muted); font-weight: 400; font-size: 13px; margin-left: 6px; }
  #sez-h2h[hidden] { display: none; }
  #righe.compatto .linea:not(.liv-errore):not(.liv-errprova):not(.liv-forte):not(.liv-buona):not(.liv-limite):not(.princ) { display: none; }
  .btn-link { font: inherit; font-size: 14px; font-weight: 600; color: var(--accent); background: none; border: 1px dashed var(--line); border-radius: 8px; padding: 10px; width: 100%; margin-top: 10px; cursor: pointer; }
  .btn-link[hidden] { display: none; }
  .legenda-d { margin-bottom: 12px; }
  .colori { display: grid; gap: 6px; padding: 6px 0; font-size: 13px; color: var(--muted); } .colori span { display: grid; grid-template-columns: 16px 1fr; gap: 0 8px; } .colori i { width: 14px; height: 14px; border-radius: 4px; margin-top: 2px; grid-row: 1 / 3; } .colori b { color: var(--ink); }
  @media (max-width: 600px) {
    .partita { flex-wrap: wrap; row-gap: 4px; } .partita .nome { flex: 1 1 calc(100% - 60px); }
    .partita .occ { margin: 0 0 0 54px; } .partita .camp { font-size: 12px; }
    .occ-l { display: none; } .stat .occ, .mtab .occ { font-size: 11px; padding: 2px 6px; }
    .op { grid-template-columns: minmax(0, 1fr) auto; grid-template-areas: "b q" "t t"; row-gap: 6px; }
    .op > .badge-l { grid-area: b; justify-self: start; } .op > .q { grid-area: q; } .op > span:nth-child(2) { grid-area: t; }
  }
  .pinr .qq { display: flex; gap: 8px; margin: 4px 0 6px; }
  .pinr .qq > div { flex: 1; background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 4px 8px; }
  .pinr .qq span { display: block; font-size: 10px; text-transform: uppercase; letter-spacing: .04em; color: var(--muted); }
  .pinr .qq b { font-size: 18px; } .pinr .qq .gd { border-color: var(--win); } .pinr .qq .gd b { color: var(--win-t); }
  .pinr .fonti { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; font-size: 12px; color: var(--ink); margin-top: 0; }
  .pinr .fonti-t { font-size: 10px; text-transform: uppercase; letter-spacing: .04em; color: var(--muted); margin-right: 2px; }
  .pinr .fonte { border: 1px solid var(--line); border-radius: 6px; padding: 1px 6px; font-variant-numeric: tabular-nums; }
  .pinr .fonte i { font-style: normal; color: var(--muted); margin-right: 4px; }
  .pinr .fonte.usata { border-color: var(--accent); background: var(--accent-soft); font-weight: 700; }
  .pinr .fonte.usata i { color: var(--ink); } .pinr .fonte.no { opacity: .5; }
  .lato.dx .pinr .fonti, .lato.dx .pinr .qq { justify-content: flex-end; }
  .pinr .fonte { white-space: nowrap; }
  .pinr .da-dove { font-size: 11px; line-height: 1.3; color: var(--muted); margin: 5px 0 4px; }
  .lato.dx .pinr .da-dove { text-align: right; }
  @media (max-width: 600px) { .pinr .qq { gap: 4px; } .pinr .qq > div { padding: 3px 5px; } .pinr .qq span { font-size: 9px; } .pinr .fonte { font-size: 11px; padding: 1px 4px; } }
  .bk-vis { margin-top: 8px; } .bk-vis .book { margin-top: 3px; } .lato.dx .bk-vis { text-align: right; }
  .bk-vis .fonti-t { font-size: 10px; text-transform: uppercase; letter-spacing: .04em; color: var(--muted); }
  @media (max-width: 600px) { .bk-vis .book { font-size: 12px; } .bk-vis .book span:not(.pin) { padding: 1px 4px; } }
  
  .g4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  @media (max-width: 680px) { .g4 { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  .mia-box { margin-top: 6px; } .mia { font: inherit; font-size: 12px; font-weight: 700; border: 1px solid var(--line); background: var(--card); color: var(--ink); border-radius: 6px; padding: 3px 8px; cursor: pointer; }
  .mia.on { background: var(--accent); border-color: var(--accent); color: var(--card); }
  .mia-q { width: 64px; font: inherit; font-size: 12px; padding: 2px 6px; border: 1px solid var(--line); border-radius: 6px; background: var(--bg); color: var(--ink); }
  /* Conteggi: filtri a pulsanti e grafici a carosello */
  .f-riga { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin: 8px 0; } .f-riga > .f-nome { font-size: 12px; font-weight: 600; color: var(--muted); width: 74px; flex: none; }
  .f-azz { font: inherit; font-size: 13px; font-weight: 600; color: var(--accent); background: none; border: 0; padding: 8px 4px; min-height: 40px; cursor: pointer; text-decoration: underline; } .f-azz[hidden] { display: none; }
  .car-t { display: flex; justify-content: space-between; align-items: center; gap: 10px; } .car-t h2 { margin: 0; }
  .car-t span { display: flex; gap: 6px; } .car-t button { font: inherit; width: 40px; height: 40px; border: 1px solid var(--line); border-radius: 50%; background: var(--bg); color: var(--ink); cursor: pointer; } .car-t button:disabled { opacity: .35; cursor: default; }
  .car { display: flex; gap: 10px; overflow-x: auto; scroll-snap-type: x proximity; padding: 4px 0 8px; margin-top: 8px; }
  .car > div { flex: 0 0 250px; scroll-snap-align: start; border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; }
  .car .cn { font-size: 13px; font-weight: 700; } .car .cv { font-size: 20px; font-weight: 700; } .car .cs { font-size: 12px; color: var(--muted); }
  .car svg { display: block; width: 100%; height: 92px; margin-top: 6px; } .car .vuoto { height: 92px; margin-top: 6px; display: flex; align-items: center; justify-content: center; text-align: center; font-size: 13px; color: var(--muted); background: var(--bg); border-radius: 8px; padding: 0 10px; }
  .car .asse { stroke: var(--line); stroke-width: 1; } .car .lin { fill: none; stroke: var(--accent); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
  .car text { font-size: 10px; fill: var(--muted); } .car .pt { fill: transparent; } .car .pt + circle { fill: var(--accent); stroke: var(--card); stroke-width: 2; opacity: 0; } .car .pt:hover + circle, .car .pt + circle.fine { opacity: 1; }
  .car > div { border-top: 4px solid var(--c, var(--line)); } .car .lin { stroke: var(--c, var(--accent)); } .car .pt + circle { fill: var(--c, var(--accent)); }
  .car .errore { --c: var(--err); } .car .forte, .car .tutti { --c: var(--for); } .car .buona { --c: var(--buo); } .car .cartellini, .car .tc12, .car .tcart, .car .tover, .car .tbeta { --c: var(--cart); } .car .doppie, .car .dtest { --c: var(--dop); } .car .t1x2, .car .thcp { --c: var(--accent); }
  .car .test { border-top-style: dashed; } .car .test .lin { stroke-dasharray: 5 4; }
  @media (max-width: 600px) { .car > div { flex-basis: 78%; } .f-riga > .f-nome { width: 100%; } }
  /* giorni del calendario */
  .giorni { display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0 0; }
  .g-btn { font: inherit; font-size: 13px; font-weight: 600; min-height: 40px; padding: 6px 12px; border-radius: 999px; border: 1px solid var(--line);
           background: var(--bg); color: var(--ink); cursor: pointer; display: inline-flex; align-items: center; gap: 6px; }
  .g-btn small { color: var(--muted); font-weight: 400; } .g-btn.on { background: var(--accent); border-color: var(--accent); color: var(--card); } .g-btn.on small { color: var(--card); }
  .g-btn i { width: 9px; height: 9px; border-radius: 50%; }
  .g-btn i.errore { background: var(--err); } .g-btn i.forte { background: var(--for); } .g-btn i.buona { background: var(--buo); }
  #lista { max-height: max(340px, 60vh); } #lista .giorno { position: sticky; top: 0; background: var(--card); font-size: 13px; color: var(--ink); z-index: 1; }
  /* titolo della partita aperta */
  .testa-p { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 14px; }
  .testa-p h2 { font-size: 19px; line-height: 1.25; margin: 0; } .testa-p p { margin: 2px 0 0; font-size: 13px; color: var(--muted); }
  .testa-p button { flex: none; font: inherit; font-size: 13px; font-weight: 600; min-height: 40px; padding: 6px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--bg); color: var(--accent); cursor: pointer; }
  .stat { display: flex; flex-direction: column; align-items: center; justify-content: flex-start; }
  .col-main.vuota #sez-attesi, .col-main.vuota #sez-mercato, .col-main:not(.vuota) #scegli-p { display: none; }
  #scegli-p { text-align: center; color: var(--muted); }
  /* riquadri che si aprono e contatori a zero */
  details.box > summary { list-style: none; } details.box > summary::-webkit-details-marker { display: none; }
  details.box > summary::before { content: "▸"; color: var(--muted); margin-right: 6px; } details.box[open] > summary::before { content: "▾"; }
  .riass div { border: 1px solid transparent; } .riass div.zero { background: var(--bg); color: var(--muted); border-color: var(--line); }
  .gruppo-t.errprova { border-style: solid; border-width: 0 0 2px; border-bottom-style: dashed; }
  .avviso-legate { font-size: 13px; background: var(--lim-bg); color: var(--lim-t); border-radius: 8px; padding: 6px 10px; margin: 0 0 8px; }
  .badge-l.test::before { content: ""; display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 6px; background: var(--muted); }
  .badge-l.test.t1x2::before, .badge-l.test.thcp::before { background: var(--accent); } .badge-l.test.tc12::before, .badge-l.test.tcart::before, .badge-l.test.tover::before, .badge-l.test.tbeta::before { background: var(--cart); } .badge-l.test.dtest::before { background: var(--dop); }
  .badge-l.test.t1x2, .badge-l.test.thcp { border-color: var(--accent); } .badge-l.test.tc12, .badge-l.test.tcart, .badge-l.test.tover, .badge-l.test.tbeta { border-color: var(--cart); } .badge-l.test.dtest { border-color: var(--dop); }
  #c-class { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 24px; } .cl-g .sez-t { margin-top: 8px; }
  .cl-r { display: grid; grid-template-columns: 26px minmax(0, 1fr) 168px; gap: 4px 10px; align-items: center; padding: 10px 0; border-bottom: 1px solid var(--line); }
  .cl-n { grid-row: 1; font-size: 15px; } .cl-m { grid-column: 2 / -1; } .cl-m .badge-l { margin: 0; }
  .cl-b { grid-column: 2; position: relative; height: 10px; } .cl-b i { position: absolute; top: 0; height: 10px; border-radius: 0 4px 4px 0; }
  .cl-b i.giu { border-radius: 4px 0 0 4px; } .cl-b i.zero { top: -3px; width: 1px; height: 16px; background: var(--muted); border-radius: 0; opacity: .6; }
  .cl-b i.bt, .cl-leg i.bt { background: var(--muted); opacity: .45; } .cl-b i.vv { background: var(--win); } .cl-b i.vv.giu { background: var(--lose); } .cl-leg i.vv { background: linear-gradient(90deg, var(--lose) 50%, var(--win) 50%); }
  .cl-v { font-size: 12px; color: var(--ink); } .cl-leg { display: flex; gap: 16px; font-size: 12px; color: var(--muted); } .cl-leg i { display: inline-block; width: 14px; height: 10px; border-radius: 3px; margin-right: 5px; }
  @media (max-width: 800px) { #c-class { grid-template-columns: minmax(0, 1fr); } .cl-r { grid-template-columns: 26px minmax(0, 1fr) 138px; } }
  .reg.apribile { cursor: pointer; } .reg.apribile:hover { background: var(--bg); } .reg.apribile:focus-visible { outline: 2px solid var(--accent); }
  .vai { font-size: 12px; font-weight: 600; color: var(--accent); }
  a.apri { display: block; width: fit-content; margin: 4px 0 8px auto; padding: 7px 12px; min-height: 36px; box-sizing: border-box; border: 1px solid var(--accent); border-radius: 8px; font-size: 13px; font-weight: 700; color: var(--accent); text-decoration: none; }
  a.apri:hover { background: var(--accent); color: var(--card); } @media (max-width: 600px) { .reg a.apri { margin-left: 0; } }
  /* due gruppi netti: Da giocare (verde pieno) e In test (grigio tratteggiato) */
  .badge-l.cartellini, .occ.cartellini, .riass .cartellini, .giorni i.cartellini { background: var(--cart); color: #fff; }
  .book a:not(.ok) { color: inherit; } .book a { text-decoration: none; cursor: pointer; } .book a:hover, .book a:focus-visible { outline: 2px solid var(--accent); } .book .pin { border-style: dashed; color: var(--muted); }
  .occ.gia { background: transparent !important; color: var(--muted) !important; border: 1px dashed currentColor; }
  @media (max-width: 800px) { #lista { max-height: none; overflow: visible; } #lista .giorno { position: static; } .g-btn.piu { display: block; width: 100%; margin: 10px 0; min-height: 44px; } .book a { padding: 6px 7px !important; } }
  .badge-l.doppie { background: var(--dop); color: #fff; } .sez-t.d { background: var(--dop); color: #fff; }
  .doppia { border: 1px solid var(--line); border-left: 4px solid var(--dop); border-radius: 8px; padding: 10px 12px; margin: 10px 0; } .doppia .s, .gamba .s { font-size: 13px; color: var(--muted); font-weight: 400; } .doppia p { margin: 6px 0 0; }
  .dop-t { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 4px 10px; font-size: 15px; padding-bottom: 4px; }
  .gamba { display: flex; justify-content: space-between; gap: 10px; width: 100%; box-sizing: border-box; padding: 8px 0; border: 0; border-top: 1px solid var(--line); background: none; color: inherit; font: inherit; font-size: 14px; text-align: left; } button.gamba { cursor: pointer; } button.gamba:hover { background: var(--accent-soft); } button.gamba:focus-visible { outline: 2px solid var(--accent); } .gamba > span { flex: 1 1 0; } .gq { flex: none; font-variant-numeric: tabular-nums; }
  .passi { margin: 6px 0; padding-left: 20px; font-size: 14px; line-height: 1.45; } .passi li { margin: 3px 0; } .doppia .coppia { border-top: 1px solid var(--line); padding-top: 6px; } .doppia .mia { min-height: 40px; }
  .reg-d { flex: 1; min-width: 0; } .reg-d .gamba { padding: 5px 0; } .reg-d .badge-l + .gamba { border-top: 0; }
  .badge-l.test { background: transparent; color: var(--muted); border: 1px dashed var(--muted); }
  .partita.con-cartellini { box-shadow: inset 4px 0 0 var(--cart); } .op.cartellini { border-left: 5px solid var(--cart); cursor: default; }
  .riass div.zero.cartellini { background: var(--bg); color: var(--muted); } .riass .doppie:not(.zero) { background: var(--dop); }
  .doppia.prova { border-left: 4px dashed var(--dop); }
  .sez-t { display: grid; grid-template-columns: 1fr auto; gap: 2px 8px; border-radius: 8px; padding: 10px 12px; margin: 18px 0 4px; font-size: 15px; }
  .sez-t span { grid-column: 1 / -1; font-size: 12px; line-height: 1.4; }
  .sez-t.g { background: var(--for); color: #fff; } .sez-t.t { background: var(--bg); border: 1px dashed var(--muted); color: var(--muted); }
  .metodo { padding: 10px 0; border-bottom: 1px solid var(--line); } .met-t { display: flex; align-items: center; gap: 6px; } .met-t .badge-l { margin: 0; }
  .met-n { margin-left: auto; font-size: 16px; } .met-d { display: block; margin: 5px 0 0; font-size: 13px; line-height: 1.4; color: var(--muted); } .met-d small { font-size: 12px; font-weight: 600; }
  .niente { margin: 8px 0; } .vedi { margin-top: 6px; font-size: 13px; } .vedi summary { cursor: pointer; min-height: 32px; display: flex; align-items: center; color: var(--accent); font-weight: 600; }
  .segn.liv-t1x2, .segn.liv-tc12, .segn.liv-tcart, .segn.liv-tover, .segn.liv-tbeta, .segn.liv-thcp { opacity: .8; }
  .lato-segn #lista-segn { max-height: none; overflow: visible; border-top: 0; }
  #c-tab .met-d { white-space: normal; min-width: 210px; max-width: 330px; font-weight: 400; } #c-tab tr.met td { vertical-align: top; }
  #c-tab tr.sez td { text-align: left; white-space: normal; padding: 10px 12px; border-radius: 8px; } #c-tab tr.sez span { font-size: 12px; margin-left: 6px; }
  @media (max-width: 700px) {   /* telefono: ogni metodo è un riquadro, niente scorrimento di lato */
    #c-tab, #c-tab tbody, #c-tab tr.sez, #c-tab tr.sez td { display: block; } #c-tab tr:first-child { display: none; } #c-tab tr.sez { margin-top: 12px; } #c-tab tr.sez span { display: block; margin: 2px 0 0; }
    #c-tab tr.met, #c-tab tr.tot { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px 8px; padding: 10px 2px; border-bottom: 1px solid var(--line); }
    #c-tab tr.met td, #c-tab tr.tot td { border: 0; padding: 0; text-align: left; } #c-tab td.liv { grid-column: 1 / -1; } #c-tab .met-d { max-width: none; }
    #c-tab td:nth-child(n+2)::before { display: block; font-size: 11px; font-weight: 400; color: var(--muted); }
    #c-tab td:nth-child(2)::before { content: "Profitto"; } #c-tab td:nth-child(3)::before { content: "ROI"; } #c-tab td:nth-child(4)::before { content: "CLV medio"; }
    #c-tab td:nth-child(5)::before { content: "Chiuse"; } #c-tab td:nth-child(8)::before { content: "% vinte"; } #c-tab td:nth-child(10)::before { content: "In attesa"; } #c-tab td:nth-child(11)::before { content: "Su chiusura"; }
    #c-tab td:nth-child(6), #c-tab td:nth-child(7), #c-tab td:nth-child(9) { display: none; }
  }
  #c-tab tr.sez.g td { background: var(--for); color: #fff; } #c-tab tr.sez.d td { background: var(--dop); color: #fff; } #c-tab tr.sez.t td { background: var(--bg); color: var(--muted); }
</style>
</head>
<body>
<main>
  <h1>Calcolatore corner</h1>
  <p class="sub" id="sub"></p>
  <nav class="schede"><button class="scheda on" data-v="home">Home</button><button class="scheda" data-v="conteggi">Conteggi</button></nav>

  <div class="layout" id="vista-home">
  <div class="col-main" id="col-main">
  <section class="card" id="sez-prossime" hidden>
    <h2>Prossime partite <small id="n-prossime"></small></h2>
    <div class="riga-cerca">
      <div><label for="cerca">Cerca squadra</label><input id="cerca" placeholder="es. Inter"></div>
      <div><label for="filtro">Campionato</label><select id="filtro"><option value="">Tutti</option></select></div>
    </div>
    <label class="chk" style="margin:8px 0"><input type="checkbox" id="solo-occ"> Solo partite con giocate da fare</label>
    <div class="giorni" id="giorni" role="group" aria-label="Scegli il giorno"></div>
    <div class="prossime" id="lista"></div>
  </section>

  <details class="card manuale" id="manuale">
    <summary>Calcolo manuale <small>scegli tu squadre e quote</small></summary>
    <div class="grid g3" style="margin-top:12px">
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
  </details>

  <p class="card" id="scegli-p">Scegli una partita dal calendario o un'occasione per vedere corner e cartellini attesi, linee e quote.</p>
  <section class="card" id="sez-attesi">
    <div class="testa-p"><div><h2 id="tp-nome"></h2><p id="tp-info"></p></div><button id="tp-torna">↑ Partite</button></div>
    <div class="grid g3 stats">
      <button class="stat" data-m="casa"><div class="v" id="mc">–</div><span class="occ" id="occ-casa" hidden></span><div class="l" id="mcl">Corner casa</div><div class="t">corner attesi</div></button>
      <button class="stat" data-m="osp"><div class="v" id="mt">–</div><span class="occ" id="occ-osp" hidden></span><div class="l" id="mtl">Corner ospite</div><div class="t">corner attesi</div></button>
      <button class="stat sel" data-m="tot"><div class="v" id="mtot">–</div><span class="occ" id="occ-tot" hidden></span><div class="l" id="mtotl">Corner totali</div><div class="t">corner attesi</div></button>
    </div>
    <div class="mtabs">
      <button class="mtab" data-m="1x2"><b>1X2 corner</b><span id="m1x2">chi batte più corner</span><span class="occ" id="occ-1x2" hidden></span></button>
      <button class="mtab" data-m="hcp"><b>Handicap corner</b><span id="mhcp">differenza corner</span><span class="occ" id="occ-hcp" hidden></span></button>
    </div>
    <p class="hint" id="info"></p>
    <div id="box-cart" hidden>
      <h3>Cartellini attesi <small>giallo 1 · rosso 2 (su Snai e Sisal il rosso vale 1)</small></h3>
      <div class="grid g3 stats">
        <button class="stat" data-m="ccasa"><div class="v" id="kc">–</div><span class="occ" id="occ-ccasa" hidden></span><div class="l" id="kcl">Cartellini casa</div><div class="t" id="kcp"></div></button>
        <button class="stat" data-m="cosp"><div class="v" id="kt">–</div><span class="occ" id="occ-cosp" hidden></span><div class="l" id="ktl">Cartellini ospite</div><div class="t" id="ktp"></div></button>
        <button class="stat" data-m="ctot"><div class="v" id="ktot">–</div><span class="occ" id="occ-ctot" hidden></span><div class="l">Cartellini totali</div><div class="t" id="ktotp"></div></button>
      </div>
      <div class="mtabs uno"><button class="mtab" data-m="c1x2"><b>1X2 cartellini</b><span>chi prende più cartellini</span></button></div>
      <p class="hint" id="info-cart"></p>
    </div>
  </section>

  <section class="card" id="sez-mercato">
    <div id="occ-partita" hidden></div>
    <h2 id="titolo-mercato"></h2>
    <div class="mercato-h" id="testa-m"><span>OVER</span><span class="c">LINEA · PROBABILITÀ</span><span class="d">UNDER</span></div>
    <div id="righe"></div>
    <button class="btn-link" id="tutte-linee" hidden onclick="tutteLinee = !tutteLinee; mostraMercato()"></button>
  </section>

  <details class="card manuale" id="sez-h2h" hidden>
    <summary>Scontri diretti <small>ultimi 2 anni</small></summary>
    <div id="h2h" style="margin-top:12px"></div>
  </details>

  <section class="card note">
    <p style="margin:0 0 6px"><strong>Come si usa:</strong> se la quota di un bookmaker è uguale o superiore a "gioca da", secondo il modello c'è valore.</p>
    <p style="margin:0">Nel backtest le quote reali di questo modello sono risultate precise <em>quanto</em> quelle dei bookmaker, non di più. Usalo in prova, senza soldi, e annota le quote trovate.</p>
  </section>
  </div>
  <aside class="card lato-segn" id="sez-segn" hidden>
    <h2 style="margin:0 0 4px">Segnalazioni <small id="n-segn"></small></h2>
    <div class="riass" id="riass"></div>
    <div class="grid filtri" style="margin:6px 0">
      <div><label for="f-cerca">Cerca squadra</label><input id="f-cerca" placeholder="es. Inter"></div>
      <div><label for="f-liv">Metodo</label><select id="f-liv"><option value="">Tutti</option><option value="errore">Errori di linea</option><option value="forte">Forti</option><option value="buona">Buone</option><option value="cartellini">Cartellini</option><option value="doppie">Doppie</option></select></div>
    </div>
    <p class="hint" id="info-betaland" style="margin:6px 0"></p>
    <details class="box"><summary>Colori</summary><div class="colori">
      <span><i style="background:var(--for)"></i><b>Verde</b> da giocare, quota che conviene, vinta o in guadagno. Più scuro = Forte, più chiaro = Buona</span>
      <span><i style="background:var(--err)"></i><b>Arancione</b> errore di linea del bookmaker (da giocare)</span>
      <span><i style="background:var(--cart)"></i><b>Viola</b> tutto quello che riguarda i cartellini</span>
      <span><i style="background:var(--dop)"></i><b>Petrolio</b> le doppie</span>
      <span><i style="background:var(--accent)"></i><b>Blu</b> i corner, i pulsanti e i link</span>
      <span><i style="background:var(--lose)"></i><b>Rosso</b> solo persa o in perdita</span>
      <span><i style="border:2px dashed var(--muted)"></i><b>Tratteggiato</b> in test, non giocare</span></div></details>
    <details class="box"><summary>Come funziona</summary>
      <p class="hint"><b>1. Quota reale</b> = quota <b>Pinnacle</b> senza margine. Pinnacle quota quasi tutte le partite (93–100% anche nelle leghe minori) ma solo 2–5 linee:
        per le altre linee si usa <b>Pinnacle esteso</b> (dalla sua linea centrale si ricavano i corner attesi secondo Pinnacle). Se Pinnacle non quota la partita, niente segnale.</p>
      <p class="hint"><b>Dal backtest</b> (quote all'apertura, senza vantaggio dal futuro): linea Pinnacle con valore ≥ 12% e attesi a favore → ROI +32%; linea oltre 0,5 corner dagli attesi → ROI +26% (Pinnacle) e +17% (Pinnacle esteso);
        attesi contro → ROI ~0. A 6 ore dalla partita il valore sparisce: <b>gioca appena escono le quote</b>.</p>
      <p class="hint"><b>2. Vantaggio</b>: la quota del bookmaker supera la reale di almeno +0,10 (e del valore % scelto). Le linee con gli <b>attesi contro</b> sono scartate.</p>
      <p class="hint"><b>3. Metodo</b>: ogni giocata finisce in uno dei metodi "Da giocare", spiegati uno per uno qui sotto. Chi non rispetta le regole non viene mostrato. A meno di 8 ore dalla partita i segnali corner spariscono: nel backtest tardi non rendono.</p>
      <p class="hint"><b>4. Stake</b>: cresce con il vantaggio (criterio di Kelly) fino al massimo del metodo: Errore di linea e Forte 1 stake, Buona ¾, Cartellini sempre ¼.</p>
      <p class="hint">Il <b>punteggio</b> serve solo per ordinare la lista. Passa il mouse (o tocca) sui simboli <b>ⓘ</b> per il dettaglio.</p>
    </details>
    <details class="box" id="box-filtri"><summary>Filtri</summary>
    <div class="grid filtri">
      <div><label for="f-ord">Ordina per</label><select id="f-ord">
        <option value="punti" selected>Migliori (punteggio)</option><option value="prob">Più probabile</option>
        <option value="valore">Più valore</option><option value="ora">Orario</option></select></div>
      <div><label for="f-diff">Vantaggio minimo</label><select id="f-diff">
        <option value="0.05">+0,05</option><option value="0.10" selected>+0,10</option><option value="0.15">+0,15</option>
        <option value="0.20">+0,20</option><option value="0.25">+0,25</option><option value="0.30">+0,30</option>
        <option value="0.40">+0,40</option><option value="0.50">+0,50</option></select></div>
      <div><label for="f-ev">Valore minimo %</label><select id="f-ev">
        <option value="0">nessuno</option><option value="3" selected>+3%</option><option value="5">+5%</option><option value="8">+8%</option>
        <option value="10">+10%</option><option value="15">+15%</option><option value="20">+20%</option></select></div>
      <div><label for="f-qmin">Quota min</label><input id="f-qmin" inputmode="decimal" placeholder="es. 1.70"></div>
      <div><label for="f-qmax">Quota max</label><input id="f-qmax" inputmode="decimal" placeholder="es. 2.40"></div>
      <div><label for="f-merc">Mercato</label><select id="f-merc"><option value="">Tutti</option>
        <option value="corner">Corner totali</option><option value="corner_casa">Corner casa</option><option value="corner_ospite">Corner ospite</option>
        <option value="cart">Cartellini</option></select></div>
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
    </details>
    <p class="hint" id="riep-segn" style="margin:10px 0 0"></p>
    <div class="prossime" id="lista-segn"></div>
  </aside>

  </div>

  <div id="vista-conteggi" hidden>
  <section class="card">
    <h2>Quale rende di più</h2>
    <p class="hint" style="margin:0 0 6px">ROI = guadagno ogni 100 € puntati. Finché un metodo ha meno di 30 giocate chiuse, il posto in classifica lo decide il backtest: dal vivo, con pochi risultati, conta troppo la fortuna.</p>
    <div class="cl-leg"><span><i class="bt"></i>Backtest</span><span><i class="vv"></i>Dal vivo</span></div>
    <div id="c-class"></div>
  </section>
  <section class="card">
    <h2>Bilancio per metodo</h2>
    <details class="box"><summary>Come funziona il bilancio</summary>
    <p class="hint" style="margin:6px 0 4px"><b>Da giocare</b>: i metodi buoni, quelli che ti mandano la notifica. <b>In test</b>: promettenti ma da verificare, si contano con ¼ di stake finto e non si giocano. Ogni segnale viene annotato da solo la prima volta che compare, con il bookmaker che paga di più. I metodi scartati perché non rendono (Al limite, errori non confermati, segnali a meno di 8 ore) non ci sono più. Il risultato entra da solo, di solito la sera stessa o la mattina dopo; se vuoi metterlo o correggerlo tu, a partita iniziata usa la tendina accanto al segnale (resta su questo dispositivo). I profitti sono in stake (u): 1 u = stake intero.<br>
      <b>Quota di chiusura</b>: l'ultima quota dello stesso bookmaker prima dell'inizio. Se la nostra era più alta, abbiamo giocato prima che il bookmaker la correggesse: è un buon segno. La trovi su ogni segnale, singole e doppie; nella tabella "Su chiusura" è la media del metodo. Per Betaland vale l'ultima quota letta dal tuo Mac.<br>
      <b>CLV</b>: quanto la quota segnalata batte l'ultima quota reale di Pinnacle prima della partita. Se in media è sopra zero, il metodo trova valore vero, anche quando il ROI è ancora ballerino. Segna con <b>✓ Giocata</b> quello che giochi davvero (e la quota presa): con "Solo le mie giocate" vedi il tuo bilancio reale. Le giocate segnate restano salvate su questo dispositivo.</p>
    </details>
    <div class="f-riga" role="group" aria-label="Periodo"><span class="f-nome">Periodo</span><span class="giorni" id="cf-periodo" style="margin:0"></span></div>
    <div class="f-riga" role="group" aria-label="Quali segnali"><span class="f-nome">Mostra</span><span class="giorni" id="cf-mie" style="margin:0"></span></div>
    <details class="box"><summary><span id="cf-altri">Altri filtri</span></summary>
    <div class="grid g3" style="margin:6px 0 8px">
      <div><label for="c-book">Bookmaker</label><select id="c-book"></select></div>
      <div><label for="c-camp">Campionato</label><select id="c-camp"></select></div>
      <div><label for="c-merc">Mercato</label><select id="c-merc"></select></div>
      <div><label for="c-stake">Stake</label><select id="c-stake"><option value="">Tutti</option><option value="1">Stake intero</option><option value="0.75">¾ di stake</option><option value="0.5">½ stake</option><option value="0.25">¼ di stake</option><option value="0.1">1/10 di stake (doppie)</option></select></div>
      <div><label for="c-euro">Valore di 1 stake (€)</label><input id="c-euro" inputmode="decimal" placeholder="facoltativo"></div>
    </div></details>
    <button class="f-azz" id="cf-azzera" hidden>Azzera filtri</button>
    <div class="scroll" style="margin-top:12px"><table id="c-tab"></table></div>
  </section>
  <section class="card">
    <div class="car-t"><h2>Andamento per metodo</h2><span><button id="car-su" aria-label="Grafici precedenti">←</button><button id="car-giu" aria-label="Grafici successivi">→</button></span></div>
    <p class="hint" style="margin:4px 0 0">Profitto accumulato in stake (u), una partita chiusa dopo l'altra. I metodi hanno tutti la stessa scala; il totale ha la sua. Tocca un punto per il dettaglio.</p>
    <div class="car" id="c-graf" tabindex="0" role="group" aria-label="Grafici per metodo, scorri di lato"></div>
  </section>
  <section class="card">
    <h2>Tutti i segnali <small id="c-n"></small></h2>
    <div class="f-riga" role="group" aria-label="Stato"><span class="f-nome">Stato</span><span class="giorni" id="cf-stato" style="margin:0"></span></div>
    <div class="f-riga" role="group" aria-label="Metodo"><span class="f-nome">Metodo</span><span class="giorni" id="cf-liv" style="margin:0"></span></div>
    <div class="riga-cerca"><div><label for="c-cerca">Cerca squadra</label><input id="c-cerca" placeholder="es. Mantova"></div>
      <div><label for="c-ord">Ordina per</label><select id="c-ord"><option value="">Partita più lontana</option><option value="prima">Partita più vicina</option><option value="metodo">Metodo migliore</option></select></div></div>
    <div id="c-lista" style="margin-top:8px"></div>
  </section>
  </div>
</main>

<script>
const DATI = /*DATI*/null;
let DIFF = 0.10, EV = 0.03;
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
const CHIAVE_M = {tot: "corner", casa: "corner_casa", osp: "corner_ospite", "1x2": "corner_1x2", hcp: "corner_hcp", ctot: "cart", ccasa: "cart_casa", cosp: "cart_ospite", c1x2: "cart_1x2"};
const diCart = () => CHIAVE_M[mercato].startsWith("cart");   // il mercato aperto è sui cartellini?
const LIVELLI = ["", "vicina", "limite", "errprova", "buona", "forte", "errore"];
const LIMITE = 0.5;    // linea entro 0,5 corner dagli attesi = al limite (backtest: 0,5 meglio di 0,7)
const NOME_LIV = {cartellini: "Cartellini", errore: "★ Errore di linea", errprova: "Errore in prova", forte: "★ Forte", buona: "Buona", limite: "Al limite", vicina: "Da controllare"};
function lineaDati(key) {
  return attuale === null ? null : DATI.prossime[attuale][diCart() ? "cart" : "corner"]?.[CHIAVE_M[mercato]]?.[key] || null;
}
const PESI = {pinnacle: 1.0, italiani: 0.60, modello: 0.40};
function probPin(l) {
  const q = Object.fromEntries(Object.entries(l).map(([k, v]) => [k, v?.[PIN]]).filter(([, v]) => v > 1));
  if (Object.keys(q).length < Object.keys(l).length || Object.keys(q).length < 2) return null;
  const t = Object.values(q).reduce((a, v) => a + 1 / v, 0);
  return Object.fromEntries(Object.entries(q).map(([k, v]) => [k, (1 / v) / t]));
}
// 1X2 cartellini: margine di Pinnacle tolto col metodo della potenza, come nel programma che annota le giocate
function probPotenza(l) {
  const q = ["1", "X", "2"].map(k => l[k]?.[PIN]); if (!q.every(v => v > 1)) return null;
  let lo = .5, hi = 3; for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (q.reduce((a, v) => a + v ** -m, 0) > 1) lo = m; else hi = m; }
  return {"1": q[0] ** -lo, X: q[1] ** -lo, "2": q[2] ** -lo};
}
function probItaliani(l) {
  const esiti = Object.keys(l), libri = new Set(esiti.flatMap(e => Object.keys(l[e] || {})).filter(b => b !== PIN)), stime = [];
  for (const b of libri) {
    const q = esiti.map(e => l[e]?.[b]);
    if (q.every(v => v > 1)) { const t = q.reduce((a, v) => a + 1 / v, 0); stime.push(Object.fromEntries(esiti.map((e, i) => [e, (1 / q[i]) / t]))); }
  }
  if (stime.length < 2) return null;
  return Object.fromEntries(esiti.map(e => [e, stime.reduce((a, st) => a + st[e], 0) / stime.length]));
}
// quota reale unica di una linea: Pinnacle + bookmaker italiani + modello
function reale(key, pMod) {
  const l = lineaDati(key) || {};
  const fonti = {pinnacle: Object.keys(l).length ? (mercato === "c1x2" ? probPotenza(l) : probPin(l)) : null, italiani: Object.keys(l).length ? probItaliani(l) : null, modello: pMod};
  // dal backtest: con Pinnacle si usa solo Pinnacle; se Pinnacle non quota la linea ma quota la partita,
  // "Pinnacle esteso" (corner attesi di Pinnacle); altrimenti bookmaker italiani 60% + modello 40%
  const pm = attuale === null ? null : (diCart() ? DATI.prossime[attuale].att_cart?.pin : DATI.prossime[attuale].pin_mu)?.[CHIAVE_M[mercato]];
  if (!fonti.pinnacle && pm && "over" in pMod) {
    const po = pOver(parseFloat(key), pm[0], pm[1]);
    fonti.pinnacle = {over: po, under: 1 - po}; fonti.esteso = true;
  } else if (!fonti.pinnacle && pm && pm.length === 4) {      // handicap e 1X2, dall'handicap centrale di Pinnacle
    const dd = distrDiff(pm[0], pm[2], pm[1], pm[3]), h = "casa" in pMod ? parseFloat(key) : 0, a = probDiff(dd, h);
    fonti.pinnacle = "casa" in pMod ? {casa: a, ospite: 1 - a} : {"1": a, X: dd[44], "2": 1 - a - dd[44]}; fonti.esteso = true;
  }
  const usate = fonti.pinnacle ? ["pinnacle"] : Object.keys(fonti).filter(k => fonti[k] && k !== "esteso");
  const peso = usate.reduce((a, k) => a + PESI[k], 0), probs = {};
  for (const e of Object.keys(pMod)) probs[e] = usate.reduce((a, k) => a + PESI[k] * (fonti[k][e] ?? pMod[e]), 0) / peso;
  const t = Object.values(probs).reduce((a, v) => a + v, 0);
  for (const e in probs) probs[e] /= t;
  return {probs, fonti};
}
// un lato di una linea: quota reale unica, dettaglio fonti, bookmaker in tendina e livello
function lato(key, latoK, pMod, alLimite, dx) {
  const R = reale(key, pMod), p = R.probs[latoK], qr = 1 / p, cart = diCart();
  // cartellini: "gioca da" solo dove il metodo è stato provato (prezzo di Pinnacle, quota fino a 3) e la spunta solo sulla giocata segnalata
  const minC = Math.max(qr + 0.10, qr * 1.08), soglia = !cart ? giocaDa(qr) : mercato === "c1x2" || !R.fonti.pinnacle || minC > 3 || qr * 1.4 < 1.6 ? Infinity : Math.max(minC, 1.6);
  const gioc = cart && attuale !== null ? cartAperti().find(x => x.i === attuale && x.mercato === CHIAVE_M[mercato] && x.linea === key && x.lato === latoK) : null;
  const buona = (b, v) => cart ? !!gioc && b === gioc.book && v >= minCart(gioc) : v >= soglia;
  const nomeLato = {over: "OVER", under: "UNDER", casa: "CASA", ospite: "OSPITE", "1": "1", X: "X", "2": "2"}[latoK];

  const q = (lineaDati(key) || {})[latoK] || {};
  const bk = Object.keys(BOOK).filter(b => q[b] > 1);
  const best = bk.length ? bk.reduce((a, b) => q[b] > q[a] ? b : a) : null;
  let liv = "", occ = null;
  if (attuale !== null) {
    const f = leggiFiltri(), merc = CHIAVE_M[mercato];
    for (const x of DATI.segnalazioni || []) {
      if (x.i !== attuale || x.mercato !== merc || x.linea !== key || x.lato !== latoK) continue;
      const l = visibile(x, f);
      if (ORDINE_LIV[l] > ORDINE_LIV[liv] || (l === liv && occ && x.quota > occ.quota)) { liv = l; occ = x; }
    }
  }
  // le tre stime della quota reale: evidenziata quella (o quelle) usate davvero
  const conPin = !!R.fonti.pinnacle;
  // Pinnacle compare con un numero solo: la quota del suo sito. Tolto il margine diventa la "quota reale", scritta sopra
  const det = [["Italiani", R.fonti.italiani, !conPin], ["Modello", R.fonti.modello, !conPin]]
    .map(([n, f, usata]) => `<span class="fonte ${!f ? "no" : usata ? "usata" : ""}"><i>${n}</i>${f && f[latoK] ? f2(1 / f[latoK]) : "–"}</span>`).join("");
  const daDove = !conPin ? "Reale: media di italiani e modello" : R.fonti.esteso ? "Reale: ricavata dalle altre linee di Pinnacle"
    : `Reale: Pinnacle ${q[PIN] > 1 ? f2(q[PIN]) + " " : ""}senza margine`;
  const usataTxt = conPin ? (R.fonti.esteso ? "Pinnacle esteso" : "Pinnacle") : "60% Italiani + 40% Modello";
  const chips = Object.keys(BOOK).map(b => { if (!q[b]) return `<span class="no"><b>${BOOK[b]}</b>–</span>`;
    const u = linkBook(attuale, CHIAVE_M[mercato], key, latoK, b), t = `<b>${BOOK[b]}</b>${f2(q[b])}${buona(b, q[b]) ? " ✓" : ""}`, c = buona(b, q[b]) ? "ok" : "";
    return u ? `<a class="${c}" href="${esc(u)}" target="_blank" rel="noopener noreferrer" title="${DI_CAMPIONATO.test(u) ? "Apre il campionato su " : "Apre la partita su "}${BOOK[b]}">${t} ↗</a>` : `<span class="${c}">${t}</span>`; }).join("")
    + (q[PIN] > 1 ? `<span class="pin tip" tabindex="0" data-tip="Quota che vedi sul sito di Pinnacle, solo per confronto. Tolto il margine diventa la quota reale scritta sopra.\nNessun link: dall'Italia il sito di Pinnacle non si apre."><b>Pinnacle</b>${f2(q[PIN])}</span>` : "");
  const sommario = best ? `Bookmaker · migliore <span class="${buona(best, q[best]) ? "ok" : ""}">${BOOK[best]} ${f2(q[best])}${buona(best, q[best]) ? " ✓" : ""}</span>`
                        : "Bookmaker · nessuna quota";
  // quote dei bookmaker italiani sempre in vista: in verde quelle da "gioca da" in su
  const books = attuale === null ? "" : `<div class="bk-vis"><span class="fonti-t">Bookmaker</span><div class="book">${chips}</div></div>`;
  const valore = best ? Math.round((q[best] / qr - 1) * 100) : null;
  let scartata = null;
  if (!liv && attuale !== null) {
    const f = leggiFiltri(), merc = CHIAVE_M[mercato];
    scartata = (DATI.segnalazioni || []).find(x => x.i === attuale && x.mercato === merc && x.linea === key && x.lato === latoK
                                              && passa(x, f) && x.margine != null && x.margine <= 0);
  }
  const testa = gioc ? `<div class="vtag cartellini">Cartellini · gioca ${nomeLato}<br>${BOOK[gioc.book] || esc(gioc.book)} ${f2(gioc.quota)} · da ${f2(minCart(gioc))} in su · <b>¼ di stake</b></div>` : scartata ? `<div class="vtag scart">Scartata: valore +${Math.round((scartata.quota / scartata.reale - 1) * 100)}% ma attesi contro (margine ${f2(scartata.margine)})</div>`
    : liv && liv !== "vicina"
    ? `<div class="vtag ${liv}">${NOME_LIV[liv]}${liv === "limite" && daProvare(occ) ? " – da provare" : ""} · gioca ${nomeLato} · <span class="tip" tabindex="0" data-tip="${esc(spiegaPunteggio({...occ, liv}))}">${occ.punteggio}/100 ⓘ</span>
       <br>${BOOK[occ.bookmaker] || occ.bookmaker} ${f2(occ.quota)} · valore +${Math.round((occ.quota / occ.reale - 1) * 100)}% · <b>${puntata({...occ, liv}).nome}</b></div>`
    : liv === "vicina" ? `<div class="vtag vicina">Quasi: serve ${f2(soglia)} · guarda Betaland</div>` : "";
  return {liv, lato: latoK, html: `<div class="lato ${dx ? "dx" : ""} ${gioc ? "sel-cartellini" : liv ? "sel-" + liv : ""}">${testa}
    <div class="pinr"><span class="tit">${nomeLato} · probabilità ${Math.round(p * 100)}%</span>
      <div class="qq"><div><span>Quota reale</span><b>${f2(qr)}</b></div><div class="gd"><span>Gioca da</span><b>${soglia < 99 ? f2(soglia) : "–"}</b></div></div>
      <div class="da-dove">${daDove}</div>
      <div class="fonti"><span class="fonti-t">${conPin ? "Altre stime" : "Stime"} <span class="tip" tabindex="0" data-tip="${esc(cart ? tipCart(usataTxt) : tipFonti(usataTxt))}">ⓘ</span></span>${det}</div></div>${books}</div>`};
}
function tipCart(usata) {
  return [`QUOTA REALE: la quota "giusta", senza il margine del bookmaker. Qui è calcolata con: ${usata}.`,
    `GIOCA DA: almeno +0,10 e +8% sopra la quota reale di Pinnacle, fino a quota 3. "–" = qui il metodo non è stato provato, non giocare. Per gli Over non vale su Snai e Sisal ("max 2 per giocatore"); Betaland è ancora in test.`, ``,
    `• Pinnacle: il più preciso, tolto il suo margine. Se c'è, conta solo lui.`,
    `• Pinnacle est. (esteso): calcolata dai cartellini attesi di Pinnacle.`,
    `• Italiani: media senza margine dei nostri bookmaker.`,
    `• Modello: i nostri cartellini attesi. Servono a capire la partita, non decidono la giocata.`].join("\n");
}
function tipFonti(usata) {
  return [`QUOTA REALE: la quota "giusta", senza il margine del bookmaker. Qui è calcolata con: ${usata}.`,
    `GIOCA DA: la quota minima per avere valore (quota reale + i filtri: almeno +0,10 e +3%). Se un bookmaker paga così o di più, c'è valore.`, ``,
    `DA DOVE VIENE (Pinnacle quando c'è, le altre per confronto):`,
    `• Pinnacle: il bookmaker più preciso al mondo, tolto il suo margine. Se c'è, conta solo lui.`,
    `• Pinnacle est. (esteso): Pinnacle non quota questa linea, ma da quelle che quota si ricavano i suoi corner attesi e si calcola anche questa.`,
    `• Italiani: media senza margine di Snai, Eurobet, Goldbet e Betaland.`,
    `• Modello: il nostro modello statistico sui corner.`,
    `Senza Pinnacle la quota reale è 60% Italiani + 40% Modello.`,
    `"–" = quella fonte non quota questa linea.`].join("\n");
}
const piu = (a, b) => LIVELLI.indexOf(a) >= LIVELLI.indexOf(b) ? a : b;
function badge(liv) { return liv ? `<div class="badge-l ${liv}">${NOME_LIV[liv]}</div>` : ""; }
function freccia(a, b, nomeA, nomeB) {
  // al centro: quale lato conviene (quello col livello più alto)
  const la = LIVELLI.indexOf(a.liv), lb = LIVELLI.indexOf(b.liv);
  if (Math.max(la, lb) < 2) return badge(piu(a.liv, b.liv));
  return la >= lb ? `<div class="badge-l ${a.liv}">◀ ${nomeA}</div>` : `<div class="badge-l ${b.liv}">${nomeB} ▶</div>`;
}
function nbPmf(mu, r, kmax = 45) {
  const p = r / (r + mu), out = [];
  for (let k = 0; k < kmax; k++) out.push(Math.exp(lgamma(k + r) - lgamma(r) - lgamma(k + 1) + r * Math.log(p) + k * Math.log(1 - p)));
  return out;
}
function righe(mu, r) {
  const base = Math.round(mu) + 0.5;
  const quotate = diCart() && attuale !== null ? Object.keys(DATI.prossime[attuale].cart?.[CHIAVE_M[mercato]] || {}).map(Number).filter(L => L % 1 === 0.5 && Math.abs(L - base) <= 5) : [];
  const linee = [...new Set([-3, -2, -1, 0, 1, 2, 3].map(d => base + d).filter(x => x > 0).concat(quotate))].sort((a, b) => a - b);
  const princ = Math.floor(mu) + 0.5;      // la linea più vicina agli attesi scritti nel titolo (9,2 attesi -> 9,5)
  return linee.map(L => {
    const pm = {over: pOver(L, mu, r), under: 1 - pOver(L, mu, r)}, n = L.toFixed(1).replace(".", ","), key = L.toFixed(1);
    const po = reale(key, pm).probs.over, pu = 1 - po;
    const wo = Math.max(Math.min(Math.round(po * 100), 92), 8), limite = Math.abs(mu - L) < LIMITE;
    const o = lato(key, "over", pm, limite, false), u = lato(key, "under", pm, limite, true), liv = piu(o.liv, u.liv);
    return `<div class="linea ${L === princ ? "princ" : ""} ${liv ? "liv-" + liv : ""}" data-key="${key}">
      ${o.html}
      <div class="centro"><div class="n"><span class="ou">Over / Under </span>${n}</div>${L === princ ? `<div class="tag">linea principale</div>` : ""}
        <div class="barra"><span class="o" style="width:${wo}%">${Math.round(po * 100)}%</span><span class="u">${Math.round(pu * 100)}%</span></div>${freccia(o, u, "OVER", "UNDER")}</div>
      ${u.html}
    </div>`;
  }).join("");
}
// differenza corner casa − ospite (da −44 a +44): stessa formula di distr_diff in Python
const VAR_DIFF = 1.22, rLarga = (mu, r) => mu * mu / Math.max(VAR_DIFF * (mu + mu * mu / r) - mu, 0.05);
function distrDiff(mc, rc, mt, rt) {
  const pc = nbPmf(mc, rLarga(mc, rc)), pt = nbPmf(mt, rLarga(mt, rt)), o = Array(89).fill(0);
  for (let a = 0; a < 45; a++) for (let b = 0; b < 45; b++) o[a - b + 44] += pc[a] * pt[b];
  const t = o.reduce((x, y) => x + y, 0); return o.map(v => v / t);
}
const probDiff = (o, h) => o.reduce((s, v, i) => s + (i - 44 + h > 0 ? v : 0), 0);
function righeHcp(u) {
  const dd = distrDiff(u.muC, u.c.r_casa, u.muT, u.c.r_osp), d = u.muC - u.muT;
  const pCasa = h => Math.min(Math.max(probDiff(dd, h), 1e-4), 1 - 1e-4);
  const base = -Math.round(d) + 0.5;
  const disp = Object.keys((attuale !== null && DATI.prossime[attuale].corner?.corner_hcp) || {}).map(Number);
  const linee = [...new Set([-2, -1, 0, 1, 2].map(x => base + x).concat(disp.filter(h => Math.abs(h - base) <= 3)))].sort((a, b) => a - b);
  const casa = $("casa").value, osp = $("osp").value, sg = h => (h > 0 ? "+" : "") + String(h).replace(".", ",");
  return linee.map(h => {
    const key = h.toFixed(1), limite = Math.abs(d + h) < LIMITE, pm = {casa: pCasa(h), ospite: 1 - pCasa(h)};
    const p = reale(key, pm).probs.casa;
    const a = lato(key, "casa", pm, limite, false), b = lato(key, "ospite", pm, limite, true), liv = piu(a.liv, b.liv);
    const w = Math.max(Math.min(Math.round(p * 100), 92), 8);
    return `<div class="linea ${liv ? "liv-" + liv : ""}" data-key="${key}">${a.html}
      <div class="centro"><div class="n">Handicap ${sg(h)}</div><div class="tag">${esc(casa)} ${sg(h)} · ${esc(osp)} ${sg(-h)}</div>
        <div class="barra"><span class="o" style="width:${w}%">${Math.round(p * 100)}%</span><span class="u">${Math.round((1 - p) * 100)}%</span></div>${freccia(a, b, esc(casa), esc(osp))}</div>
      ${b.html}</div>`;
  }).join("");
}
function righe1x2(u) {
  const dd = distrDiff(u.muC, u.c.r_casa, u.muT, u.c.r_osp);
  const p1 = probDiff(dd, 0), px = dd[44], p2 = Math.max(1 - p1 - px, 1e-4);
  const pm = {"1": p1, "X": px, "2": p2};
  const x = [["1", p1, `1 · ${$("casa").value}`], ["X", px, "X · stesso numero"], ["2", p2, `2 · ${$("osp").value}`]].map(([k, pr, nome]) => {
    const l = lato("0.0", k, pm, false, false);
    return {liv: l.liv, html: `<div><div class="n" style="font-weight:700;text-align:center">${esc(nome)}</div>
      <div style="text-align:center;font-size:12px;color:var(--muted)">modello ${Math.round(pr * 100)}%</div>${badge(l.liv)}${l.html}</div>`};
  });
  const liv = x.reduce((a, b) => piu(a, b.liv), "");
  return `<p class="hint" style="margin:0 0 10px">Quale squadra batte più corner (X = stesso numero). Attesi ${f2(u.muC)} contro ${f2(u.muT)}.</p>
    <div class="linea tre ${liv ? "liv-" + liv : ""}" data-key="0.0">${x.map(v => v.html).join("")}</div>`;
}
const attCart = m => { const a = attuale === null ? null : DATI.prossime[attuale].att_cart; return a && (a.mod?.[m] || a.pin?.[m]) || null; };
function righe1x2Cart(a, b) {
  // X corretta del 17%: su 8.259 partite il pareggio di cartellini esce un po' più spesso del calcolo semplice
  const pa = nbPmf(a[0], a[1], 25), pb = nbPmf(b[0], b[1], 25); let p1 = 0, px = 0, p2 = 0;
  pa.forEach((x, i) => pb.forEach((y, j) => { if (i > j) p1 += x * y; else if (i < j) p2 += x * y; else px += x * y; }));
  px *= 1.175; const t = p1 + px + p2, pm = {"1": p1 / t, X: px / t, "2": p2 / t};
  return `<div class="linea tre" data-key="0.0">${[["1", `1 · ${$("casa").value}`], ["X", "X · stesso numero"], ["2", `2 · ${$("osp").value}`]].map(([k, nome]) =>
    `<div><div class="n" style="font-weight:700;text-align:center">${esc(nome)}</div><div style="text-align:center;font-size:12px;color:var(--muted)">modello ${Math.round(pm[k] * 100)}%</div>${lato("0.0", k, pm, false, false).html}</div>`).join("")}</div>`;
}
function mostraAttesiCart() {
  const ok = !!(attCart("cart") && attCart("cart_casa") && attCart("cart_ospite")); $("box-cart").hidden = !ok;
  if (!ok) { if (diCart()) mercato = "tot"; return; }
  const a = DATI.prossime[attuale].att_cart;
  for (const [id, m] of [["kc", "cart_casa"], ["kt", "cart_ospite"], ["ktot", "cart"]]) {
    $(id).textContent = f2(attCart(m)[0]);
    $(id + "p").textContent = !a.mod?.[m] ? "secondo Pinnacle" : a.pin?.[m] ? `Pinnacle ${f2(a.pin[m][0])}` : "cartellini attesi";
  }
  $("kcl").textContent = `Cartellini ${$("casa").value}`; $("ktl").textContent = `Cartellini ${$("osp").value}`;
  $("info-cart").textContent = `${a.media ? `Media del campionato: ${f2(a.media)} cartellini a partita. ` : ""}Contano le due squadre, il campionato e chi è favorito; l'arbitro no, perché si sa troppo tardi.`;
  const cc = cartAperti().filter(x => x.i === attuale);
  for (const m of ["ccasa", "cosp", "ctot"]) { const n = cc.filter(x => M_DA_CHIAVE[x.mercato] === m).length, el = $("occ-" + m); el.hidden = !n; if (n) { el.className = "occ cartellini"; el.textContent = "Da giocare"; } }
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

function segnaMercati() {
  // sui pulsanti dei mercati: quante occasioni ha questa partita e la migliore
  const f = leggiFiltri(), per = {};
  if (attuale !== null) for (const x of DATI.segnalazioni || []) {
    if (x.i !== attuale) continue;
    const liv = visibile(x, f);
    if (!liv || liv === "vicina") continue;
    const m = M_DA_CHIAVE[x.mercato];
    per[m] = per[m] || {liv: "", linee: new Set()};
    per[m].linee.add(`${x.linea}|${x.lato}`); per[m].liv = piu(per[m].liv, liv);
  }
  for (const m of ["casa", "osp", "tot", "1x2", "hcp"]) {
    const el = $("occ-" + m), o = per[m];
    el.hidden = !o;
    if (o) { el.className = "occ " + o.liv; el.innerHTML = `${o.linee.size}<span class="occ-l"> ${o.linee.size === 1 ? "occasione" : "occasioni"}</span> · ${NOME_LIV[o.liv]}`; }
  }
}

function mostraOccPartita() {
  // in cima al mercato: tutte le occasioni della partita aperta, toccale per andare alla linea
  const box = $("occ-partita");
  if (attuale === null || typeof occasioniTutte !== "function" || !$("f-ord")) { box.hidden = true; return; }
  const el = occasioniTutte().filter(x => x.i === attuale)
    .sort((a, b) => ORDINE_LIV[b.liv] - ORDINE_LIV[a.liv] || b.punteggio - a.punteggio);
  const cart = cartAperti().filter(x => x.i === attuale);
  box.hidden = false;
  const boxCart = cart.map(x => `<div class="op cartellini"><span class="badge-l cartellini">Cartellini</span>
      <span><span class="g">${esc(etichetta(x, x))} · ${NOME_M[x.mercato]}</span><br><span class="s">giusta ${f2(x.reale)} · gioca da ${f2(minCart(x))} in su</span></span>
      <span class="q">${BOOK[x.book] || esc(x.book)} ${f2(x.quota)}<br><span class="stake">¼ di stake</span></span></div>${apriBook(x.i, x.mercato, x.linea, x.lato, x.book)}`).join("");
  if (!el.length) {
    box.innerHTML = `<h3>Da giocare in questa partita</h3>` + (boxCart || `<p class="hint" style="margin:0">Niente da giocare in questa partita.</p>`);
    return;
  }
  const p = DATI.prossime[attuale], merc = CHIAVE_M[mercato];
  const legate = el.filter(x => ["errore", "forte", "buona"].includes(x.liv)).length;
  box.innerHTML = `<h3>Da giocare in questa partita · ${el.length + cart.length}</h3>`
    + (legate >= 2 ? `<p class="avviso-legate">⚠ ${legate} linee della stessa partita sono legate tra loro (se esce una, spesso esce anche l'altra): <b>in tutto non superare 1½ stake</b>. Gioca prima la migliore.</p>` : "")
    + el.map((x, k) => {
    const squadra = x.mercato === "corner_casa" ? ` ${p.casa}` : x.mercato === "corner_ospite" ? ` ${p.trasferta}` : "";
    return `<button class="op ${x.liv} ${x.mercato === merc ? "sel" : ""}" data-k="${k}">
      <span class="badge-l ${x.liv}">${NOME_LIV[x.liv]}${x.liv === "limite" && daProvare(x) ? "<br>da provare" : ""} ${infoLiv(x.liv === "limite" && daProvare(x) ? "prova" : x.liv)}</span>
      <span><span class="g">${esc(etichetta(x, p))} · ${NOME_M[x.mercato]}${esc(squadra)}</span><br>
        <span class="s">reale ${f2(x.reale)} · valore +${Math.round((x.quota / x.reale - 1) * 100)}%${x.margine != null ? ` · ${x.margine > 0 ? "+" : ""}${f2(x.margine)} corner dagli attesi` : ""}</span></span>
      <span class="q">${BOOK[x.bookmaker] || esc(x.bookmaker)} ${f2(x.quota)}<br><span class="stake">${puntata(x).nome}</span></span>
    </button>${apriBook(x.i, x.mercato, x.linea, x.lato, x.bookmaker)}`;
  }).join("") + boxCart;
  box.querySelectorAll("button.op").forEach(b => b.addEventListener("click", () => {
    const x = el[+b.dataset.k];
    mercato = M_DA_CHIAVE[x.mercato]; mostraMercato();
    const riga = document.querySelector(`#righe .linea[data-key="${x.linea}"]`);
    if (riga) { riga.scrollIntoView({behavior: "smooth", block: "center"}); riga.classList.remove("lampo"); void riga.offsetWidth; riga.classList.add("lampo"); }
  }));
}

function mostraMercato() {
  if (ultimo) mostraAttesiCart();
  $("sez-mercato").classList.toggle("fam-cart", diCart());
  mostraH2H();
  mostraOccPartita();
  if (typeof leggiFiltri === "function" && $("f-ord")) segnaMercati();
  if (!ultimo) return;
  const u = ultimo, c = u.c;
  const leg = `<details class="box legenda-d"><summary>Legenda e come leggere le linee</summary>
    <p class="hint" style="margin:6px 0 8px">Per ogni esito: la <b>quota reale</b> (Pinnacle senza margine; se manca, bookmaker italiani + modello), la probabilità che esca e il <b>"gioca da"</b>. Apri <b>Bookmaker</b> per vedere Snai, Eurobet, Goldbet e Betaland: in verde quelle sopra "gioca da". La barra mostra le probabilità.</p>
    <div class="legenda">
    <span><span class="badge-l errore">★ Errore di linea</span> linea del bookmaker spostata di almeno 1 corner dagli attesi, o quota molto più alta degli altri, e in più rispetta le regole di una Forte o Buona</span>
    <span><span class="badge-l forte">★ Forte</span> Pinnacle quota la linea, valore ≥ 12% e attesi a favore</span>
    <span><span class="badge-l buona">Buona</span> linea oltre 0,5 corner dagli attesi (Pinnacle o Pinnacle esteso)</span>
    <span><span class="badge-l vicina">Da controllare</span> non da giocare: il vantaggio è troppo piccolo</span>
    <span>A meno di 8 ore dalla partita i segnali corner spariscono (nel backtest tardi non rendono). Il <b>riquadro colorato</b> è il lato da giocare.</span></div></details>`;
  if (diCart()) {
    const [nome, k] = {ctot: ["Cartellini totali", "cart"], ccasa: [`Cartellini ${$("casa").value} (squadra di casa)`, "cart_casa"], cosp: [`Cartellini ${$("osp").value} (squadra ospite)`, "cart_ospite"], c1x2: ["1X2 cartellini", ""]}[mercato];
    const cc = attCart("cart_casa"), ct = attCart("cart_ospite"), quote = !!DATI.prossime[attuale].cart?.[CHIAVE_M[mercato]];
    $("titolo-mercato").innerHTML = `${esc(nome)} <small>· ${k ? "attesi " + f2(attCart(k)[0]) : `${esc($("casa").value)} ${f2(cc[0])} - ${f2(ct[0])} ${esc($("osp").value)}`}</small>`;
    $("righe").innerHTML = `<p class="hint" style="margin:0 0 10px">${quote ? "" : "Le quote dei cartellini non ci sono ancora: di solito escono negli ultimi giorni. Intanto vedi le nostre stime. "}${mercato === "c1x2" ? "Metodo ancora <b>in test</b>: guarda, ma non giocare." : "Gioca i cartellini <b>solo quando vedi il riquadro viola “Cartellini”</b>: è la giocata della notifica. Su Snai e Sisal il mercato è “max 2 per giocatore” (il rosso vale 1): aiuta gli Under, mentre gli Over sono in test. Anche Betaland è in test."}</p>` + (k ? righe(...attCart(k)) : righe1x2Cart(cc, ct));
    $("testa-m").innerHTML = k ? `<span>OVER</span><span class="c">LINEA · PROBABILITÀ</span><span class="d">UNDER</span>` : "";
  } else if (mercato === "1x2" || mercato === "hcp") {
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
  // se nel mercato ci sono linee da giocare, le altre si attenuano
  const conValore = !!$("righe").querySelector(".linea.liv-errore, .linea.liv-errprova, .linea.liv-forte, .linea.liv-buona, .linea.liv-limite");
  $("righe").classList.toggle("ha-valore", conValore);
  const nasc = conValore ? $("righe").querySelectorAll(".linea:not(.liv-errore):not(.liv-errprova):not(.liv-forte):not(.liv-buona):not(.liv-limite):not(.princ)").length : 0;
  $("righe").classList.toggle("compatto", nasc > 0 && !tutteLinee);
  $("tutte-linee").hidden = !nasc;
  $("tutte-linee").textContent = tutteLinee ? "Mostra solo le linee con valore" : `Mostra tutte le linee (+${nasc})`;
}
let tutteLinee = false;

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
  $("mc").textContent = f2(muC);
  $("mt").textContent = f2(muT);
  $("mtot").textContent = f2(tot);
  $("mcl").textContent = `Corner ${$("casa").value}`;
  $("mtl").textContent = `Corner ${$("osp").value}`;
  $("info").innerHTML = `Media del campionato: ${f2(c.media_tot)} corner a partita. ` +
    (conQuote ? `Favorito: casa ${Math.round(p1 * 100)}% · ospite ${Math.round(p2 * 100)}%. ` : `<span class="warn">Senza quote 1X2: favorito stimato con valori medi.</span> `) +
    (conGol ? `Gol attesi: ${f2(golAttesi(pg))}.` : "");
  ultimo = {c, tot, muC, muT};
  testaPartita();
  mostraMercato();
}

const GIORNI = ["domenica", "lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato"];
let giornoSel = "", listaIntera = false;
function testaPartita() {
  const p = attuale === null ? null : DATI.prossime[attuale];
  $("tp-nome").textContent = p ? p.nome : `${$("casa").value} - ${$("osp").value}`;
  const d = p && new Date(p.inizio);
  $("tp-info").textContent = p ? `${GIORNI[d.getDay()]} ${d.getDate()}/${d.getMonth() + 1}, ore ${d.toLocaleTimeString("it-IT", {hour: "2-digit", minute: "2-digit"})} · ${p.campionato}` : `Calcolo manuale · ${$("camp").value}`;
}
function disegnaLista() {
  const testo = $("cerca").value.trim().toLowerCase(), camp = $("filtro").value;
  const migliore = {};
  for (const x of segnCorrenti.concat(cartAperti())) {
    const gioca = GIOCO.includes(x.liv);
    if (!gioca) continue;
    let m = migliore[x.i];
    if (m && m.gioca && !gioca) continue;
    if (!m || (gioca && !m.gioca)) m = migliore[x.i] = {liv: "", n: 0, gioca};
    m.n++; if (ORDINE_LIV[x.liv] > ORDINE_LIV[m.liv]) m.liv = x.liv;
  }
  // giocata già notificata ma con la quota ora sparita o scesa: la partita resta segnata, in chiaro
  for (const l of GIOCO) for (const r of aperte(l)) {
    if (r.i < 0 || !r.stake || migliore[r.i]?.gioca) continue;
    const m = migliore[r.i] = migliore[r.i] || {liv: "", n: 0, gioca: false, gia: true};
    m.n++; if (ORDINE_LIV[l] > ORDINE_LIV[m.liv]) m.liv = l;
  }
  const solo = $("solo-occ") && $("solo-occ").checked;
  const tutti = DATI.prossime.filter(p => (!solo || migliore[DATI.prossime.indexOf(p)]?.gioca) && (!camp || p.campionato === camp) &&
    (!testo || p.nome.toLowerCase().includes(testo) || p.casa.toLowerCase().includes(testo) || p.trasferta.toLowerCase().includes(testo)));
  // un pulsante per giorno, con quante partite ha e un pallino se c'è un'occasione
  const giorni = new Map();
  for (const p of tutti) {
    const d = new Date(p.inizio), k = d.toDateString(), m = migliore[DATI.prossime.indexOf(p)];
    const g = giorni.get(k) || {nome: `${GIORNI[d.getDay()].slice(0, 3)} ${d.getDate()}/${d.getMonth() + 1}`, n: 0, liv: ""};
    g.n++; if (m && !m.gia && ORDINE_LIV[m.liv] > ORDINE_LIV[g.liv]) g.liv = m.liv;
    giorni.set(k, g);
  }
  if (!giorni.has(giornoSel)) giornoSel = "";
  const btn = (k, nome, n, liv) => `<button class="g-btn ${k === giornoSel ? "on" : ""}" aria-pressed="${k === giornoSel}" data-g="${k}">${nome} <small>${n}</small>${liv ? `<i class="${liv}" role="img" aria-label="c'è un'occasione: ${NOME_LIV[liv]}" title="${NOME_LIV[liv]}"></i>` : ""}</button>`;
  $("giorni").innerHTML = giorni.size > 1 ? btn("", "Tutti", tutti.length, "") + [...giorni].map(([k, g]) => btn(k, g.nome[0].toUpperCase() + g.nome.slice(1), g.n, g.liv)).join("") : "";
  const el = tutti.filter(p => !giornoSel || new Date(p.inizio).toDateString() === giornoSel);
  let html = "", ultimo = "";
  const MAX_TEL = 8, corta = matchMedia("(max-width: 800px)").matches && !listaIntera && el.length > MAX_TEL + 2;
  // sul telefono le prime 8, più tutte quelle con una giocata segnata
  (corta ? el.filter((p, n) => n < MAX_TEL || migliore[DATI.prossime.indexOf(p)]) : el).forEach(p => {
    const d = new Date(p.inizio);
    const g = `${GIORNI[d.getDay()]} ${d.getDate()}/${d.getMonth() + 1}`;
    if (g !== ultimo) { html += `<div class="giorno">${g}</div>`; ultimo = g; }
    const ora = d.toLocaleTimeString("it-IT", {hour: "2-digit", minute: "2-digit"});
    const idx = DATI.prossime.indexOf(p), m = migliore[idx];
    const tag = m?.gia ? `<span class="occ gia ${m.liv}" title="Già segnalata: ora la quota non c'è più o è scesa">${NOME_LIV[m.liv]} · già segnalata</span>` : m ? `<span class="occ ${m.liv}">${NOME_LIV[m.liv]}${m.n > 1 ? ` · ${m.n}` : ""}</span>` : "";
    html += `<button class="partita ${m && !m.gia ? "con-" + m.liv : ""} ${idx === attuale ? "sel" : ""}" data-i="${idx}"><span class="ora">${ora}</span>
      <span class="nome">${esc(p.nome)}</span>${tag}<span class="camp">${esc(p.campionato)}</span></button>`;
  });
  if (corta) html += `<button class="g-btn piu" id="lista-piu">Mostra tutte le ${el.length} partite</button>`;
  // controllo automatico: una partita che il programma non riesce a mostrare non deve sparire in silenzio
  const perse = [...new Set((DATI.perse || []).map(x => x.replace(/None - None/, "nome della partita non arrivato")))];
  const avviso = perse.length ? `<details class="hint" style="margin-top:10px"><summary>⚠ ${perse.length === 1 ? "Una partita non mostrata" : perse.length + " partite non mostrate"}: squadre da riconoscere</summary>${perse.map(esc).join("<br>")}</details>` : "";
  $("lista").innerHTML = (html || `<p class="hint">Nessuna partita trovata.</p>`) + avviso;
}
const NOME_M = {corner: "Corner totali", corner_casa: "Corner casa", corner_ospite: "Corner ospite",
                corner_1x2: "1X2 corner", corner_hcp: "Handicap corner",
                cart: "Cartellini totali", cart_casa: "Cartellini casa", cart_ospite: "Cartellini ospite", cart_1x2: "1X2 cartellini"};
const M_DA_CHIAVE = {corner: "tot", corner_casa: "casa", corner_ospite: "osp", corner_1x2: "1x2", corner_hcp: "hcp", cart: "ctot", cart_casa: "ccasa", cart_ospite: "cosp", cart_1x2: "c1x2"};
function etichetta(x, p) {
  const sg = h => (h > 0 ? "+" : "") + String(h).replace(".", ",");
  if (x.mercato === "corner_1x2" || x.mercato === "cart_1x2") { const c = x.mercato === "cart_1x2" ? "cartellini" : "corner"; return `${x.lato} · ${x.lato === "1" ? p.casa + " più " + c : x.lato === "2" ? p.trasferta + " più " + c : "stesso numero di " + c}`; }
  if (x.mercato === "corner_hcp") { const h = parseFloat(x.linea); return x.lato === "casa" ? `${p.casa} ${sg(h)} corner` : `${p.trasferta} ${sg(-h)} corner`; }
  return `${x.lato === "over" ? "Over" : "Under"} ${x.linea.replace(".", ",")}`;
}
const FILTRI = ["f-cerca", "f-liv", "f-ord", "f-diff", "f-ev", "f-qmin", "f-qmax", "f-merc", "f-lato", "f-book", "f-camp", "f-dist", "f-anom"];
const CHECK = ["f-anom"];
function leggiFiltri() {
  const n = id => { const v = parseFloat(String($(id).value).replace(",", ".")); return isFinite(v) ? v : null; };
  return {cerca: $("f-cerca").value.trim().toLowerCase(), liv: $("f-liv").value, ord: $("f-ord").value, diff: parseFloat($("f-diff").value), ev: parseFloat($("f-ev").value) / 100,
          qmin: n("f-qmin"), qmax: n("f-qmax"), merc: $("f-merc").value, lato: $("f-lato").value, book: $("f-book").value,
          camp: $("f-camp").value, dist: parseFloat($("f-dist").value), vic: true, lim: true, anom: $("f-anom").checked};
}
const passa = (x, f) => x.diff >= f.diff - 1e-9 && x.quota / x.reale - 1 >= f.ev - 1e-9;
const conLinea = m => m !== "corner_1x2";
const ORE_TARDI = 8;   // backtest: a meno di ~6 ore dalla partita le quote italiane sono già allineate
// Senza Pinnacle sulla partita ma con linea oltre 0,5 dagli attesi: nel backtest circa +22% su meno di 20 giocate.
// Resta "Al limite" ma viene segnata "da provare", per verificarla in prova.
function daProvare(x) {
  const frac = x.h2h_n ? x.h2h_si / x.h2h_n : null, contro = frac !== null && x.h2h_n >= 2 && frac <= 0.34;
  return x.fonti !== "P" && x.fonti !== "PE" && x.margine != null && x.margine > LIMITE && !contro;
}
function oreAlla(x) { return (new Date(x.inizio) - Date.now()) / 3.6e6; }
const IN_PROVA = ["corner_hcp", "corner_1x2"];
function livello(x, f) {
  // Regole costruite sul backtest Pinnacle (quote all'apertura, senza vantaggio dal futuro):
  //  valore ≥ 12%: ROI +23%   ·   margine dagli attesi > 0,5: ROI +20%   ·   attesi contro: ROI ~0 (scartate)
  const m = x.margine, ev = x.quota / x.reale - 1, pin = x.fonti === "P", est = x.fonti === "PE";
  if (m != null && m <= 0) return "";                                   // attesi contro: scartata
  if (!passa(x, f)) return x.quota >= x.reale ? "vicina" : "";
  const frac = x.h2h_n ? x.h2h_si / x.h2h_n : null, contro = frac !== null && x.h2h_n >= 2 && frac <= 0.34;
  const lontana = m == null || m > LIMITE;
  let liv;
  // Pinnacle quota la linea:   valore ≥ 12% (attesi a favore) → ROI +32%   ·   margine > 0,5 → ROI +26%
  // Pinnacle esteso (linea non quotata da Pinnacle): margine > 0,5 → ROI +17%; il solo valore non basta
  if (pin && ev >= 0.12 && !contro) liv = "forte";
  else if (pin && lontana && m != null && !contro) liv = "buona";
  else if (est && lontana && m != null && !contro) liv = "buona";
  else liv = "limite";                                                    // senza Pinnacle o regole non soddisfatte
  const tardi = oreAlla(x) < ORE_TARDI;
  // Errore di linea: confermato solo se è anche Forte o Buona (backtest: +36%, CLV +9,6%, contro +4% degli altri errori)
  if (x.linea_spostata || x.fuori_linea || ev > 0.4)
    return ev <= 0.4 && !tardi && !IN_PROVA.includes(x.mercato) && (liv === "forte" || liv === "buona") ? "errore" : "errprova";
  if (tardi) liv = liv === "forte" ? "buona" : "limite";
  if (IN_PROVA.includes(x.mercato)) liv = "limite";       // handicap e 1X2: non ancora verificati
  return liv;
}
// Stake in unità: Kelly (probabilità × quota − 1) / (quota − 1) confrontato con quello di una giocata tipo
// (valore +10% a quota 1,90 = 1 stake intero), ridotto per livello e arrotondato a ¼ di stake.
const FATTORE_LIV = {errore: 1, errprova: 0.25, forte: 1, buona: 0.75, limite: 0.5, vicina: 0};
const KELLY_TIPO = (0.10) / (1.90 - 1);
const NOME_STAKE = {1: "Stake intero", 0.75: "¾ di stake", 0.5: "½ stake", 0.25: "¼ di stake", 0.1: "1/10 di stake"};
function puntata(x) {
  const k = (x.prob * x.quota - 1) / (x.quota - 1);
  if (!(k > 0)) return {u: 0, nome: "", kelly: 0};
  const liv = x.liv || livello(x, leggiFiltri());
  const fatt = liv === "limite" && daProvare(x) ? 0.25 : (FATTORE_LIV[liv] ?? 0.5);
  // il fattore è anche il massimo: Forte fino a intero, errore confermato intero, Buona ¾, Al limite ½, errore in prova ¼
  const u = Math.min(fatt, Math.max(0.25, Math.round(4 * k / KELLY_TIPO * fatt) / 4));
  return {u, nome: NOME_STAKE[u], kelly: k, fatt};
}
function spiegaPunteggio(x) {
  const pz = x.parti || {}, sg = n => (n > 0 ? "+" : "") + String(n).replace(".", ",");
  const conf = c => c === null || c === undefined ? "non disponibile" : c ? "d'accordo" : "contrario";
  const pt = puntata(x);
  const sbaglio = x.linea_spostata ? `il bookmaker mette la linea centrale a ${String(x.linea_book).replace(".", ",")}, gli attesi sono ${f2(x.attesi)}${x.linea_pin != null ? ` (Pinnacle ${String(x.linea_pin).replace(".", ",")})` : ""}`
                : x.fuori_linea ? "paga almeno il 12% più di tutti gli altri bookmaker" : "quota oltre il 40% sopra la reale, verifica";
  const motivo = {errore: `ERRORE DI LINEA CONFERMATO: ${sbaglio}. Rispetta anche le regole di una Forte o Buona (nel backtest: ROI +36%)`,
    errprova: `ERRORE IN PROVA: ${sbaglio}. ${IN_PROVA.includes(x.mercato) ? "Handicap e 1X2 corner non sono ancora verificati (nel backtest gli errori hanno CLV +10%, ma su sole 26 giocate)" : oreAlla(x) < ORE_TARDI ? "Mancano poche ore alla partita" : x.fonti !== "P" && x.fonti !== "PE" ? "Pinnacle non quota la partita (nel backtest: ROI −4%)" : "Non rispetta le regole di una Forte o Buona (nel backtest: ROI +4%)"}`,
    forte: "FORTE: Pinnacle quota la linea, valore ≥ 12% e attesi a favore (nel backtest: ROI +32%)",
    buona: x.fonti === "PE" ? "BUONA: Pinnacle esteso (linea non quotata da Pinnacle) e linea oltre 0,5 corner dagli attesi (nel backtest: ROI +17%)"
                            : "BUONA: Pinnacle quota la linea e la linea è oltre 0,5 corner dagli attesi (nel backtest: ROI +26%)",
    limite: IN_PROVA.includes(x.mercato) ? "AL LIMITE: handicap e 1X2 corner non sono ancora verificati (nel backtest, senza errore di linea, CLV circa zero)" : daProvare(x) ? "AL LIMITE – DA PROVARE: Pinnacle non quota la partita, ma la linea è oltre 0,5 corner dagli attesi (nel backtest circa +22% su meno di 20 giocate: da verificare in prova)"
          : x.fonti !== "P" && x.fonti !== "PE" ? "AL LIMITE: Pinnacle non quota la partita (non verificato dal backtest)"
          : x.fonti === "PE" && x.quota / x.reale - 1 >= 0.12 ? "AL LIMITE: Pinnacle esteso con valore alto ma linea vicina agli attesi (nel backtest non rende)" : x.margine != null && x.margine <= LIMITE ? "AL LIMITE: valore sotto 12% e linea entro 0,5 corner dagli attesi" : "AL LIMITE: scontri diretti contro o partita troppo vicina",
    vicina: "DA CONTROLLARE: sopra la quota reale ma sotto il vantaggio minimo"}[x.liv] || "";
  const tardi = oreAlla(x) < ORE_TARDI ? [`ATTENZIONE: mancano meno di ${ORE_TARDI} ore, livello abbassato (nel backtest le quote tardive non rendono)`, ``] : [];
  return [motivo, ``, ...tardi, `Quota ${f2(x.quota)} contro reale ${f2(x.reale)}: ${x.diff >= 0 ? "+" : ""}${f2(x.diff)} di quota`, ``, `PUNTEGGIO ${x.punteggio}/100 (serve per l'ordine)`,
    `• Valore +${Math.round((x.quota / x.reale - 1) * 100)}% → ${sg(pz.v)} su 35 (pieno da +20%)`,
    `• Margine dagli attesi ${x.margine == null ? "–" : sg(Math.round(x.margine * 100) / 100) + " corner"} → ${sg(pz.m)} su 30 (pieno da 1,01)`,
    `• Pinnacle ${conf(x.pin_ok)} (15) · modello ${conf(x.mod_ok)} (10) · bookmaker italiani ${conf(x.it_ok)} (5) → ${pz.c} su 30`,
    `• Scontri diretti ${x.h2h_n ? `${x.h2h_si} vinte su ${x.h2h_n}` : "nessuno"} → ${sg(pz.h)} (±5)`,
    ``, `STAKE: ${pt.nome}`,
    `Kelly ${(pt.kelly * 100).toFixed(1).replace(".", ",")}% (giocata tipo ${(KELLY_TIPO * 100).toFixed(1).replace(".", ",")}% = stake intero) × ${pt.fatt}`].join("\n");
}
const TIP_CONFERME = "Conferme: ✓ = quella fonte, da sola, darebbe valore a questa quota.\n• Pinnacle: quota Pinnacle senza margine (la più precisa)\n• book: media degli altri bookmaker italiani senza margine\n• modello: il nostro modello statistico sui corner\n• scontri: quante volte la giocata sarebbe uscita negli scontri diretti degli ultimi 2 anni";
(function () {
  const t = document.createElement("div"); t.id = "tooltip"; document.body.appendChild(t);
  let fisso = null;
  const mostra = el => {
    t.textContent = el.dataset.tip; t.style.display = "block";
    const r = el.getBoundingClientRect(), w = t.offsetWidth, h = t.offsetHeight;
    let x = Math.min(Math.max(8, r.right - w), window.innerWidth - w - 8), y = r.bottom + 6;
    if (y + h > window.innerHeight - 8) y = Math.max(8, r.top - h - 6);
    t.style.left = x + "px"; t.style.top = y + "px";
  };
  const nascondi = () => { t.style.display = "none"; fisso = null; };
  document.addEventListener("mouseover", e => { const el = e.target.closest(".tip"); if (el) mostra(el); });
  document.addEventListener("mouseout", e => { if (e.target.closest(".tip") && !fisso) t.style.display = "none"; });
  document.addEventListener("click", e => {          // telefono: tocca per aprire/chiudere
    const el = e.target.closest(".tip");
    if (el) { if (fisso === el) nascondi(); else { mostra(el); fisso = el; } e.preventDefault(); e.stopPropagation(); }
    else if (fisso) nascondi();
  }, true);
  window.addEventListener("scroll", () => { if (!fisso) t.style.display = "none"; else mostra(fisso); }, true);
})();
function perche(x) {
  const v = (b, n) => b === null || b === undefined ? "" : `${n} ${b ? "✓" : "✗"}`;
  const fonte = {P: "quota reale: Pinnacle", PE: "quota reale: Pinnacle esteso"}[x.fonti] || "quota reale: senza Pinnacle";
  const sg = n => (n > 0 ? "+" : "") + f2(n);
  return [fonte, x.margine == null ? "" : `margine ${sg(x.margine)} corner`, v(x.pin_ok, "Pinnacle"), v(x.it_ok, "book"),
          v(x.mod_ok, "modello"), x.h2h_n ? `scontri ${x.h2h_si}/${x.h2h_n}` : "", `punteggio ${x.punteggio}`].filter(Boolean).join(" · ");
}
// Solo i metodi buoni finiscono in pagina. Al limite, errori in prova e tardive (ROI vicino a zero nel backtest) restano
// nel registro ma non si mostrano: "se non sono buone, non sono buone".
const visibile = (x, f) => { const l = livello(x, f); return l === "vicina" ? l : GIOCO.includes(l) && oreAlla(x) >= ORE_TARDI ? l : ""; };
const ORDINE_LIV = {errore: 5, forte: 4, buona: 3, cartellini: 2.8, errprova: 2.5, limite: 2, vicina: 1, "": 0};
function occasioni() {
  // una riga per linea ed esito: il bookmaker migliore, con gli altri che hanno valore
  const f = leggiFiltri(), gruppi = new Map();
  for (const x of DATI.segnalazioni || []) {
    if ((f.merc && x.mercato !== f.merc) || (f.lato && x.lato !== f.lato) || (f.camp && x.campionato !== f.camp)) continue;
    if (f.cerca && !x.partita.toLowerCase().includes(f.cerca)) continue;
    if (conLinea(x.mercato) && x.dist > f.dist + 1e-9) continue;
    if (f.book && x.bookmaker !== f.book) continue;
    if (!f.anom && x.quota / x.reale - 1 > 0.4) continue;
    const liv = visibile(x, f);
    if (!liv || liv === "vicina" || (f.liv && liv !== f.liv)) continue;
    if (liv !== "vicina" && ((f.qmin !== null && x.quota < f.qmin) || (f.qmax !== null && x.quota > f.qmax))) continue;
    const k = `${x.i}|${x.mercato}|${x.linea}|${x.lato}`, g = gruppi.get(k);
    const voce = {...x, liv, altri: []};
    if (!g) gruppi.set(k, voce);
    else if (x.quota > g.quota) { voce.altri = g.altri.concat([[g.bookmaker, g.quota, g.liv]]); gruppi.set(k, voce); }
    else g.altri.push([x.bookmaker, x.quota, liv]);
  }
  const el = [...gruppi.values()];
  const ev = x => x.quota / x.reale - 1;
  const ce = x => x.liv === "limite" && daProvare(x) ? 1 : 0;
  if (f.ord === "punti") el.sort((a, b) => ORDINE_LIV[b.liv] - ORDINE_LIV[a.liv] || ce(b) - ce(a) || b.punteggio - a.punteggio);
  else if (f.ord === "prob") el.sort((a, b) => (b.liv !== "vicina") - (a.liv !== "vicina") || b.prob - a.prob || ev(b) - ev(a));
  else if (f.ord === "valore") el.sort((a, b) => (b.liv !== "vicina") - (a.liv !== "vicina") || ev(b) - ev(a));
  else el.sort((a, b) => a.inizio.localeCompare(b.inizio) || ORDINE_LIV[b.liv] - ORDINE_LIV[a.liv]);
  return el;
}
function occasioniTutte() {
  // per calendario e pulsanti dei mercati: tutte le occasioni giocabili, senza ricerca né filtro livello
  const campi = ["f-cerca", "f-liv", "f-merc", "f-lato", "f-book", "f-camp", "f-qmin", "f-qmax"], salva = campi.map(id => $(id).value);
  campi.forEach(id => $(id).value = "");
  const el = occasioni().filter(x => x.liv !== "vicina");
  campi.forEach((id, n) => $(id).value = salva[n]);
  return el;
}
// spiegazione breve di ogni tipo di occasione, mostrata dal simbolo ⓘ
const SPIEGA_LIV = {
  errore: "★ ERRORE DI LINEA CONFERMATO\nIl bookmaker ha sbagliato la linea (almeno 1 corner dagli attesi) o paga almeno il 12% più degli altri, e Pinnacle conferma il valore.\n\n• Cosa fare: è il tipo migliore, da giocare presto: la quota spesso viene corretta\n• Stake: fino a intero\n• Notifica: sì\n• Backtest: ROI +36% su 115 giocate (dato ottimistico)",
  forte: "★ FORTE\nPinnacle quota proprio questa linea, il bookmaker paga almeno il 12% più della quota reale e i corner attesi sono a favore.\n\n• Cosa fare: da giocare, meglio appena esce\n• Stake: fino a intero\n• Notifica: sì\n• Backtest: ROI +32% (dato ottimistico, comprende anche gli errori confermati)",
  buona: "BUONA\nC'è valore rispetto a Pinnacle (o Pinnacle esteso) e la linea è a più di 0,5 corner dagli attesi, a favore.\n\n• Cosa fare: da giocare, con stake un po' più basso\n• Stake: fino a ¾\n• Notifica: sì\n• Backtest: ROI +26% con Pinnacle, +17% con Pinnacle esteso (dati ottimistici, comprendono anche gli errori confermati)",
  errprova: "ERRORE IN PROVA\nIl bookmaker sembra aver sbagliato la linea, ma manca la conferma: Pinnacle non quota la partita, oppure non rispetta le regole di una Forte o Buona.\n\n• Cosa fare: solo in prova, meglio sulla carta\n• Stake: ¼\n• Notifica: no\n• Backtest: ROI +4%, −4% senza Pinnacle",
  limite: "AL LIMITE\nC'è un po' di valore, ma non rispetta le regole di Forti e Buone: spesso Pinnacle non quota la partita o la linea è vicina agli attesi.\n\n• Cosa fare: non è confermata, meglio saltarla o segnarla sulla carta\n• Stake: al massimo ½ (¼ se \"da provare\")\n• Notifica: no\n• Backtest: ROI vicino a zero, −3% senza Pinnacle",
  prova: "AL LIMITE – DA PROVARE\nPinnacle non quota la partita, ma la linea è a più di 0,5 corner dagli attesi, a favore.\n\n• Cosa fare: solo in prova\n• Stake: ¼\n• Notifica: no\n• Backtest: positivo, ma su meno di 20 giocate: troppo poche",
  tardiva: "TARDIVA\nSarebbe Forte, Buona o un errore confermato, ma è comparsa a meno di 8 ore dalla partita.\n\n• Cosa fare: serve solo per vedere se rende\n• Stake: ¼\n• Notifica: no\n• Backtest: a 6 ore dalla partita le giocate perdevano",
  vicina: "DA CONTROLLARE\nLa quota è sopra quella reale, ma il vantaggio è troppo piccolo.\n\n• Cosa fare: non giocarla così. Guarda se un altro bookmaker paga almeno la quota indicata\n• Stake: nessuno\n• Notifica: no"};
const infoLiv = l => SPIEGA_LIV[l] ? `<span class="tip info-l" tabindex="0" aria-label="Dettagli" data-tip="${esc(SPIEGA_LIV[l])}">ⓘ</span>` : "";
// L'elenco dei metodi, dal più solido al meno: usato in Home e nei Conteggi
const GIOCO = ["errore", "forte", "buona", "cartellini"], TEST = ["t1x2", "tc12", "tcart", "tover", "tbeta", "thcp", "dtest"], LIV_REG = [...GIOCO, "doppie", ...TEST, "tolta"];
const NOME_REG = {errore: "★ Errore di linea", forte: "★ Forte", buona: "Buona", cartellini: "Cartellini", doppie: "Doppie", t1x2: "1X2 corner", tc12: "1X2 cartellini", tcart: "Cartellini quota alta", tover: "Cartellini Over", tbeta: "Cartellini Betaland", thcp: "Handicap corner", dtest: "Doppie in test", tolta: "Metodi tolti"};
const CLS_REG = {errore: "errore", forte: "forte", buona: "buona", cartellini: "cartellini", doppie: "doppie", t1x2: "test t1x2", tc12: "test tc12", tcart: "test tcart", tover: "test tover", tbeta: "test tbeta", thcp: "test thcp", dtest: "test dtest", tolta: "test"};
const COSA = {
  errore: "Il bookmaker ha sbagliato la linea dei corner, o paga molto più degli altri, e Pinnacle lo conferma.",
  forte: "Pinnacle quota la stessa linea corner e il bookmaker paga almeno il 12% più del giusto.",
  buona: "Vantaggio più piccolo, ma la linea corner è lontana dai corner attesi, a nostro favore.",
  cartellini: "Quota tra 1,60 e 3,00 pagata almeno l'8% più del giusto secondo Pinnacle, nelle ultime 24 ore. Su Snai e Sisal solo Under: lì il mercato è \"max 2 per giocatore\", il rosso vale 1 e l'Under è favorito.",
  doppie: "Due segnali confermati messi insieme (errore di linea, forte, buona o cartellini): partite diverse, stesso giorno, stesso bookmaker. In più rispetto alle singole.",
  t1x2: "Chi batte più corner, quota fino a 2,50, nelle ultime 24 ore.",
  tc12: "Chi prende più cartellini: stessa regola dei Cartellini, quota da 1,60 a 3,00, nelle ultime 24 ore.",
  tcart: "Stesso metodo dei Cartellini, ma con quote da 3 a 5: si vince di rado, con lunghe serie negative.",
  tover: "Over su Snai e Sisal, col mercato \"max 2 per giocatore\": il rosso vale 1 e non 2, quindi l'Over esce un po' meno spesso.",
  tbeta: "Over e Under cartellini su Betaland, stessa regola dei Cartellini. Conteggio normale: giallo 1, rosso 2, doppio giallo più rosso 3.",
  thcp: "Handicap ricavato da chi è favorito nell'1X2 corner. Il meno convincente dei tre.",
  dtest: "Doppie in cui almeno uno dei due segnali è ancora in test. Il sito le conta, ma non vanno giocate.",
  tolta: "Giocate che avevi segnato con metodi che ora non si usano più."};
const NOTA = {errore: "fino a 1 stake · backtest +36% su 115", forte: "fino a 1 stake · backtest +32%", buona: "fino a ¾ · backtest +17/+26%",
  cartellini: "sempre ¼, è nuovo · backtest +39% su 80", doppie: "sempre 1/10 di stake · backtest +96% su 199, realistico +17% · se ne vincono circa 4 su 10", t1x2: "backtest +21% su 73", tc12: "backtest +25%, ma su sole 37 giocate", tcart: "backtest +18% su 171", tover: "backtest +9% su 35, ma può andare da −32% a +49%: troppo incerto", tbeta: "nessun backtest: mancano le quote passate di Betaland", thcp: "backtest su 26 giocate: troppo poche", dtest: "backtest +23% su 177, ma può andare da −26% a +79%: troppo incerto · ne vince circa 1 su 7", tolta: ""};
const ROI_BT = {errore: 36, forte: 32, cartellini: 39, buona: 17, doppie: 96, t1x2: 21, tc12: null, tcart: 18, tover: null, tbeta: null, thcp: null, dtest: null};   // null = troppo poche giocate
const BT_TXT = {tc12: "+25% ma su 37: poche", tover: "troppo incerto", tbeta: "nessun backtest", cartellini: "+39% ma su 80", buona: "da +17% a +26%", thcp: "troppo poche giocate", dtest: "troppo incerto"};
const MIN_VIVO = 30;
function resa(l, el) {
  const ch = el.filter(r => r.livello === l && r.stake > 0 && (r.esito === "vinta" || r.esito === "persa")), pu = ch.reduce((a, r) => a + r.stake, 0), pr = ch.reduce((a, r) => a + r.profitto, 0);
  const vivo = pu ? pr / pu * 100 : null;
  return {l, n: ch.length, pr, vivo, bt: ROI_BT[l], voto: ch.length >= MIN_VIVO ? vivo : ROI_BT[l] ?? -999};
}
const classifica = (ll, el) => ll.map(l => resa(l, el)).sort((a, b) => b.voto - a.voto);
function disegnaClassifica(el) {
  const lo = -20, hi = 40, x = v => (Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo) * 100, z = x(0);
  const barra = (v, c) => v == null ? `<div class="cl-b"><i class="zero" style="left:${z}%"></i></div>` : `<div class="cl-b"><i class="zero" style="left:${z}%"></i><i class="${c} ${v < 0 ? "giu" : ""}" style="left:${Math.min(z, x(v))}%;width:${Math.max(Math.abs(x(v) - z), .8)}%"></i></div>`;
  const pc = v => piuMeno(v, 0) + "%";
  $("c-class").innerHTML = ["g", "t", "d"].map(g => `<div class="cl-g"><div class="sez-t ${g}"><b>${TITOLO[g]}</b></div>` + classifica(g === "g" ? GIOCO : g === "d" ? ["doppie"] : TEST, el).map((r, i) => `<div class="cl-r"><b class="cl-n">${g === "d" ? "✕2" : i + 1 + "°"}</b>
      <div class="cl-m"><span class="badge-l ${CLS_REG[r.l]}">${NOME_REG[r.l]}</span></div>
      ${barra(r.bt, "bt")}<span class="cl-v">${BT_TXT[r.l] || (r.bt == null ? "–" : pc(r.bt))}</span>
      ${barra(r.vivo, "vv")}<span class="cl-v">${r.n ? `<b>${pc(r.vivo)}</b> su ${r.n} · ${piuMeno(r.pr)} u` : "ancora nessuna chiusa"}</span></div>`).join("") + "</div>").join("");
}
const TITOLO = {g: "✓ DA GIOCARE", d: "✕2 DOPPIE DA GIOCARE", t: "⏳ IN TEST · NON GIOCARE"};
const SOTTO = {d: "Solo segnali confermati: ti arriva la notifica. Contate a parte, in più rispetto alle singole.", g: "Metodi buoni: ti arriva la notifica. Dall'alto il più solido.", t: "Da verificare: nessuna notifica. Dopo 50 giocate chiuse si decide se promuoverli o toglierli."};
const minCart = x => Math.max(x.reale + 0.10, x.reale * 1.08);
// Registro unico della pagina: corner, cartellini e metodi in test. I test valgono tutti ¼ di stake, così si confrontano.
const REG = (() => {
  if (!DATI) return [];
  const quarto = (r, livello, k) => ({...r, livello, k, stake: 0.25, profitto: r.esito === "vinta" ? 0.25 * (r.quota - 1) : r.esito === "persa" ? -0.25 : 0});
  return [...(DATI.registro || []).map(r => ({...r, livello: GIOCO.includes(r.livello) && !IN_PROVA.includes(r.mercato) ? r.livello : "tolta"})),
    ...(DATI.cartellini || []).map(r => quarto(r, r.gruppo === "over2" ? "tover" : (r.alta ?? r.quota > 3) ? "tcart" : "cartellini", ["cart", r.campionato, r.casa, r.trasferta, r.inizio.slice(0, 10)].join("|"))),
    ...(DATI.prove || []).map(r => quarto(r, {corner_1x2: "t1x2", cart_1x2: "tc12"}[r.mercato] || "thcp", ["test", r.mercato, r.campionato, r.casa, r.trasferta, r.inizio.slice(0, 10)].join("|"))),
    ...(DATI.cart_betaland || []).map(r => quarto(r, "tbeta", ["cartbeta", r.campionato, r.casa, r.trasferta, r.inizio.slice(0, 10)].join("|"))),
    // le due partite della doppia fanno da "casa" e "trasferta", così ricerca e grafici funzionano come per le singole
    ...[...(DATI.doppie || []).map(r => [r, "doppie"]), ...(DATI.doppie_test || []).map(r => [r, "dtest"])].map(([r, livello]) => ({...r, livello, casa: `${r.gambe[0].casa} - ${r.gambe[0].trasferta}`, trasferta: `${r.gambe[1].casa} - ${r.gambe[1].trasferta}`, campionato: "", mercato: "", linea: "", lato: ""}))];
})();
const indicePartita = r => DATI.prossime.findIndex(p => p.campionato === r.campionato && p.casa === r.casa && p.trasferta === r.trasferta && p.inizio.slice(0, 10) === r.inizio.slice(0, 10));
// link al bookmaker: carrello già pronto se il bookmaker lo offre, altrimenti la pagina della partita
const DI_CAMPIONATO = /\/(campionato_|quote\/)/;
function linkBook(i, mercato, linea, lato, book) {
  const p = i === null ? null : DATI.prossime[i], u = p && (p.slip?.[`${mercato}|${linea}|${lato}|${book}`] || p.link?.[book]);
  return u && /^https:\/\//.test(u) ? u : "";
}
function apriBook(i, mercato, linea, lato, book) {
  const u = linkBook(i, mercato, linea, lato, book), sl = DATI.prossime[i]?.slip?.[`${mercato}|${linea}|${lato}|${book}`];
  return u ? `<a class="apri" href="${esc(u)}" target="_blank" rel="noopener noreferrer">${sl ? "Scommessa su" : "Apri"} ${BOOK[book] || esc(book)}${!sl && DI_CAMPIONATO.test(u) ? " (campionato)" : ""} ↗</a>` : "";
}
const aperte = l => REG.filter(r => r.livello === l && !r.esito && new Date(r.inizio) > Date.now()).sort((a, b) => a.inizio.localeCompare(b.inizio))
  .map(r => ({...r, liv: l, i: indicePartita(r)}));
const cartAperti = () => aperte("cartellini");
const SQ_M = {corner_casa: "casa", cart_casa: "casa", corner_ospite: "trasferta", cart_ospite: "trasferta"};
const nomeGamba = g => `${esc(etichetta(g, g))} · ${NOME_M[g.mercato]}${SQ_M[g.mercato] ? " " + esc(g[SQ_M[g.mercato]]) : ""}`;
// una riga per ognuna delle due giocate; toccandola si apre la partita
const righeGambe = (r, link, ch) => r.gambe.map((g, n) => {
  const i = indicePartita(g), d = new Date(g.inizio), vai = !r.esito && i >= 0 && d > Date.now(), segno = {vinta: "✓ ", persa: "✗ ", rimborsata: "↺ "}[g.esito] || "";
  const t = `<span><b>${segno}${nomeGamba(g)}</b>${g.test ? ` <small class="s">(in test)</small>` : ""}<br><span class="s">${d.toLocaleDateString("it-IT", {day: "2-digit", month: "2-digit"})} ${d.toLocaleTimeString("it-IT", {hour: "2-digit", minute: "2-digit"})} · ${esc(g.casa)} - ${esc(g.trasferta)}${link && g.minima ? ` · <b>gioca da ${f2(g.minima)}</b>` : ""}${ch && g.q_ch > 1 ? ` · ${d > Date.now() ? "adesso" : "chiusura"} <b>${f2(g.q_ch)}</b>` : ""}</span></span><b class="gq">${f2(g.quota)}</b>`;
  return (vai ? `<button class="gamba" data-i="${i}" data-mk="${g.mercato}" data-key="${esc(g.linea)}">${t}</button>` : `<div class="gamba">${t}</div>`) + (link && vai ? apriBook(i, g.mercato, g.linea, g.lato, r.book) : "");
}).join("");
const euroStake = u => { let e = NaN; try { e = parseFloat(String(localStorage.getItem("stake-euro") || "").replace(",", ".")); } catch (x) {} return e > 0 ? ` = ${(u * e).toFixed(2).replace(".", ",").replace(",00", "")} €` : ""; };
const bottoneGiocate = xx => { const fatte = xx.every(x => mie[x.k]); return `<button class="mia ${fatte ? "on" : ""}" data-kk="${esc(JSON.stringify(xx.map(x => x.k)))}">${fatte ? "✓ Giocata" : "Segna come giocata"}</button>`; };
// Le doppie uscite insieme (stesso giorno, bookmaker e aggiornamento). Se sono tutte le coppie possibili tra 3 o più segnali
// diventano UNA schedina a sistema: le coppie le fa il bookmaker e non si può sbagliare. Altrimenti una schedina per doppia.
function gruppiDoppie(dop) {
  const m = new Map();
  for (const r of dop) { const k = [r.giorno, r.book, r.visto].join("|"); if (!m.has(k)) m.set(k, []); m.get(k).push(r); }
  return [...m.values()].map(xx => {
    const gambe = new Map(xx.flatMap(x => x.gambe).map(g => [g.ref || [g.casa, g.trasferta, g.mercato, g.linea, g.lato].join("|"), g])), n = gambe.size;
    return {xx, r: xx[0], n, sistema: n >= 3 && xx.length === n * (n - 1) / 2 ? [...gambe.values()].sort((a, b) => a.inizio.localeCompare(b.inizio)) : null};
  });
}
const passi = pp => `<ol class="passi">${pp.map(p => `<li>${p}</li>`).join("")}</ol>`;
function cartaGruppo({xx, r, n, sistema}, num) {
  const book = BOOK[r.book] || esc(r.book), [, me, gi] = r.giorno.split("-"), quando = `${GIORNI[new Date(r.giorno + "T12:00").getDay()].slice(0, 3)} ${+gi}/${+me}`;
  if (sistema) return `<div class="doppia"><div class="dop-t"><span><b>Schedina ${num}</b> · ${book} · ${quando}</span><span class="stake">1/10 di stake a doppia${euroStake(r.stake)}</span></div>
    ${passi([`Metti <b>tutti e ${n}</b> questi segnali nella <b>stessa schedina</b>.`])}${righeGambe({...r, gambe: sistema}, true)}
    ${passi([`Scegli <b>Sistema → Doppie (2 su ${n})</b>: sono ${xx.length} doppie, le crea il bookmaker da solo.`, `Punta <b>1/10 di stake${euroStake(r.stake)} a doppia</b>, in tutto <b>${numIt(r.stake * xx.length, 1)} stake${euroStake(r.stake * xx.length)}</b>.`, `Se una quota è sotto "gioca da", togli quel segnale: con 2 rimasti fai una doppia normale.`]).replace("<ol", `<ol start="2"`)}
    ${bottoneGiocate(xx)}<details class="vedi"><summary>Il tuo bookmaker non fa il sistema? Vedi le ${xx.length} doppie una per una</summary>${xx.map((x, i) => `<p class="s coppia"><b>Doppia ${i + 1}</b> · quota ${f2(x.quota)}<br>${x.gambe.map(g => `${nomeGamba(g)} (${esc(g.casa)} - ${esc(g.trasferta)})`).join("<br>+ ")}</p>`).join("")}</details></div>`;
  return xx.map((x, i) => `<div class="doppia"><div class="dop-t"><span><b>Schedina ${num + i}</b> · ${book} · ${quando} · quota <b>${f2(x.quota)}</b></span><span class="stake">1/10 di stake${euroStake(x.stake)}</span></div>
    ${passi([`Metti <b>solo questi 2</b> segnali nella stessa schedina, tipo <b>Doppia</b>.`])}${righeGambe(x, true)}
    ${passi([`Punta <b>1/10 di stake${euroStake(x.stake)}</b>, solo se la quota totale è almeno <b>${f2(x.minima)}</b>.`]).replace("<ol", `<ol start="2"`)}${bottoneGiocate([x])}</div>`).join("");
}
function disegnaDoppie(dop) {
  const buone = dop.filter(r => r.ok !== false || mie[r.k]), via = dop.filter(r => !buone.includes(r));
  let num = 1, html = "";
  for (const g of gruppiDoppie(buone)) { html += cartaGruppo(g, num); num += g.sistema ? 1 : g.xx.length; }
  if (num > 2) html = `<p class="hint">Fai <b>${num - 1} schedine separate</b>, una per riquadro: non mischiare i segnali di riquadri diversi.</p>` + html;
  return html + (via.length ? `<p class="hint">${via.length === 1 ? "Una doppia non è più da giocare" : `${via.length} doppie non sono più da giocare`}: la quota è scesa. ${via.length === 1 ? "Resta" : "Restano"} solo nei Conteggi.</p>` : "");
}
function disegnaSegnalazioni() {
  DIFF = parseFloat($("f-diff").value); EV = parseFloat($("f-ev").value) / 100;
  const f = leggiFiltri(), el = occasioni();
  const filtra = r => (!f.liv || r.liv === f.liv) && (!f.cerca || `${r.casa} ${r.trasferta}`.toLowerCase().includes(f.cerca)) && (!f.camp || r.campionato === f.camp)
    && (!f.book || r.book === f.book) && (!f.lato || r.lato === f.lato) && (!f.merc || (f.merc === "cart" ? r.mercato.startsWith("cart") : r.mercato === f.merc)) && (f.qmin === null || r.quota >= f.qmin) && (f.qmax === null || r.quota <= f.qmax);
  const cart = cartAperti().filter(filtra), conta = l => l === "cartellini" ? cart.length : el.filter(x => x.liv === l).length;
  const nGioca = el.length + cart.length;
  $("n-segn").textContent = `· ${nGioca} da giocare`;
  $("riep-segn").textContent = "";
  $("riass").innerHTML = GIOCO.map(l => `<div class="${l} ${conta(l) ? "" : "zero"}"><b>${conta(l)}</b>${{errore: "errori", forte: "forti", buona: "buone", cartellini: "cartellini"}[l]}</div>`).join("");
  const voce = (x, k) => {
    const d = new Date(x.inizio), p = DATI.prossime[x.i];
    const quando = `${GIORNI[d.getDay()].slice(0, 3)} ${d.getDate()}/${d.getMonth() + 1} ${d.toLocaleTimeString("it-IT", {hour: "2-digit", minute: "2-digit"})}`;
    const squadra = x.mercato === "corner_casa" ? ` (${p.casa})` : x.mercato === "corner_ospite" ? ` (${p.trasferta})` : "";
    const att = x.attesi === null ? "" : x.mercato === "corner_hcp" ? ` · diff. attesa ${(x.attesi > 0 ? "+" : "") + f2(x.attesi)}` : x.mercato === "corner_1x2" ? "" : ` · attesi ${f2(x.attesi)}`;
    const altri = x.altri.filter(a => a[2] && a[2] !== "vicina").map(a => `${BOOK[a[0]] || a[0]} ${f2(a[1])}`).join(", ");
    const destra = x.liv === "vicina"
      ? `<span class="d">Betaland da ${f2(Math.max(x.reale + f.diff, x.reale * (1 + f.ev)))}<br><span class="s">miglior ${BOOK[x.bookmaker] || esc(x.bookmaker)} ${f2(x.quota)}</span></span>`
      : `<span class="d">${BOOK[x.bookmaker] || esc(x.bookmaker)} ${f2(x.quota)}<br><span class="s">valore +${Math.round((x.quota / x.reale - 1) * 100)}%</span>
         ${puntata(x).u ? `<br><span class="stake">${puntata(x).nome}</span>` : ""}
         ${x.fuori_linea ? `<br><span class="s">altri max ${f2(x.migliore_altri)}</span>` : ""}${altri ? `<br><span class="s">anche ${esc(altri)}</span>` : ""}</span>`;
    return `<button class="segn liv-${x.liv}" data-k="${k}">
      <span>${x.liv === "limite" && daProvare(x) ? `<span class="sub-prova">da provare</span>` : ""}<span class="riga1"><span class="g">${esc(etichetta(x, p))} · ${NOME_M[x.mercato]}${esc(squadra)}</span>${x.liv !== "vicina" ? `<span class="punti tip" tabindex="0" data-tip="${esc(spiegaPunteggio(x))}">${x.punteggio} ⓘ</span>` : ""}</span>
      <span class="s">${quando} · ${esc(x.partita)}${oreAlla(x) < ORE_TARDI ? ` · <b class="tardi">tra ${Math.max(0, Math.round(oreAlla(x)))} h</b>` : ""}</span><br>
      <span class="s"><b>prob. ${Math.round(x.prob * 100)}%</b> · reale ${f2(x.reale)}${att}</span></span>
      ${destra}
    </button>${apriBook(x.i, x.mercato, x.linea, x.lato, x.bookmaker)}`;
  };
  // riga di una giocata letta dal registro (cartellini e metodi in test)
  const voceReg = r => { const d = new Date(r.inizio), sq = r.mercato === "cart_casa" ? ` (${r.casa})` : r.mercato === "cart_ospite" ? ` (${r.trasferta})` : "";
    return `<button class="segn liv-${r.liv}" data-i="${r.i}" data-mk="${r.mercato}"><span><span class="g">${esc(etichetta(r, r))} · ${NOME_M[r.mercato]}${esc(sq)}</span><br>
      <span class="s">${GIORNI[d.getDay()].slice(0, 3)} ${d.getDate()}/${d.getMonth() + 1} ${d.toLocaleTimeString("it-IT", {hour: "2-digit", minute: "2-digit"})} · ${esc(r.casa)} - ${esc(r.trasferta)}</span><br>
      <span class="s">giusta ${f2(r.reale)}${r.attesi != null ? ` · attesi ${f2(r.attesi)}` : ""}${r.liv === "cartellini" ? ` · <b>gioca da ${f2(minCart(r))} in su</b>` : ""}</span></span>
      <span class="d">${BOOK[r.book] || esc(r.book)} ${f2(r.quota)}${r.liv === "cartellini" ? `<br><span class="stake">¼ di stake</span>` : ""}</span></button>${r.liv === "cartellini" ? apriBook(r.i, r.mercato, r.linea, r.lato, r.book) : ""}`; };
  const metodo = (l, n, corpo) => `<div class="metodo ${CLS_REG[l]}"><div class="met-t"><span class="badge-l ${CLS_REG[l]}">${NOME_REG[l]}</span> ${infoLiv(l)}<b class="met-n">${n}</b></div>
    <p class="met-d">${COSA[l]}<br><small>${NOTA[l]}</small></p>${corpo}</div>`;
  const testa = (g, n) => `<div class="sez-t ${g}"><b>${TITOLO[g]}</b><b>${n}</b><span>${SOTTO[g]}</span></div>`;
  const doppieDi = l => REG.filter(r => r.livello === l && !r.esito && new Date(r.inizio) > Date.now()).filter(r => (!f.cerca || `${r.casa} ${r.trasferta}`.toLowerCase().includes(f.cerca)) && (!f.book || r.book === f.book)
    && (!f.camp || r.gambe.some(g => g.campionato === f.camp)) && (!f.lato || r.gambe.some(g => g.lato === f.lato)) && (!f.merc || r.gambe.some(g => f.merc === "cart" ? g.mercato.startsWith("cart") : g.mercato === f.merc)) && (f.qmin === null || r.quota >= f.qmin) && (f.qmax === null || r.quota <= f.qmax))
    .sort((a, b) => a.inizio.localeCompare(b.inizio) || a.book.localeCompare(b.book) || b.quota / b.reale - a.quota / a.reale);
  const dop = doppieDi("doppie"), dopT = doppieDi("dtest").filter(r => r.ok !== false);
  const cartaTest = r => `<div class="doppia prova"><div class="dop-t"><span>${BOOK[r.book] || esc(r.book)} · quota <b>${f2(r.quota)}</b></span><span class="s">non giocare</span></div>${righeGambe(r)}</div>`;
  const bloccoTest = metodoD => metodoD("dtest", dopT.length, dopT.length ? `<details class="vedi"><summary>Vedi le doppie in test</summary>${dopT.map(cartaTest).join("")}</details>` : "");
  let html = testa("g", nGioca) + (nGioca ? "" : `<p class="hint niente">Niente da giocare adesso. Appena esce una giocata ti arriva la notifica.</p>`)
    + GIOCO.map(l => metodo(l, conta(l), l === "cartellini" ? cart.map(voceReg).join("") : el.map((x, k) => [x, k]).filter(([x]) => x.liv === l).map(([x, k]) => voce(x, k)).join(""))).join("");
  if (!f.liv) {
    const prove = TEST.filter(l => l !== "dtest").map(l => [l, aperte(l).filter(filtra)]);
    html += testa("t", prove.reduce((a, [, g]) => a + g.length, dopT.length)) + prove.map(([l, g]) => metodo(l, g.length, g.length ? `<details class="vedi"><summary>Vedi le giocate in test</summary>${g.map(voceReg).join("")}</details>` : "")).join("") + bloccoTest(metodo);
  }
  const nDop = dop.filter(r => r.ok !== false).length;
  $("riass").innerHTML += `<div class="doppie ${nDop ? "" : "zero"}"><b>${nDop}</b>doppie</div>`;
  if (nDop) $("n-segn").textContent += ` · ${nDop} ${nDop === 1 ? "doppia" : "doppie"}`;
  const blocco = testa("d", nDop) + `<div class="metodo doppie"><p class="met-d">${COSA.doppie}<br><small>${NOTA.doppie}</small></p>${disegnaDoppie(dop) || `<p class="hint niente">Nessuna doppia da giocare adesso: servono almeno 2 segnali confermati, di partite diverse, nello stesso giorno e sullo stesso bookmaker.</p>`}</div>`;
  if (f.liv === "doppie") html = blocco + bloccoTest(metodo);
  else if (!f.liv) { const t = html.indexOf(`<div class="sez-t t">`); html = html.slice(0, t) + blocco + html.slice(t); }
  $("lista-segn").innerHTML = html;
  vistaCorrente = el;
  segnCorrenti = occasioniTutte();
  if (DATI.prossime && DATI.prossime.length) disegnaLista();
  mostraMercato();
}
let segnCorrenti = [], vistaCorrente = [];
function avviaSegnalazioni() {
  if (!(DATI.segnalazioni || []).length && !REG.length) return;
  $("sez-segn").hidden = false;
  if (DATI.betaland) {
    const d = new Date(DATI.betaland);
    $("info-betaland").innerHTML = `Quote Betaland (dal nuovo sito StarYes) lette alle <b>${d.toLocaleTimeString("it-IT", {hour: "2-digit", minute: "2-digit"})}</b> del ${d.getDate()}/${d.getMonth() + 1}: ricontrolla la quota prima di giocare.`;
  } else $("info-betaland").textContent = "Quote Betaland non disponibili: lancia betaland.py sul Mac.";
  const camps = [...new Set([...DATI.segnalazioni, ...REG].map(x => x.campionato))].sort();
  $("f-camp").innerHTML += camps.map(c => `<option>${esc(c)}</option>`).join("");
  try {
    const salvati = JSON.parse(localStorage.getItem("filtri-corner-3") || "{}");
    for (const id of FILTRI) if (salvati[id] !== undefined) { if (CHECK.includes(id)) $(id).checked = salvati[id]; else { $(id).value = salvati[id]; if ($(id).tagName === "SELECT" && $(id).selectedIndex < 0) $(id).selectedIndex = 0; } }
  } catch (e) {}
  for (const id of FILTRI) $(id).addEventListener(id.startsWith("f-q") || id === "f-cerca" ? "input" : "change", () => {
    try { localStorage.setItem("filtri-corner-3", JSON.stringify(Object.fromEntries(FILTRI.map(i => [i, CHECK.includes(i) ? $(i).checked : $(i).value])))); } catch (e) {}
    disegnaSegnalazioni();
  });
  $("lista-segn").addEventListener("click", e => {
    const mb = e.target.closest(".mia[data-kk]");
    if (mb) { const kk = JSON.parse(mb.dataset.kk), tutte = kk.every(k => mie[k]); for (const k of kk) if (tutte) delete mie[k]; else mie[k] = mie[k] || {q: REG.find(x => x.k === k).quota}; salvaMie(); disegnaSegnalazioni(); return; }
    const gb = e.target.closest("button.gamba"); if (gb) { scegli(+gb.dataset.i, M_DA_CHIAVE[gb.dataset.mk]); return; }
    if (e.target.closest(".tip")) return;   // tocco sull'info: mostra la spiegazione, non apre la partita
    const b = e.target.closest(".segn"); if (!b) return;
    if (b.dataset.i) { if (+b.dataset.i >= 0) scegli(+b.dataset.i, M_DA_CHIAVE[b.dataset.mk]); return; }
    const x = vistaCorrente[+b.dataset.k]; scegli(x.i, M_DA_CHIAVE[x.mercato]);
  });
  disegnaSegnalazioni();
}

function scegli(i, m) {
  const p = DATI.prossime[i];
  attuale = i;
  if (m) mercato = m;
  $("camp").value = p.campionato; riempiSquadre();
  $("casa").value = p.casa; $("osp").value = p.trasferta;
  for (const k of ["q1", "qx", "q2", "qo", "qu"]) $(k).value = p[k] ? String(p[k]) : "";
  document.querySelectorAll(".partita").forEach(b => b.classList.toggle("sel", b.dataset.i === String(i)));
  calcola();
  $("col-main").classList.remove("vuota");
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
    $("solo-occ").addEventListener("change", disegnaLista);
    $("giorni").addEventListener("click", e => { const b = e.target.closest(".g-btn"); if (!b) return; giornoSel = b.dataset.g; listaIntera = false; disegnaLista(); $("lista").scrollTop = 0; });
    $("tp-torna").addEventListener("click", () => $("sez-prossime").scrollIntoView({behavior: "smooth", block: "start"}));
    $("col-main").classList.add("vuota");   // niente numeri finché non si sceglie una partita
    $("manuale").addEventListener("toggle", () => { if ($("manuale").open) $("col-main").classList.remove("vuota"); });
    $("lista").addEventListener("click", e => { if (e.target.id === "lista-piu") { listaIntera = true; disegnaLista(); return; } const b = e.target.closest(".partita"); if (b) scegli(+b.dataset.i); });
    disegnaLista();
    avviaSegnalazioni();
  }
  document.querySelectorAll("[data-m]").forEach(b => b.addEventListener("click", () => { mercato = b.dataset.m; mostraMercato(); }));
  calcola();
}
// ---- Conteggi: bilancio automatico dei segnali (registro salvato dal workflow) ----
function vista(v) {
  $("vista-home").hidden = v !== "home"; $("vista-conteggi").hidden = v !== "conteggi";
  document.querySelectorAll(".scheda").forEach(b => b.classList.toggle("on", b.dataset.v === v));
  if (v === "conteggi") disegnaConteggi();
  try { localStorage.setItem("vista-corner", v); } catch (e) {}
}
const numIt = (n, d = 2) => n.toFixed(d).replace(".", ",");
// quota dello stesso bookmaker appena prima dell'inizio ("adesso" finché la partita non è cominciata) e quanto la nostra è più alta
function chiusura(r) {
  const iniziata = (r.gambe || [r]).every(g => new Date(g.inizio) <= Date.now());
  if (!(r.q_ch > 1)) return `<br><span class="s chius manca">${iniziata ? "Quota di chiusura non trovata" : "Quota di chiusura: dopo l'inizio"}</span>`;
  const v = Math.round((r.quota / r.q_ch - 1) * 1000) / 10, nome = !iniziata ? "Quota adesso" : r.q_def ? "Quota di chiusura" : "Ultima quota vista";
  return `<br><span class="s chius">${nome} <b>${f2(r.q_ch)}</b> <span class="${v > 0 ? "pos" : v < 0 ? "neg" : ""}">${v ? `(la nostra ${piuMeno(v, 1)}%)` : "(uguale)"}</span></span>`;
}
const piuMeno = (n, d = 2) => (n > 0 ? "+" : n < 0 ? "−" : "") + numIt(Math.abs(n), d);
function disegnaConteggi() {
  const reg = REG.filter(r => r.livello !== "tolta" || mie[r.k]).map(conEsito), gg = +cf.periodo;
  const euro = parseFloat(String($("c-euro").value).replace(",", "."));
  const eur = u => euro > 0 ? `<br><small>${piuMeno(u * euro, 0)} €</small>` : "";
  const da = gg ? Date.now() - gg * 864e5 : 0;
  const fst = $("c-stake").value;
  const soloMie = cf.mie === "mie", fb = $("c-book").value, fc = $("c-camp").value, fm = $("c-merc").value;
  const el = reg.filter(r => (!gg || new Date(r.inizio).getTime() >= da) && (!fst || Math.abs(r.stake - +fst) < 1e-9) && (!fb || r.book === fb) && (!fc || r.campionato === fc || (r.gambe || []).some(g => g.campionato === fc)) && (!fm || r.mercato === fm || (r.gambe || []).some(g => g.mercato === fm)))
    .filter(r => !soloMie || mie[r.k]).map(r => soloMie ? conMiaQuota(r) : r);
  const riga = (nome, cls, rr) => {
    rr = rr.filter(r => r.stake > 0);   // le linee oltre il limite della partita non contano
    const ch = rr.filter(r => r.esito === "vinta" || r.esito === "persa");
    const v = ch.filter(r => r.esito === "vinta").length, pu = ch.reduce((a, r) => a + r.stake, 0);
    const pr = ch.reduce((a, r) => a + r.profitto, 0), att = rr.filter(r => !r.esito).length;
    const c = pr > 0 ? "pos" : pr < 0 ? "neg" : "";
    const cl = rr.filter(r => r.clv != null), clm = cl.length ? cl.reduce((a, r) => a + r.clv, 0) / cl.length : null;
    const ccl = clm > 0 ? "pos" : clm < 0 ? "neg" : "";
    const clvTd = `<td class="${ccl}">${clm != null ? piuMeno(clm * 100, 1) + "%" : "–"}${cl.length ? `<br><small>${Math.round(cl.filter(r => r.clv > 0).length / cl.length * 100)}% positivo</small>` : ""}</td>`;
    // quota nostra contro quota di chiusura dello stesso bookmaker, solo partite iniziate
    const qc = rr.filter(r => r.q_ch > 1 && (r.gambe || [r]).every(g => new Date(g.inizio) <= Date.now())), qm = qc.length ? qc.reduce((a, r) => a + r.quota / r.q_ch - 1, 0) / qc.length * 100 : null;
    const chTd = `<td class="${qm > .05 ? "pos" : qm < -.05 ? "neg" : ""}">${qm == null ? "–" : `${Math.abs(qm) < .05 ? "0,0" : piuMeno(qm, 1)}%<br><small>su ${qc.length}</small>`}</td>`;
    return `<tr class="${cls}"><td class="liv">${nome}</td>
      <td class="${c}">${ch.length ? piuMeno(pr) + " u" + eur(pr) : "–"}</td><td class="${c}">${pu ? piuMeno(pr / pu * 100, 1) + "%" : "–"}</td>${clvTd}
      <td>${ch.length}</td><td>${v}</td><td>${ch.length - v}</td>
      <td>${ch.length ? Math.round(v / ch.length * 100) + "%" : "–"}</td><td>${numIt(pu)} u</td><td>${att}</td>${chTd}</tr>`;
  };
  const di = ll => el.filter(r => ll.includes(r.livello)), usati = LIV_REG.filter(l => l !== "tolta" || di([l]).length);
  const nomeRiga = l => `<span class="badge-l ${CLS_REG[l]}" style="margin:0">${NOME_REG[l]}</span> ${infoLiv(l)}<span class="met-d">${COSA[l]}<br><small>${NOTA[l]}</small></span>`;
  const testata = g => `<tr class="sez ${g}"><td colspan="11"><b>${TITOLO[g]}</b> <span>${SOTTO[g].replace("Dall'alto il più solido.", "Dall'alto quello che rende di più.")}</span></td></tr>`;
  $("c-tab").innerHTML = `<tr><th>Metodo</th><th>Profitto</th><th>ROI</th><th>CLV medio</th><th>Chiuse</th><th>Vinte</th><th>Perse</th><th>% vinte</th><th>Puntato</th><th>In attesa</th><th>Su chiusura</th></tr>`
    + testata("g") + classifica(GIOCO, el).map(({l}) => riga(nomeRiga(l), "met", di([l]))).join("") + riga("Totale da giocare", "tot", di(GIOCO))
    + testata("d") + riga(nomeRiga("doppie"), "met", di(["doppie"]))
    + testata("t") + classifica(TEST, el).map(({l}) => riga(nomeRiga(l), "met", di([l]))).join("")
    + (usati.includes("tolta") ? riga(nomeRiga("tolta"), "met", di(["tolta"])) : "");
  disegnaClassifica(el);
  disegnaGrafici(el);
  const chips = (id, voci) => $("cf-" + id).innerHTML = voci.map(([v, nome, n]) => `<button class="g-btn ${cf[id] === v ? "on" : ""}" aria-pressed="${cf[id] === v}" data-f="${id}" data-v="${v}">${nome}${n == null ? "" : ` <small>${n}</small>`}</button>`).join("");
  chips("periodo", [["0", "Da sempre"], ["7", "Ultimi 7 giorni"], ["30", "Ultimi 30 giorni"]]);
  chips("mie", [["", "Tutti i segnali"], ["mie", "Solo le mie giocate", reg.filter(r => mie[r.k]).length]]);
  const altri = [fst, fb, fc, fm].filter(Boolean).length;
  $("cf-altri").textContent = altri ? `Altri filtri (${altri} attivi)`.replace("(1 attivi)", "(1 attivo)") : "Altri filtri";
  const testo = $("c-cerca").value.trim().toLowerCase();
  $("cf-azzera").hidden = !(altri || gg || cf.mie || cf.stato || cf.liv || testo);
  const nelMetodo = r => !cf.liv || (cf.liv === "g" ? GIOCO.includes(r.livello) : cf.liv === "t" ? TEST.includes(r.livello) : r.livello === cf.liv);
  const st = r => !r.esito ? "attesa" : r.esito;
  const cercati = el.filter(r => !testo || `${r.casa} ${r.trasferta}`.toLowerCase().includes(testo));
  const perStato = cercati.filter(r => !cf.stato || st(r) === cf.stato), perLiv = cercati.filter(r => nelMetodo(r));
  chips("stato", [["", "Tutti", perLiv.length], ...[["attesa", "In attesa"], ["vinta", "Vinte"], ["persa", "Perse"]].map(([v, n]) => [v, n, perLiv.filter(r => st(r) === v).length])]);
  chips("liv", [["", "Tutti", perStato.length], ["g", "✓ Da giocare", perStato.filter(r => GIOCO.includes(r.livello)).length], ["t", "⏳ In test", perStato.filter(r => TEST.includes(r.livello)).length], ...LIV_REG.map(l => [l, NOME_REG[l], perStato.filter(r => r.livello === l).length]).filter(x => x[2] || x[0] === cf.liv)]);
  const lista = perStato.filter(r => nelMetodo(r)), ord = $("c-ord").value;
  if (ord) lista.sort((a, b) => (ord === "metodo" ? LIV_REG.indexOf(a.livello) - LIV_REG.indexOf(b.livello) : 0) || a.inizio.localeCompare(b.inizio));
  else lista.sort((a, b) => b.inizio.localeCompare(a.inizio));
  $("c-n").textContent = `· ${lista.length}`;
  if (!reg.length) { $("c-lista").innerHTML = `<p class="hint">Ancora nessun segnale annotato: il registro parte dal prossimo aggiornamento del sito.</p>`; return; }
  $("c-lista").innerHTML = lista.map(r => {
    const prova = r.livello === "dtest", doppia = prova || r.livello === "doppie";
    const d = new Date(r.inizio), p = {casa: r.casa, trasferta: r.trasferta}, i = doppia || r.esito || d <= Date.now() ? -1 : indicePartita(r);
    const squadra = r.mercato === "corner_casa" || r.mercato === "cart_casa" ? " " + r.casa : r.mercato === "corner_ospite" || r.mercato === "cart_ospite" ? " " + r.trasferta : "";
    const es = !r.esito ? `<span class="esito attesa">In attesa</span>`
      : r.esito === "vinta" || r.esito === "persa" ? `<span class="esito ${r.esito}">${r.esito === "vinta" ? "Vinta" : "Persa"} ${piuMeno(r.profitto)} u</span>`
      : `<span class="esito altro">${r.esito === "rimborsata" ? "Rimborsata" : "Risultato non trovato"}</span>`;
    const ten = tendina(r);
    if (doppia) return `<div class="reg"><div class="reg-d"><span class="badge-l ${CLS_REG[r.livello]}" style="margin:0 0 4px">${prova ? "Doppia in test" : "Doppia"}</span>${prova ? ` <small class="s">in test, non giocare</small>` : ""}${righeGambe(r, false, true)}</div>
      <div class="dx">${es}${ten}<br><span class="s">${BOOK[r.book] || r.book} @ <b>${f2(r.quota)}</b> · ${NOME_STAKE[r.stake]}</span>${r.pagata && r.pagata !== r.quota ? `<br><span class="s">una rimborsata: pagata ${f2(r.pagata)}</span>` : ""}${chiusura(r)}
        ${r.clv != null ? `<br><span class="s ${r.clv > 0 ? "pos" : "neg"}">CLV ${piuMeno(r.clv * 100, 1)}%</span>` : ""}<div class="mia-box">${mie[r.k] ? `<button class="mia on" data-k="${esc(r.k)}">✓ Giocata</button> a <input class="mia-q" data-k="${esc(r.k)}" inputmode="decimal" value="${String(mie[r.k].q).replace(".", ",")}">` : prova ? "" : `<button class="mia" data-k="${esc(r.k)}">Segna come giocata</button>`}</div></div></div>`;
    return `<div class="reg ${i >= 0 ? "apribile" : ""}" ${i >= 0 ? `data-i="${i}" data-mk="${r.mercato}" data-key="${esc(r.linea)}" role="link" tabindex="0" aria-label="Apri ${esc(r.casa)} - ${esc(r.trasferta)}"` : ""}><div><span class="badge-l ${CLS_REG[r.livello]}" style="margin:0 0 4px">${NOME_REG[r.livello]}</span>${TEST.includes(r.livello) ? ` <small class="s">in test, non giocare</small>` : ""}<br>
      <b>${esc(etichetta(r, p))} · ${NOME_M[r.mercato]}${esc(squadra)}</b><br>
      <span class="s">${d.toLocaleDateString("it-IT", {day: "2-digit", month: "2-digit"})} ${d.toLocaleTimeString("it-IT", {hour: "2-digit", minute: "2-digit"})} · ${esc(r.casa)} - ${esc(r.trasferta)} · ${esc(r.campionato)}</span>${i >= 0 ? `<br><span class="vai">Vedi la partita ›</span>` : ""}</div>
      <div class="dx">${es}${ten}<br><span class="s">${BOOK[r.book] || r.book} @ <b>${f2(r.quota)}</b> · ${r.stake ? NOME_STAKE[r.stake] || numIt(r.stake) + " u" : "<b>non giocata</b>: oltre 1½ stake sulla partita"}</span>${chiusura(r)}${r.corner ? `<br><span class="s">corner ${r.corner[0]}-${r.corner[1]}</span>` : ""}${r.cartellini ? `<br><span class="s">punti cartellini ${r.cartellini[0]}-${r.cartellini[1]}</span>` : ""}
        ${r.clv != null ? `<br><span class="s ${r.clv > 0 ? "pos" : "neg"}">CLV ${piuMeno(r.clv * 100, 1)}%</span> <span class="s">(Pinnacle ${f2(r.pin_ch)})</span>` : ""}
        ${i >= 0 && GIOCO.includes(r.livello) ? apriBook(i, r.mercato, r.linea, r.lato, r.book) : ""}<div class="mia-box">${mie[r.k] ? `<button class="mia on" data-k="${esc(r.k)}">✓ Giocata</button> a <input class="mia-q" data-k="${esc(r.k)}" inputmode="decimal" value="${String(mie[r.k].q).replace(".", ",")}">`
          : TEST.includes(r.livello) ? "" : `<button class="mia" data-k="${esc(r.k)}">Segna come giocata</button>`}</div></div></div>`;
  }).join("") || `<p class="hint">Nessun segnale con questi filtri.</p>`;
}
// filtri a pulsanti dei Conteggi
const cf = {periodo: "0", mie: "", stato: "", liv: ""};
function grafico(nome, rr, min, max, cls = "") {
  // una linea: profitto accumulato dopo ogni partita chiusa, in ordine di data
  rr = rr.filter(r => r.stake > 0);
  const ch = rr.filter(r => r.esito === "vinta" || r.esito === "persa").sort((a, b) => a.inizio.localeCompare(b.inizio)), att = rr.filter(r => !r.esito).length;
  const pu = ch.reduce((a, r) => a + r.stake, 0), pr = ch.reduce((a, r) => a + r.profitto, 0);
  const testa = `<div class="cn">${nome}</div><div class="cv ${pr > 0 ? "pos" : pr < 0 ? "neg" : ""}">${ch.length ? piuMeno(pr) + " u" : "–"}</div>
    <div class="cs">${ch.length ? `ROI ${piuMeno(pr / pu * 100, 1)}% · ${ch.length} ${ch.length === 1 ? "chiusa" : "chiuse"}` : "nessuna chiusa"} · ${att} in attesa</div>`;
  if (!ch.length) return `<div class="${cls}">${testa}<div class="vuoto">Il grafico parte con la prima partita chiusa</div></div>`;
  const W = 250, H = 92, x0 = 6, x1 = W - 34, y = v => 8 + (max - v) / (max - min) * (H - 16), x = i => x0 + i / ch.length * (x1 - x0), passo = (x1 - x0) / ch.length;
  let c = 0; const pt = ch.map((r, i) => ({r, c: c += r.profitto, x: x(i + 1)}));
  const tacche = [max, 0, min].filter((v, i) => i === 1 || Math.abs(y(v) - y(0)) > 11);
  return `<div class="${cls}">${testa}<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${nome.replace("★ ", "")}: ${piuMeno(pr)} stake dopo ${ch.length} partite">
    <line class="asse" x1="${x0}" x2="${x1}" y1="${y(0)}" y2="${y(0)}"/>${tacche.map(v => `<text x="${W}" y="${y(v) + 3}" text-anchor="end">${v ? piuMeno(v, 1) : "0"}</text>`).join("")}
    <polyline class="lin" points="${x0},${y(0)} ${pt.map(p => `${p.x.toFixed(1)},${y(p.c).toFixed(1)}`).join(" ")}"/>
    ${pt.map((p, i) => `<rect class="pt tip" x="${(p.x - passo / 2).toFixed(1)}" y="0" width="${passo.toFixed(1)}" height="${H}" data-tip="${esc(`${piuMeno(p.c)} u dopo ${i + 1} ${i ? "partite" : "partita"}\n${new Date(p.r.inizio).toLocaleDateString("it-IT", {day: "2-digit", month: "2-digit"})} · ${p.r.casa} - ${p.r.trasferta}\n${p.r.esito === "vinta" ? "Vinta" : "Persa"} ${piuMeno(p.r.profitto)} u`)}"/><circle class="${i === pt.length - 1 ? "fine" : ""}" cx="${p.x.toFixed(1)}" cy="${y(p.c).toFixed(1)}" r="4" pointer-events="none"/>`).join("")}</svg></div>`;
}
function disegnaGrafici(el) {
  const estremi = gruppi => {
    let lo = 0, hi = 0;
    for (const g of gruppi) { let c = 0; g.filter(r => r.stake > 0 && (r.esito === "vinta" || r.esito === "persa")).sort((a, b) => a.inizio.localeCompare(b.inizio)).forEach(r => { c += r.profitto; lo = Math.min(lo, c); hi = Math.max(hi, c); }); }
    return hi - lo < 1 ? [Math.min(lo, -0.5), Math.max(hi, 0.5)] : [lo, hi];
  };
  const ll = [...classifica(GIOCO, el), ...classifica(["doppie"], el), ...classifica(TEST, el)].map(r => r.l), per = ll.map(l => el.filter(r => r.livello === l)), [a, b] = estremi(per), gioca = el.filter(r => GIOCO.includes(r.livello));
  $("c-graf").innerHTML = grafico("✓ Totale da giocare", gioca, ...estremi([gioca]), "tutti") + ll.map((l, i) => grafico(NOME_REG[l] + (TEST.includes(l) ? " · in test" : ""), per[i], a, b, CLS_REG[l])).join("");
  frecce();
}
function frecce() {
  const g = $("c-graf"); $("car-su").disabled = g.scrollLeft < 5; $("car-giu").disabled = g.scrollLeft + g.clientWidth > g.scrollWidth - 5;
}
let mie = {};
try { mie = JSON.parse(localStorage.getItem("giocate-corner") || "{}"); } catch (e) {}
const salvaMie = () => { try { localStorage.setItem("giocate-corner", JSON.stringify(mie)); } catch (e) {} };
// esiti messi a mano con la tendina: valgono più di quello automatico, finché non si rimette "Automatico"
const ESITI = {vinta: "Vinta", rimborsata: "Rimborsata", persa: "Persa"};
let mano = {};
try { mano = JSON.parse(localStorage.getItem("esiti-corner") || "{}") || {}; } catch (e) {}
const salvaMano = () => { try { localStorage.setItem("esiti-corner", JSON.stringify(mano)); } catch (e) {} };
const PRE_TIPO = {voci: "", cartellini: "cart|", candidato_1x2: "test|corner_1x2|", candidato_hcp: "test|corner_hcp|", cart_1x2: "test|cart_1x2|", cart_betaland: "cartbeta|"};
function esitoGamba(g) {
  // la giocata di una doppia segue l'esito messo a mano sul suo segnale singolo, se è proprio la stessa giocata
  const k = (PRE_TIPO[g.tipo] ?? "") + g.ref, m = ESITI[mano[k]] && REG.find(x => x.k === k);
  return m && m.mercato === g.mercato && String(m.linea) === String(g.linea) && m.lato === g.lato && m.book === g.book ? mano[k] : g.esito;
}
function conEsito(r) {
  let e = ESITI[mano[r.k]] ? mano[r.k] : null, pagata = r.quota, gambe = r.gambe;
  const aMano = !!e;
  if (gambe) {
    const g2 = gambe.map(g => ({...g, esito: esitoGamba({...g, book: g.book || r.book})}));
    if (!e && g2.some((g, n) => g.esito !== gambe[n].esito)) {
      const es = g2.map(g => g.esito), vinte = g2.filter(g => g.esito === "vinta");
      e = es.includes("persa") ? "persa" : es.some(x => !x) ? "attesa" : es.includes("non trovata") ? "non trovata" : vinte.length ? "vinta" : "rimborsata";
      if (vinte.length === 1) pagata = vinte[0].quota;
    }
    gambe = g2;
  }
  if (!e) return r;
  if (e === "attesa") e = null;
  return {...r, gambe, esito: e, auto: r.esito, aMano, pagata, profitto: e === "vinta" ? r.stake * (pagata - 1) : e === "persa" ? -r.stake : 0};
}
function tendina(r) {
  const m = ESITI[mano[r.k]] ? mano[r.k] : "";
  if (new Date(r.inizio) > Date.now() && !m) return "";       // solo a partita iniziata
  const auto = m ? r.auto : r.esito;
  return `<br><select class="esm ${m ? "on" : ""}" data-k="${esc(r.k)}" aria-label="Esito di ${esc(r.casa)} - ${esc(r.trasferta)}"><option value="">Automatico: ${auto ? (ESITI[auto] || "non trovato").toLowerCase() : "in attesa"}</option>${Object.entries(ESITI).map(([v, n]) => `<option value="${v}" ${v === m ? "selected" : ""}>${n} (messo da me)</option>`).join("")}</select>`;
}
function conMiaQuota(r) {
  // la stessa giocata, ma con la quota presa davvero
  const q = mie[r.k].q, e = r.esito;
  const profitto = e === "vinta" ? r.stake * (q * (r.pagata ? r.pagata / r.quota : 1) - 1) : e === "persa" ? -r.stake : 0;
  return {...r, quota: q, profitto, clv: r.pin_ch ? q / r.pin_ch - 1 : null};
}
function apriPartita(e) {
  // clic su un segnale ancora aperto: porta alla partita in Home, sul mercato e sulla linea giusta
  const b = e.target.closest(".reg.apribile, button.gamba"); if (!b || (!b.matches(".gamba") && e.target.closest("a, button, input, select, .tip"))) return;
  vista("home"); scegli(+b.dataset.i, M_DA_CHIAVE[b.dataset.mk]);
  const riga = M_DA_CHIAVE[b.dataset.mk] && document.querySelector(`#righe .linea[data-key="${b.dataset.key}"]`);
  if (riga) riga.classList.add("lampo");
}
function avviaConteggi() {
  $("c-lista").addEventListener("click", apriPartita);
  $("c-lista").addEventListener("keydown", e => { if (e.key === "Enter" && e.target.matches(".reg.apribile")) apriPartita(e); });
  $("c-lista").addEventListener("click", e => {
    const b = e.target.closest(".mia"); if (!b) return;
    const k = b.dataset.k, r = REG.find(x => x.k === k);
    if (mie[k]) delete mie[k]; else mie[k] = {q: r ? r.quota : 0};
    salvaMie(); disegnaConteggi();
  });
  $("c-lista").addEventListener("change", e => {
    const t = e.target.closest(".esm");
    if (t) {
      const k = t.dataset.k;
      if (ESITI[t.value]) mano[k] = t.value; else delete mano[k];
      salvaMano(); disegnaConteggi();
      [...document.querySelectorAll("#c-lista .esm")].find(x => x.dataset.k === k)?.focus({preventScroll: true});
      return;
    }
    const i = e.target.closest(".mia-q"); if (!i) return;
    const v = parseFloat(String(i.value).replace(",", "."));
    if (v > 1 && mie[i.dataset.k]) { mie[i.dataset.k].q = v; salvaMie(); disegnaConteggi(); }
  });
  document.querySelectorAll(".scheda").forEach(b => b.addEventListener("click", () => vista(b.dataset.v)));
  try { $("c-euro").value = localStorage.getItem("stake-euro") || ""; } catch (e) {}
  const reg = REG.filter(r => r.livello !== "tolta" && !r.gambe), scelte = (id, campo, nome) => $(id).innerHTML = `<option value="">Tutti</option>` + [...new Set(reg.map(r => r[campo]))].sort().map(v => `<option value="${esc(v)}">${esc(nome(v))}</option>`).join("");
  scelte("c-book", "book", v => BOOK[v] || v); scelte("c-camp", "campionato", v => v); scelte("c-merc", "mercato", v => NOME_M[v] || v);
  $("vista-conteggi").addEventListener("click", e => { const b = e.target.closest("[data-f]"); if (!b) return; const f = b.dataset.f, v = b.dataset.v; cf[f] = v; disegnaConteggi(); const n = [...document.querySelectorAll(`#cf-${f} .g-btn`)].find(x => x.dataset.v === v); if (n) n.focus({preventScroll: true}); });
  $("cf-azzera").addEventListener("click", () => { Object.assign(cf, {periodo: "0", mie: "", stato: "", liv: ""}); for (const id of ["c-stake", "c-book", "c-camp", "c-merc", "c-cerca"]) $(id).value = ""; disegnaConteggi(); });
  $("c-cerca").addEventListener("input", disegnaConteggi);
  $("c-graf").addEventListener("scroll", frecce, {passive: true}); window.addEventListener("resize", frecce);
  for (const [id, v] of [["car-su", -1], ["car-giu", 1]]) $(id).addEventListener("click", () => $("c-graf").scrollBy({left: v * 260, behavior: "smooth"}));
  for (const id of ["c-stake", "c-book", "c-camp", "c-merc", "c-ord"]) $(id).addEventListener("change", disegnaConteggi);
  $("c-euro").addEventListener("input", () => { try { localStorage.setItem("stake-euro", $("c-euro").value); } catch (e) {} disegnaConteggi(); });
  let v = "home"; try { v = localStorage.getItem("vista-corner") || "home"; } catch (e) {}
  vista(v === "conteggi" ? "conteggi" : "home");
}
avvio();
if (DATI) avviaConteggi();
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


# Handicap e 1X2: chi batte più corner ne toglie all'altra squadra (correlazione −0,19 su 4.307 partite), quindi la
# differenza varia più di quanto direbbero due conteggi indipendenti: 1,22 volte (1,21 gen-mag, 1,23 ago-dic 2026).
VAR_DIFF = 1.22


def r_larga(mu, r):
    return mu * mu / max(VAR_DIFF * (mu + mu * mu / r) - mu, 0.05)


def distr_diff(mc_, rc, mt_, rt):
    """Probabilità di ogni differenza (corner casa − corner ospite), da −44 a +44."""
    import numpy as np
    d = np.convolve(nb_pmf(mc_, r_larga(mc_, rc)), nb_pmf(mt_, r_larga(mt_, rt))[::-1])
    return d / d.sum()


def diff_pinnacle(linee, mod):
    """Pinnacle esteso per handicap e 1X2: attesi casa/ospite che riproducono il suo handicap più centrale
    (la somma resta quella del modello). Nel backtest: errore medio 1,1 punti su 11.046 linee Pinnacle."""
    migliore = None
    for linea, lati in linee.items():
        pin = prob_pinnacle(lati)
        if pin and "casa" in pin and (migliore is None or abs(pin["casa"] - 0.5) < abs(migliore[1] - 0.5)):
            migliore = (float(linea), pin["casa"])
    if not migliore or not mod:
        return None
    (mc_, rc, mt_, rt, _), (L, p) = mod, migliore
    tot = mc_ + mt_
    lo, hi = -tot + 1, tot - 1
    for _ in range(20):
        d = (lo + hi) / 2
        if prob_modello("corner_hcp", L, (tot + d) / 2, rc, (tot - d) / 2, rt)["casa"] < p:
            lo = d
        else:
            hi = d
    d = (lo + hi) / 2
    return [round((tot + d) / 2, 3), round((tot - d) / 2, 3), rc, rt]


def diff_1x2(linee, mod):
    """Attesi casa/ospite che riproducono l'1X2 corner dei bookmaker italiani: dice chi è favorito e di quanto.
    Nel backtest stima gli handicap meglio dei nostri attesi e scopre i segni + e − scambiati."""
    lati = next(iter(linee.values()), None) if linee else None
    if not lati or not mod:
        return None
    stime = []
    for b in set(lati.get("1") or {}) & set(lati.get("2") or {}):
        q1, q2 = lati["1"][b], lati["2"][b]
        if b != PIN and q1 > 1 and q2 > 1:
            stime.append((1 / q1) / (1 / q1 + 1 / q2))
    if not stime:
        return None
    p, (mc_, rc, mt_, rt, _) = sum(stime) / len(stime), mod
    tot = mc_ + mt_
    lo, hi = -tot + 1, tot - 1
    for _ in range(20):
        d = (lo + hi) / 2
        r = prob_modello("corner_1x2", 0, (tot + d) / 2, rc, (tot - d) / 2, rt)
        if r["1"] / (r["1"] + r["2"]) < p:
            lo = d
        else:
            hi = d
    return (tot + d) / 2, rc, (tot - d) / 2, rt


def prob_modello(merc, linea, mc_, rc, mt_, rt):
    """Probabilità del modello per ogni esito della linea."""
    if merc in ("corner", "corner_casa", "corner_ospite"):
        mu, r = {"corner": (mc_ + mt_, None), "corner_casa": (mc_, rc), "corner_ospite": (mt_, rt)}[merc]
        return None if r is None else {"over": nb_over(linea, mu, r), "under": 1 - nb_over(linea, mu, r)}
    if merc not in ("corner_1x2", "corner_hcp"):
        return None
    dist = distr_diff(mc_, rc, mt_, rt)
    if merc == "corner_1x2":
        return {"1": float(dist[45:].sum()), "X": float(dist[44]), "2": float(dist[:44].sum())}
    pcasa = float(sum(q for k, q in enumerate(dist) if k - 44 + linea > 0))
    return {"casa": pcasa, "ospite": 1 - pcasa}


PESI = {"pinnacle": 0.60, "italiani": 0.25, "modello": 0.15}   # quota reale unica: media pesata
ITALIANI = ("snai.it", "eurobet.it", "goldbet.it", "betaland.it")
FUORI_LINEA = 0.12      # una quota almeno il 12% sopra tutti gli altri = possibile errore di linea


def prob_italiani(lati):
    """Media delle probabilità senza margine dei bookmaker italiani che quotano tutti gli esiti."""
    esiti = list(lati)
    attesi = 3 if set(esiti) & {"1", "X", "2"} else 2
    stime = []
    for b in ITALIANI:
        q = {k: (lati[k] or {}).get(b) for k in esiti}
        if len([v for v in q.values() if v and v > 1]) < attesi:
            continue
        tot = sum(1 / v for v in q.values() if v and v > 1)
        stime.append({k: (1 / v) / tot for k, v in q.items() if v and v > 1})
    if len(stime) < 2:
        return None
    return {k: sum(st.get(k, 0) for st in stime) / len(stime) for k in esiti}


def quota_reale_unica(lati, prob_mod):
    """Un solo metodo: Pinnacle + media dei bookmaker italiani + modello, con pesi fissi.
    Se una fonte manca, i pesi delle altre vengono riproporzionati."""
    fonti = {"pinnacle": prob_pinnacle(lati), "italiani": prob_italiani(lati), "modello": prob_mod}
    fonti = {k: v for k, v in fonti.items() if v}
    if not fonti:
        return None, ""
    peso = sum(PESI[k] for k in fonti)
    esiti = set().union(*[set(v) for v in fonti.values()])
    p = {e: sum(PESI[k] * v.get(e, 0) for k, v in fonti.items() if e in v) /
         sum(PESI[k] for k, v in fonti.items() if e in v) for e in esiti}
    return p, "+".join({"pinnacle": "P", "italiani": "I", "modello": "M"}[k] for k in fonti)


PESI = {"pinnacle": 1.0, "italiani": 0.60, "modello": 0.40}   # dal backtest: con Pinnacle si usa solo Pinnacle
SOGLIA_ERRORE = 0.12   # un bookmaker paga il 12% in più del migliore degli altri: errore di linea


def prob_consenso(lati, escludi=None):
    """Media senza margine dei bookmaker italiani che quotano tutti gli esiti della linea."""
    esiti, stime = list(lati), []
    libri = {b for v in lati.values() for b in (v or {}) if b != PIN and b != escludi}
    for b in libri:
        q = [(lati[e] or {}).get(b) for e in esiti]
        if all(x and x > 1 for x in q):
            tot = sum(1 / x for x in q)
            stime.append({e: (1 / x) / tot for e, x in zip(esiti, q)})
    if len(stime) < 2:
        return None
    return {e: sum(st[e] for st in stime) / len(stime) for e in esiti}


def mu_pinnacle(linee, r):
    """Corner attesi secondo Pinnacle: dalla sua linea più centrale si ricava la media della binomiale negativa."""
    migliore = None
    for linea, lati in linee.items():
        pin = prob_pinnacle(lati)
        if pin and "over" in pin and (migliore is None or abs(pin["over"] - 0.5) < abs(migliore[1] - 0.5)):
            migliore = (float(linea), pin["over"])
    if not migliore or not r:
        return None
    L, p = migliore
    lo, hi = 0.05, 40.0
    for _ in range(45):
        m = (lo + hi) / 2
        if nb_over(L, m, r) < p:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def quota_reale(lati, p_mod, pin_est=None):
    """Quota reale unica. Backtest: il modello non migliora Pinnacle, quindi con Pinnacle si usa solo Pinnacle;
    senza Pinnacle, media bookmaker italiani (60%) + modello (40%)."""
    pin = prob_pinnacle(lati)
    if pin:
        return pin, "P"
    if pin_est:                      # linea che Pinnacle non quota: Pinnacle esteso
        return pin_est, "PE"
    fonti = {"italiani": prob_consenso(lati), "modello": p_mod}
    fonti = {k: v for k, v in fonti.items() if v}
    if not fonti:
        return None, ""
    peso = sum(PESI[k] for k in fonti)
    esiti = set.intersection(*[set(v) for v in fonti.values()])
    probs = {e: sum(PESI[k] * fonti[k][e] for k in fonti) / peso for e in esiti}
    tot = sum(probs.values())
    return {e: v / tot for e, v in probs.items()}, "+".join(k[0].upper() for k in ("pinnacle", "italiani", "modello") if k in fonti)


def margine(merc, lato, L, mod):
    """Corner di margine a favore della giocata rispetto agli attesi (negativo = attesi contro)."""
    if not mod:
        return None
    mc_, _, mt_, _, _ = mod
    mu = {"corner": mc_ + mt_, "corner_casa": mc_, "corner_ospite": mt_}.get(merc)
    if mu is not None:
        return mu - L if lato == "over" else L - mu
    if merc == "corner_hcp":
        d = mc_ - mt_ + L
        return d if lato == "casa" else -d
    if merc == "corner_1x2":
        d = mc_ - mt_
        return {"1": d, "2": -d, "X": 0.5 - abs(d)}.get(lato)
    return None


def esito_passato(merc, lato, L, h, casa):
    """La giocata sarebbe stata vinta in quello scontro diretto? (corner della squadra di oggi)"""
    c_oggi = h["cc"] if h["casa"] == casa else h["ct"]
    t_oggi = h["ct"] if h["casa"] == casa else h["cc"]
    v = {"corner": c_oggi + t_oggi, "corner_casa": c_oggi, "corner_ospite": t_oggi}.get(merc)
    if v is not None:
        return v > L if lato == "over" else v < L
    if merc == "corner_hcp":
        return (c_oggi + L > t_oggi) if lato == "casa" else (c_oggi + L < t_oggi)
    if merc == "corner_1x2":
        return {"1": c_oggi > t_oggi, "2": c_oggi < t_oggi, "X": c_oggi == t_oggi}.get(lato)
    return None


def punteggio(ev, marg, pin_ok, it_ok, mod_ok, h2h_si, h2h_n):
    """0-100: valore (max 35, pieno da +20%) + margine dagli attesi (max 30, pieno da 1,01 corner)
    + conferme (Pinnacle 15, modello 10, bookmaker 5) + scontri diretti (±5). Ritorna (totale, parti)."""
    v = 35 * min(max(ev, 0), 0.20) / 0.20
    m = 12 if marg is None else 0 if marg <= 0 else 30 if marg >= 1.01 else 30 * marg / 1.01
    c = (15 if pin_ok else 0) + (10 if mod_ok else 0) + (5 if it_ok else 0)
    h = 0
    if h2h_n:
        peso = 5 if h2h_n >= 3 else 3 if h2h_n == 2 else 1.5
        h = peso * (2 * h2h_si / h2h_n - 1)
    tot = round(max(0, min(100, v + m + c + h)))
    return tot, {"v": round(v, 1), "m": round(m, 1), "c": c, "h": round(h, 1)}

def linee_centrali(linee):
    """Per ogni bookmaker: la linea che quota come 'centrale' (Over ~50% senza margine)."""
    out = {}
    libri = {b for lati in linee.values() for v in lati.values() for b in (v or {})}
    for b in libri:
        migliore = None
        for linea, lati in linee.items():
            o = (lati.get("over") or lati.get("casa") or {}).get(b)
            u = (lati.get("under") or lati.get("ospite") or {}).get(b)
            if o and u and o > 1 and u > 1:
                po = (1 / o) / (1 / o + 1 / u)
                if migliore is None or abs(po - 0.5) < abs(migliore[1] - 0.5):
                    migliore = (float(linea), po)
        if migliore and abs(migliore[1] - 0.5) <= 0.12:
            out[b] = migliore[0]
    return out


def segno_giusto(lati, book, p_12):
    """Falso se l'handicap del bookmaker è lontano dall'1X2 (es. la favorita con il + invece del −): dato da scartare."""
    q1, q2 = (lati.get("casa") or {}).get(book), (lati.get("ospite") or {}).get(book)
    if not q1 or not q2:
        return False
    return abs((1 / q1) / (1 / q1 + 1 / q2) - p_12["casa"]) <= 0.15


def trova_segnalazioni(prossime, campionati, stato, bc, bt):
    """Un solo metodo: per ogni linea la quota reale unica; si segnala quando un bookmaker
    italiano paga di più (valore) o paga molto più degli altri bookmaker (errore di linea)."""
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
        pin_diff = diff_pinnacle(p["corner"].get("corner_hcp") or {}, mod)
        if pin_diff:
            for m_ in ("corner_hcp", "corner_1x2"):
                if m_ in p["corner"]:
                    p.setdefault("pin_mu", {})[m_] = pin_diff
        d12 = diff_1x2(p["corner"].get("corner_1x2"), mod) if p["corner"].get("corner_hcp") else None
        for merc, linee in p["corner"].items():
            centrali = linee_centrali(linee) if merc != "corner_1x2" else {}
            r_m = {"corner": "r_tot", "corner_casa": "r_casa", "corner_ospite": "r_osp"}.get(merc)
            mu_pe = mu_pinnacle(linee, c[r_m]) if (r_m and c is not None) else None
            if mu_pe:
                p.setdefault("pin_mu", {})[merc] = [round(mu_pe, 3), c[r_m]]
            mu_m = None
            if mod:
                mu_m = {"corner": mod[0] + mod[2], "corner_casa": mod[0], "corner_ospite": mod[2]}.get(merc)
            for linea, lati in linee.items():
                L = float(linea)
                p_mod, attesi, dist = None, None, 0
                if mod:
                    mc_, rc, mt_, rt, rtot = mod
                    if merc == "corner":
                        po = nb_over(L, mc_ + mt_, rtot)
                        p_mod = {"over": po, "under": 1 - po}
                    else:
                        p_mod = prob_modello(merc, L, mc_, rc, mt_, rt)
                    attesi = {"corner": mc_ + mt_, "corner_casa": mc_, "corner_ospite": mt_}.get(merc)
                    if attesi is not None:
                        dist = abs(L - attesi)
                    elif merc == "corner_hcp":
                        attesi, dist = mc_ - mt_, abs(mc_ - mt_ + L)
                pe = None
                if mu_pe:
                    po_ = nb_over(L, mu_pe, c[r_m])
                    pe = {"over": po_, "under": 1 - po_}
                elif pin_diff and merc in ("corner_hcp", "corner_1x2"):
                    pe = prob_modello(merc, L, pin_diff[0], pin_diff[2], pin_diff[1], pin_diff[3])
                p_12 = prob_modello(merc, L, *d12) if merc == "corner_hcp" and d12 else None
                probs, fonti = quota_reale(lati, p_mod, pe)
                if not probs:
                    continue
                pin = prob_pinnacle(lati)
                for lato, quote in lati.items():
                    prob = probs.get(lato)
                    if prob is None or not 0.08 <= prob <= 0.92:
                        continue
                    reale = 1 / prob
                    marg = margine(merc, lato, L, mod)
                    storia = [esito_passato(merc, lato, L, h, p["casa"]) for h in p.get("h2h") or []]
                    storia = [x for x in storia if x is not None]
                    for book, q in quote.items():
                        if book == PIN or q < reale * 0.97:
                            continue
                        altri = [v for b, v in quote.items() if b != book and b != PIN and v and v > 1]
                        fuori = bool(altri) and q / max(altri) - 1 >= SOGLIA_ERRORE
                        # errore di linea: il bookmaker mette la sua linea centrale ad almeno 1 corner dagli attesi
                        # (e Pinnacle, se c'è, non è d'accordo con lui) e questa giocata va verso gli attesi
                        lb, lp = centrali.get(book), centrali.get(PIN)
                        linea_spostata = (lb is not None and mu_m is not None and abs(lb - mu_m) >= 1.0
                                          and (lp is None or abs(lb - lp) >= 1.0)
                                          and ((lato == "over" and mu_m > lb) or (lato == "under" and mu_m < lb)))
                        if merc == "corner_hcp" and mod and lb is not None:
                            d_ = mod[0] - mod[2] + lb     # quanto gli attesi superano l'handicap centrale del bookmaker
                            linea_spostata = (abs(d_) >= 1.0 and (lp is None or abs(lb - lp) >= 1.0)
                                              and (d_ > 0) == (lato == "casa"))
                        cons = prob_consenso(lati, escludi=book)
                        pin_ok = bool(pin and lato in pin and q * pin[lato] > 1)
                        it_ok = bool(cons and lato in cons and q * cons[lato] > 1)
                        mod_ok = bool(p_mod and lato in p_mod and q * p_mod[lato] > 1)
                        out.append({"i": i, "partita": p["nome"], "inizio": p["inizio"], "campionato": p["campionato"],
                                    "mercato": merc, "linea": linea, "lato": lato, "bookmaker": book,
                                    "quota": q, "reale": round(reale, 3), "prob": round(prob, 3),
                                    "diff": round(q - reale, 3), "fonti": fonti,
                                    **({"prob_12": round(p_12[lato], 4), "segno_ok": segno_giusto(lati, book, p_12)}
                                       if p_12 else {}),
                                    "mod_ok": None if not p_mod or lato not in p_mod else mod_ok,
                                    "pin_ok": None if not pin else pin_ok, "it_ok": None if not cons else it_ok,
                                    "margine": None if marg is None else round(marg, 2),
                                    "h2h_si": sum(storia), "h2h_n": len(storia),
                                    **dict(zip(("punteggio", "parti"), punteggio(q / reale - 1, marg, pin_ok, it_ok, mod_ok, sum(storia), len(storia)))),
                                    "fuori_linea": fuori, "migliore_altri": max(altri) if altri else None,
                                    "linea_spostata": bool(linea_spostata), "linea_book": lb, "linea_pin": lp,
                                    "attesi": None if attesi is None else round(attesi, 2),
                                    "dist": round(dist, 2), "sospetta": q / reale - 1 > 0.4})
    out.sort(key=lambda x: (x["inizio"], -x["diff"]))
    print(f"Occasioni (anche quasi): {len(out)}, di cui fuori linea: {sum(x['fuori_linea'] for x in out)}")
    return out


# ---------------------------------------------------------------------------
# REGISTRO CONTEGGI: ogni segnale viene annotato la prima volta che compare
# (miglior bookmaker in quel momento); dopo la partita si legge il risultato
# da football-data e si aggiorna il bilancio per livello.
# Stesse regole della pagina (filtri di default: +0,10 di quota e +3% di valore).
# ---------------------------------------------------------------------------
FILE_REG = "storico/registro.json"
LIMITE_M = 0.5
ORE_TARDI = 8
RANGO_REG = {"cartellini": 2.8, "limite": 1, "prova": 2, "errprova": 2.3, "tardiva": 2.5, "buona": 3, "forte": 4, "errore": 5}
GIOCABILI = ("errore", "forte", "buona")
MAX_PARTITA = 1.5     # stake massimo in tutto sulla stessa partita (linee legate tra loro)
FATT_REG = {"errore": 1.0, "errprova": 0.25, "forte": 1.0, "buona": 0.75, "limite": 0.5, "prova": 0.25, "tardiva": 0.25}
KELLY_TIPO = 0.10 / (1.90 - 1)


def _contro(x):
    n = x.get("h2h_n") or 0
    return n >= 2 and x["h2h_si"] / n <= 0.34


def livello_reg(x, ora):
    """Copia in Python di livello() della pagina, con i filtri di default."""
    m, ev = x.get("margine"), x["quota"] / x["reale"] - 1
    if ev > 0.4:                       # errori enormi: nascosti di default (quasi sempre dati sbagliati)
        return ""
    if m is not None and m <= 0:
        return ""
    if not (x["diff"] >= 0.10 - 1e-9 and ev >= 0.03 - 1e-9):
        return "vicina" if x["quota"] >= x["reale"] else ""
    pin, est, contro = x["fonti"] == "P", x["fonti"] == "PE", _contro(x)
    lontana = m is None or m > LIMITE_M
    if pin and ev >= 0.12 and not contro:
        liv = "forte"
    elif (pin or est) and lontana and m is not None and not contro:
        liv = "buona"
    else:
        liv = "limite"
    ore = (datetime.fromisoformat(x["inizio"].replace("Z", "+00:00")) - ora).total_seconds() / 3600
    if x["mercato"] in MERCATI_IN_PROVA and liv in ("forte", "buona"):
        # backtest su 4.307 partite: senza errore di linea CLV circa zero, con errore CLV +10% ma solo 26 giocate
        return "errprova" if x.get("linea_spostata") or x.get("fuori_linea") else "limite"
    if ore < ORE_TARDI and liv in ("forte", "buona"):
        return "tardiva"        # Forte o Buona a meno di 8 ore: categoria a parte, solo per i conteggi
    if x.get("linea_spostata") or x.get("fuori_linea"):
        return "errore" if liv in ("forte", "buona") else "errprova"    # confermato solo se è anche Forte o Buona
    if ore < ORE_TARDI:
        liv = "limite"
    if liv == "limite" and not pin and not est and m is not None and m > LIMITE_M and not contro:
        liv = "prova"
    return liv


def stake_reg(x, liv):
    q, p = x["quota"], x["prob"]
    k = (p * q - 1) / (q - 1)
    if k <= 0:
        return 0.25
    fatt = FATT_REG[liv]
    return min(fatt, max(0.25, round(4 * k / KELLY_TIPO * fatt) / 4))


def esito_reg(merc, lato, linea, cc, ct):
    """True vinta, False persa, None rimborsata."""
    L = float(linea)
    if merc in ("corner", "corner_casa", "corner_ospite"):
        v = cc + ct if merc == "corner" else cc if merc == "corner_casa" else ct
        return None if v == L else (v > L) == (lato == "over")
    if merc == "corner_1x2":
        return {"1": cc > ct, "X": cc == ct, "2": cc < ct}[lato]
    if merc == "corner_hcp":
        d = cc + L - ct
        return None if d == 0 else (d > 0) == (lato == "casa")
    return None


# ---------------------------------------------------------------------------
# NOTIFICHE sul telefono quando compare (o sale di livello) un segnale Forte, Buono o errore di linea confermato.
# Funzionano solo se su GitHub c'è il secret NTFY_TOPIC (app ntfy) oppure
# TELEGRAM_TOKEN + TELEGRAM_CHAT_ID (bot Telegram). Senza secret non fa nulla.
# ---------------------------------------------------------------------------
LIVELLI_NOTIFICA = ("errore", "forte", "buona")
# Backtest 25/12/2026 (4.307 partite): handicap 22 giocate ROI +2%, 1X2 59 giocate ROI +8%. Troppo poco per giocarli:
# si annotano nei Conteggi come "in prova" o "al limite", senza notifica e senza occupare lo stake della partita.
MERCATI_IN_PROVA = ("corner_hcp", "corner_1x2")
NOTIFICHE = []
SITO = "https://leonardosettimelli.github.io/calcolatore-corner/"
BOOK_NOME = {"snai.it": "Snai", "eurobet.it": "Eurobet", "goldbet.it": "Goldbet", "betaland.it": "Betaland"}
PROVE = []            # giocate in test su 1X2 e handicap, per la pagina
NOME_NOT = {"cartellini": "CARTELLINI", "forte": "★ FORTE", "buona": "BUONA", "errore": "★ ERRORE DI LINEA", "errprova": "ERRORE IN PROVA", "limite": "AL LIMITE", "prova": "DA PROVARE"}
STAKE_NOT = {1.0: "stake intero", 0.75: "¾ di stake", 0.5: "½ stake", 0.25: "¼ di stake", 0.0: "oltre 1½ stake sulla partita: non giocarla"}


def testo_notifica(v, altre=()):
    """Titolo e testo per la linea migliore; altre = le altre linee nuove della stessa partita."""
    virg = lambda n: f"{n:.2f}".replace(".", ",")
    L = float(v["linea"])
    if v["mercato"] == "corner_1x2":
        giocata = {"1": f"1 · {v['casa']} più corner", "X": "X · stesso numero di corner",
                   "2": f"2 · {v['trasferta']} più corner"}[v["lato"]]
    elif v["mercato"] == "corner_hcp":
        h = L if v["lato"] == "casa" else -L
        giocata = f"{v['casa'] if v['lato'] == 'casa' else v['trasferta']} {h:+g} corner".replace(".", ",")
    else:
        chi = {"corner": "corner totali", "corner_casa": f"corner {v['casa']}", "corner_ospite": f"corner {v['trasferta']}",
               "cart": "cartellini totali", "cart_casa": f"cartellini {v['casa']}", "cart_ospite": f"cartellini {v['trasferta']}"}
        giocata = f"{v['lato'].capitalize()} {v['linea'].replace('.', ',')} {chi[v['mercato']]}"
    ini = datetime.fromisoformat(v["inizio"].replace("Z", "+00:00")).astimezone(ZoneInfo("Europe/Rome"))
    giorni = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]
    book = {"snai.it": "Snai", "eurobet.it": "Eurobet", "goldbet.it": "Goldbet", "betaland.it": "Betaland"}.get(v["book"], v["book"])
    titolo = f"{NOME_NOT.get(v['livello'], v['livello'].upper())} · {giocata}"
    corpo = (f"{v['casa']} - {v['trasferta']} ({v['campionato']}), {giorni[ini.weekday()]} {ini:%d/%m %H:%M}\n"
             f"{book} {virg(v['quota'])} (reale {virg(v['reale'])}) · {STAKE_NOT.get(v['stake'], v['stake'])}")
    if v["stake"] > 0:   # sotto questa quota il vantaggio minimo non c'è più: stessa regola di "Gioca da" in pagina
        cart = v["mercato"].startswith("cart")
        corpo += f"\nGioca solo da {virg(max(v['reale'] + 0.10, v['reale'] * (1.08 if cart else 1.03)))} in su"
        if cart:
            corpo += ("\nMercato: U/O PUNTI CARTELLINI (MAX 2 PER GIOCATORE): il rosso vale 1" if v["book"] in ("snai.it", "sisal.it")
                      else "\nControlla nel regolamento che il rosso valga 2")
    if altre:
        corpo += "\nStessa partita, linee legate (in tutto max 1½ stake):"
        for w in altre:
            t, c = testo_notifica(w)
            corpo += f"\n• {t} · {' · '.join(c.splitlines()[1:])}"
    return titolo, corpo


def link_giocata(v, prossime):
    """Link al bookmaker per una giocata: carrello già pronto se c'è, altrimenti la pagina della partita."""
    for p in prossime:
        if (p["campionato"], p["casa"], p["trasferta"], p["inizio"][:10]) == (v["campionato"], v["casa"], v["trasferta"], v["inizio"][:10]):
            return (p.get("slip") or {}).get(f"{v['mercato']}|{v['linea']}|{v['lato']}|{v['book']}") or (p.get("link") or {}).get(v["book"])
    return None


def invia_notifiche(registro=(), prossime=()):
    if os.environ.get("NOTIFICA_TEST") == "1":
        # prova dal pulsante "Run workflow": usa il miglior segnale ancora da giocare, scritto come una notifica vera
        aperti = [v for v in registro if not v.get("esito")]
        aperti.sort(key=lambda v: (-RANGO_REG.get(v["livello"], 0), v["inizio"]))
        if aperti:
            v = dict(aperti[0])
            v["livello_vero"] = v["livello"]
        else:
            v = {"livello": "buona", "casa": "Squadra A", "trasferta": "Squadra B", "campionato": "Esempio",
                 "inizio": datetime.now(timezone.utc).isoformat(), "mercato": "corner", "linea": "9.5", "lato": "over",
                 "book": "snai.it", "quota": 1.95, "reale": 1.75, "stake": 0.75}
        NOTIFICHE[:] = [dict(v, prova=True)]
    if not NOTIFICHE:
        return
    topic, tg, chat = os.environ.get("NTFY_TOPIC"), os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not topic and not (tg and chat):
        print(f"Notifiche: {len(NOTIFICHE)} segnali, ma nessun secret NTFY_TOPIC o TELEGRAM_* impostato")
        return
    # un solo messaggio per partita: la linea migliore nel titolo, le altre sotto
    gruppi = {}
    for v in sorted(NOTIFICHE, key=lambda v: (-RANGO_REG.get(v["livello"], 0), v["inizio"])):
        gruppi.setdefault((v["campionato"], v["casa"], v["trasferta"], v["inizio"], v["mercato"].startswith("cart")), []).append(v)
    inviate = 0
    for v, *altre in list(gruppi.values())[:15]:
        titolo, corpo = testo_notifica(v, altre)
        lk = link_giocata(v, prossime)
        if v.get("prova"):
            nome = {"errore": "errore di linea confermato", "errprova": "errore in prova", "forte": "forte", "buona": "buona", "limite": "al limite", "prova": "da provare"}
            titolo = f"PROVA · {titolo}"
            corpo += ("\n(notifica di prova: segnale " + nome.get(v.get("livello_vero"), "inventato") + ", non è un nuovo avviso)")
        inviate += spedisci(topic, tg, chat, titolo, corpo, 4 if v["livello"] in ("errore", "forte") else 3, v["book"], lk)
    print(f"Notifiche inviate: {inviate} ({len(NOTIFICHE)} segnali)")


# ---------------------------------------------------------------------------
# DOPPIE: i segnali da giocare combinati a due a due, con 1/10 di stake l'una, in aggiunta alle singole.
# Partite diverse, stesso giorno e stesso bookmaker; per ogni giorno e bookmaker al massimo i 5 segnali migliori.
# Backtest 25/12/2026 su 446 singole vere: 343 doppie in 73 giornate, 31% vinte, ROI +61% [+26; +94]; con un vantaggio
# realistico dell'8% a giocata +17%, e una stagione su 5 in perdita. Conteggio a parte, non entra nel totale delle singole.
# DOPPIE IN TEST: almeno una delle due giocate viene da un metodo in test. Senza notifica e contate a parte
# (backtest prudente su 166: +41%, ma l'incertezza va da -34% a +127%: troppo larga per giocarle).
# ---------------------------------------------------------------------------
STAKE_DOPPIA, MAX_SEGNALI_DOPPIE = 0.1, 5
DOPPIE_NUOVE = []
DOPPIE_TEST = []      # per la pagina


def giorno_it(inizio):
    return datetime.fromisoformat(inizio.replace("Z", "+00:00")).astimezone(ZoneInfo("Europe/Rome")).date().isoformat()


def gamba_ora(v, p, ora):
    """La giocata con la quota di adesso, se si può ancora giocare; altrimenti None."""
    cart = v["mercato"].startswith("cart")
    ore = (datetime.fromisoformat(v["inizio"].replace("Z", "+00:00")) - ora).total_seconds() / 3600
    lati = ((p.get("cart" if cart else "corner") or {}).get(v["mercato"]) or {}).get(v["linea"]) or {}
    q = (lati.get(v["lato"]) or {}).get(v["book"])
    giusta = v.get("pin_ch") or v.get("reale") or v["giusta"]
    minima = round(max(giusta + 0.10, giusta * (1.08 if cart else 1.03)), 2)
    if ore <= (0 if cart else ORE_TARDI) or not q or q < minima - 1e-9:
        return None
    return {**{c: v[c] for c in ("campionato", "casa", "trasferta", "inizio", "mercato", "linea", "lato")},
            "quota": q, "giusta": giusta, "minima": minima, "tipo": "cartellini" if cart else "voci"}


def aggiorna_doppie(prossime, ora):
    """Crea le doppie nuove, chiude quelle finite e restituisce l'elenco per la pagina (quelle in test vanno in DOPPIE_TEST)."""
    DOPPIE_NUOVE.clear()
    DOPPIE_TEST.clear()
    if not os.path.exists(FILE_REG):
        return []
    with open(FILE_REG) as f:
        reg = json.load(f)
    doppie, in_test = reg.setdefault("doppie", {}), reg.setdefault("doppie_test", {})
    partita = lambda v: "|".join([v["campionato"], v["casa"], v["trasferta"], v["inizio"][:10]])
    indice = {partita(p): p for p in prossime}
    # 1) segnali aperti e ancora giocabili, uno per partita e bookmaker: prima i confermati, poi quello col vantaggio più alto
    aperti = [(k, v, "voci", False) for k, v in reg.get("voci", {}).items() if v["livello"] in GIOCABILI and v["mercato"] not in MERCATI_IN_PROVA]
    aperti += [(k, v, "cartellini", bool(v.get("alta")) or v.get("gruppo") == "over2") for k, v in reg.get("cartellini", {}).items()]
    aperti += [(k, v, tipo, True) for tipo in ("candidato_1x2", "candidato_hcp", "cart_1x2", "cart_betaland") for k, v in reg.get(tipo, {}).items()]
    ordine = lambda g: (g["test"], -g["quota"] / g["giusta"])
    gruppi = {}
    for k, v, tipo, test in aperti:
        p = indice.get(partita(v))
        if v["esito"] is not None or not v.get("stake") or not p:
            continue
        g = gamba_ora(v, p, ora)
        if not g:
            continue
        g.update(ref=k, tipo=tipo, test=test)
        d = gruppi.setdefault((giorno_it(v["inizio"]), v["book"]), {})
        m = d.get(partita(v))
        if m is None or ordine(g) < ordine(m):
            d[partita(v)] = g
    # 2) tutte le coppie nuove; le partite già usate in quel giorno contano nel massimo di 5.
    #    Due segnali confermati = doppia da giocare; se almeno uno è in test, la doppia è in test
    for (giorno, book), tutti in gruppi.items():
        for elenco, prova in ((doppie, False), (in_test, True)):
            d = tutti if prova else {m: g for m, g in tutti.items() if not g["test"]}
            usate = {partita(g) for x in elenco.values() if x["giorno"] == giorno and x["book"] == book for g in x["gambe"]}
            nuove = sorted((m for m in d if m not in usate), key=lambda m: ordine(d[m]))
            scelte = [m for m in d if m in usate] + nuove[:max(0, MAX_SEGNALI_DOPPIE - len(usate))]
            for i, a in enumerate(scelte):
                for b in scelte[i + 1:]:
                    k = "||".join(["doppiatest" if prova else "doppia", book, *sorted((a, b))])
                    if k in elenco or (prova and not d[a]["test"] and not d[b]["test"]):
                        continue
                    gambe = sorted((dict(d[a]), dict(d[b])), key=lambda g: g["inizio"])
                    elenco[k] = {"k": k, "giorno": giorno, "book": book, "inizio": gambe[0]["inizio"], "gambe": gambe,
                                 "quota": round(gambe[0]["quota"] * gambe[1]["quota"], 2),
                                 "reale": round(gambe[0]["giusta"] * gambe[1]["giusta"], 2),
                                 "minima": math.ceil(round(gambe[0]["minima"] * gambe[1]["minima"] * 100, 6)) / 100,
                                 "stake": STAKE_DOPPIA, "visto": ora.isoformat(timespec="minutes"), "esito": None}
                    if not prova:
                        DOPPIE_NUOVE.append(elenco[k])
    # 3) risultati e chiusura Pinnacle, presi dalle singole
    chiuse = 0
    for x in [*doppie.values(), *in_test.values()]:
        # la giocata della doppia segue il suo segnale; se quello è stato sostituito, segue i dati propri (cartellini.gambe_staccate)
        vv = [v if stessa(g, v := reg.get(g["tipo"], {}).get(g["ref"])) else g for g in x["gambe"]]
        # quota di chiusura: di ogni giocata sul bookmaker della doppia, e della doppia intera (il prodotto)
        for g in x["gambe"]:
            g.setdefault("book", x["book"])
            p = indice.get(partita(g))
            if p and datetime.fromisoformat(g["inizio"].replace("Z", "+00:00")) > ora:
                segna_quota(g, p, ora)
        if all(g.get("q_ch") for g in x["gambe"]):
            x["q_ch"] = round(x["gambe"][0]["q_ch"] * x["gambe"][1]["q_ch"], 2)
            x["q_def"] = all(g.get("q_def") for g in x["gambe"])
        if x["esito"] is not None and all(g.get("esito") == v.get("esito") for g, v in zip(x["gambe"], vv)):
            continue               # già chiusa; si rifà solo se il risultato ufficiale ha cambiato una delle due
        if x["esito"] is not None:
            x.update(esito=None)
            x.pop("profitto", None), x.pop("pagata", None)
        if all(v.get("pin_ch") for v in vv):
            x["pin_ch"] = round(vv[0]["pin_ch"] * vv[1]["pin_ch"], 3)
            x["clv"] = round(x["quota"] / x["pin_ch"] - 1, 4)
        for g, v in zip(x["gambe"], vv):
            g["esito"] = v.get("esito")
        # adesso le due quote ci sono ancora e sono abbastanza alte?
        pp = [indice.get(partita(g)) for g in x["gambe"]]
        x["ok"] = all(v and p and gamba_ora(dict(v, book=x["book"]), p, ora) for v, p in zip(vv, pp))
        es = [g["esito"] for g in x["gambe"]]
        if "persa" in es:
            x.update(esito="persa", profitto=-x["stake"])
        elif None in es:
            continue
        elif "non trovata" in es:
            x.update(esito="non trovata", profitto=0)
        elif "vinta" not in es:
            x.update(esito="rimborsata", profitto=0)
        else:      # una singola rimborsata vale quota 1
            x["pagata"] = x["quota"] if es == ["vinta", "vinta"] else next(g["quota"] for g in x["gambe"] if g["esito"] == "vinta")
            x.update(esito="vinta", profitto=round(x["stake"] * (x["pagata"] - 1), 3))
        chiuse += 1
    with open(FILE_REG, "w") as f:
        json.dump(reg, f, ensure_ascii=False, indent=0)
    print(f"Doppie: {len(doppie)} annotate ({len(DOPPIE_NUOVE)} nuove, {chiuse} chiuse ora), {len(in_test)} in test")
    DOPPIE_TEST[:] = sorted(in_test.values(), key=lambda x: x["inizio"], reverse=True)
    return sorted(doppie.values(), key=lambda x: x["inizio"], reverse=True)


def schedina_unica(xx):
    """Le singole da mettere in un'unica schedina a sistema, se le doppie sono tutte le coppie possibili tra 3 o più; o None."""
    gambe = {g["ref"]: g for x in xx for g in x["gambe"]}
    n = len(gambe)
    return sorted(gambe.values(), key=lambda g: g["inizio"]) if n >= 3 and len(xx) == n * (n - 1) // 2 else None


def testo_doppie(xx):
    """Un solo messaggio che dice esattamente come giocare le doppie nuove dello stesso giorno e bookmaker."""
    virg = lambda n: f"{n:.2f}".replace(".", ",")
    giorno, book = "/".join(reversed(xx[0]["giorno"][5:].split("-"))), BOOK_NOME.get(xx[0]["book"], xx[0]["book"])
    nome = lambda g: testo_notifica({**g, "livello": "buona", "book": "", "reale": g["giusta"], "stake": 0})[0].split(" · ", 1)[1]
    riga = lambda g: f"{nome(g)} ({g['casa']} - {g['trasferta']}) @ {virg(g['quota'])}, gioca da {virg(g['minima'])}"
    n, tutte = len(xx), schedina_unica(xx)
    if tutte:
        m = len(tutte)
        return f"DOPPIE DA GIOCARE · 1 schedina su {book} per il {giorno}", (
            f"Segnali tutti confermati. Metti nella STESSA schedina questi {m} segnali:\n" + "\n".join(f"{i}) {riga(g)}" for i, g in enumerate(tutte, 1))
            + f"\nPoi scegli SISTEMA > DOPPIE (2 su {m}): sono {n} doppie da 1/10 di stake l'una. Con stake da 20 €: 2 € a doppia, {2 * n} € in tutto."
            + "\nSe una quota è scesa sotto \"gioca da\", toglila dalla schedina.")
    righe = [f"Schedina {i}, quota {virg(x['quota'])}:\n" + "\n".join(f"  + {riga(g)}" for g in x["gambe"]) for i, x in enumerate(xx, 1)]
    return f"DOPPIE DA GIOCARE · {n} {'schedina' if n == 1 else 'schedine'} su {book} per il {giorno}", (
        ("Segnali confermati. Metti questi 2 nella stessa schedina" if n == 1 else f"Segnali tutti confermati. Fai {n} schedine separate, ognuna con questi 2 segnali")
        + ", tipo DOPPIA, 1/10 di stake (2 € se il tuo stake è 20 €):\n" + "\n".join(righe))


def invia_doppie(prossime=()):
    topic, tg, chat = os.environ.get("NTFY_TOPIC"), os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    gruppi = {}
    for x in DOPPIE_NUOVE:
        gruppi.setdefault((x["giorno"], x["book"]), []).append(x)
    for (_, book), xx in gruppi.items():
        titolo, corpo = testo_doppie(xx)
        lk = link_giocata({**xx[0]["gambe"][0], "book": book}, prossime)
        spedisci(topic, tg, chat, titolo, corpo, 4, book, lk)


def spedisci(topic, tg, chat, titolo, corpo, priorita, book, lk):
    """Manda un messaggio su ntfy e/o Telegram; True se è partito."""
    import urllib.request, urllib.parse
    try:
        if topic:
            dati = json.dumps({"topic": topic, "title": titolo, "message": corpo, "click": SITO, "tags": ["soccer"], "priority": priorita,
                               **({"actions": [{"action": "view", "label": f"Apri {BOOK_NOME.get(book, book)}", "url": lk}]} if lk else {})}).encode()
            urllib.request.urlopen(urllib.request.Request("https://ntfy.sh/", data=dati, method="POST",
                                                          headers={"Content-Type": "application/json"}), timeout=15)
        if tg and chat:
            dati = urllib.parse.urlencode({"chat_id": chat, "text": f"{titolo}\n{corpo}\n{lk or SITO}"}).encode()
            urllib.request.urlopen(f"https://api.telegram.org/bot{tg}/sendMessage", data=dati, timeout=15)
        return True
    except Exception as e:
        print(f"ATTENZIONE notifica non inviata: {type(e).__name__}: {e}")
        return False


def annota_candidato(prove, segnalazioni, prossime, ora):
    """Metodo candidato per l'1X2 corner, scelto il 25/12/2026 confrontando circa 1.700 varianti: ultime 24 ore,
    quota fino a 2,5, linea oltre 0,5 dagli attesi, Pinnacle esteso, valore 3-40%. Nel backtest 73 giocate, ROI +21%
    [+1; +41], ma scelto a posteriori: qui si annota la prima quota di ogni partita, senza notifica, per verificarlo."""
    for x in sorted(segnalazioni, key=lambda x: -x["quota"] / x["reale"]):
        if x["mercato"] != "corner_1x2" or x["fonti"] not in ("P", "PE") or (x["margine"] or 0) <= 0.5:
            continue
        ore = (datetime.fromisoformat(x["inizio"].replace("Z", "+00:00")) - ora).total_seconds() / 3600
        if not 0 < ore <= 24 or x["quota"] > 2.5 or not 0.03 <= x["quota"] / x["reale"] - 1 <= 0.4:
            continue
        p = prossime[x["i"]]
        prove.setdefault("|".join([p["campionato"], p["casa"], p["trasferta"], x["inizio"][:10]]), {
            "campionato": p["campionato"], "casa": p["casa"], "trasferta": p["trasferta"], "inizio": x["inizio"],
            "mercato": x["mercato"], "linea": x["linea"], "lato": x["lato"], "book": x["bookmaker"], "quota": x["quota"],
            "reale": x["reale"], "stake": 1, "visto": ora.isoformat(timespec="minutes"), "esito": None})


def annota_handicap(prove, segnalazioni, prossime, ora):
    """Regola di Leonardo per gli handicap (25/12/2026): dall'1X2 si capisce chi è favorito e di quanto, e da lì la quota
    giusta dell'handicap. Si annota (senza notifica) se la quota è almeno il 3% sopra, gli attesi sono a favore, Pinnacle
    non è contro e il segno + o − è coerente con l'1X2. Backtest: 25 giocate, ROI +32% [+2; +61], ma CLV circa zero."""
    for x in sorted(segnalazioni, key=lambda x: -x["quota"] * (x.get("prob_12") or 0)):
        if x["mercato"] != "corner_hcp" or (x["margine"] or 0) <= 0 or not x.get("prob_12") or not x["segno_ok"]:
            continue
        ini = datetime.fromisoformat(x["inizio"].replace("Z", "+00:00"))
        if ini <= ora or not 0.03 <= x["quota"] * x["prob_12"] - 1 <= 0.6:
            continue
        p = prossime[x["i"]]
        prove.setdefault("|".join([p["campionato"], p["casa"], p["trasferta"], x["inizio"][:10]]), {
            "campionato": p["campionato"], "casa": p["casa"], "trasferta": p["trasferta"], "inizio": x["inizio"],
            "mercato": x["mercato"], "linea": x["linea"], "lato": x["lato"], "book": x["bookmaker"], "quota": x["quota"],
            "reale": x["reale"], "prob_12": x["prob_12"], "fonti": x["fonti"], "stake": 1,
            "visto": ora.isoformat(timespec="minutes"), "esito": None})


def aggiorna_registro(segnalazioni, prossime, partite, ora):
    reg = {"voci": {}}
    if os.path.exists(FILE_REG):
        with open(FILE_REG) as f:
            reg = json.load(f)
    voci = reg.setdefault("voci", {})
    if reg.get("versione", 1) < 2:
        # fino al 24/12/2026 gli errori di linea erano un gruppo solo: quelli vecchi vanno "in prova";
        # se rispettano la nuova regola, risalgono da soli a "errore" (confermato) qui sotto
        for v in voci.values():
            if v["livello"] == "errore":
                v["livello"] = "errprova"
                if v["esito"] is None:
                    v["stake"] = 0.25
        reg["versione"] = 2
    # 1) nuovi segnali: per ogni linea ed esito il bookmaker con la quota migliore
    migliori = {}
    for x in segnalazioni:
        liv = livello_reg(x, ora)
        if not liv:
            continue
        p = prossime[x["i"]]
        k = "|".join([p["campionato"], p["casa"], p["trasferta"], x["inizio"][:10], x["mercato"], x["linea"], x["lato"]])
        if k not in migliori or x["quota"] > migliori[k][0]["quota"]:
            migliori[k] = (x, p, liv)
    nuovi = saliti = 0
    # prima le linee migliori (livello, poi punteggio, come in Home): lo stake massimo della partita va a loro
    ordine = sorted(migliori.items(), key=lambda kv: (-RANGO_REG.get(kv[1][2], 0), -kv[1][0]["punteggio"]))
    for k, (x, p, liv) in ordine:
        if liv == "vicina" or datetime.fromisoformat(x["inizio"].replace("Z", "+00:00")) <= ora:
            continue
        v = voci.get(k)
        if v and RANGO_REG[liv] <= RANGO_REG[v["livello"]]:
            continue
        stake = stake_reg(x, liv)
        if liv in GIOCABILI and x["mercato"] not in MERCATI_IN_PROVA:
            # più linee della stessa partita sono legate: in tutto al massimo MAX_PARTITA stake
            pref = k.rsplit("|", 3)[0]
            gia = sum(w["stake"] for kk, w in voci.items() if kk != k and kk.rsplit("|", 3)[0] == pref
                      and w["livello"] in GIOCABILI and w["mercato"] not in MERCATI_IN_PROVA)
            if gia + stake > MAX_PARTITA:
                stake = max(0.0, math.floor((MAX_PARTITA - gia) * 4) / 4)   # 0 = oltre il limite: annotata ma non giocata
        dati = {"livello": liv, "book": x["bookmaker"], "quota": x["quota"], "reale": x["reale"],
                "stake": stake, "visto": ora.isoformat(timespec="minutes"), "fonti": x["fonti"], "margine": x["margine"]}
        if v:
            v.update(dati, prima=v.get("prima") or v["livello"])
            v.pop("q_ch", None)      # può essere cambiato il bookmaker: la quota di adesso si riprende qui sotto
            saliti += 1
        else:
            voci[k] = {"campionato": p["campionato"], "casa": p["casa"], "trasferta": p["trasferta"],
                       "inizio": x["inizio"], "mercato": x["mercato"], "linea": x["linea"], "lato": x["lato"],
                       **dati, "esito": None}
            nuovi += 1
        if liv in LIVELLI_NOTIFICA and x["mercato"] not in MERCATI_IN_PROVA:
            NOTIFICHE.append(voci[k])
    prove = reg.setdefault("candidato_1x2", {})
    annota_candidato(prove, segnalazioni, prossime, ora)
    prove_h = reg.setdefault("candidato_hcp", {})
    annota_handicap(prove_h, segnalazioni, prossime, ora)
    # 2) CLV: ultima quota reale di Pinnacle prima della partita (≈ chiusura), confrontata con la quota segnalata
    indice = {"|".join([p["campionato"], p["casa"], p["trasferta"], p["inizio"][:10]]): p for p in prossime}
    in_test = {f"{v['mercato']}|{k}": (k, v) for d in (prove, prove_h) for k, v in d.items()}
    for k, (partita, v) in {**{k: (k.rsplit("|", 3)[0], v) for k, v in voci.items()}, **in_test}.items():
        v["k"] = k
        if v["esito"] is not None or datetime.fromisoformat(v["inizio"].replace("Z", "+00:00")) <= ora:
            continue
        p = indice.get(partita)
        if not p:
            continue
        segna_quota(v, p, ora)
        lati = ((p.get("corner") or {}).get(v["mercato"]) or {}).get(v["linea"]) or {}
        pr = prob_pinnacle(lati) if lati else None
        prob = pr.get(v["lato"]) if pr else None
        pm = (p.get("pin_mu") or {}).get(v["mercato"])
        if prob is None and pm and v["mercato"] in ("corner", "corner_casa", "corner_ospite"):
            po = nb_over(float(v["linea"]), pm[0], pm[1])
            prob = po if v["lato"] == "over" else 1 - po
        elif prob is None and pm:
            prob = prob_modello(v["mercato"], float(v["linea"]), pm[0], pm[2], pm[1], pm[3]).get(v["lato"])
        if prob:
            v["pin_ch"] = round(1 / prob, 3)
            v["clv"] = round(v["quota"] * prob - 1, 4)
            v["pin_ch_ora"] = ora.isoformat(timespec="minutes")
    # 3) risultati: corner finali da ESPN la sera stessa, ricontrollati quando football-data li pubblica (1-4 giorni dopo)
    par = partite.dropna(subset=["corner_c", "corner_t"]).copy()
    par["giorno"] = pd.to_datetime(par["data"]).dt.date
    chiusi = 0
    for v in [*voci.values(), *prove.values(), *prove_h.values()]:
        if v["esito"] is not None and not v.get("provvisorio"):
            continue
        ini = datetime.fromisoformat(v["inizio"].replace("Z", "+00:00"))
        if (ora - ini).total_seconds() < 3 * 3600:
            continue
        g = ini.astimezone(ZoneInfo("Europe/Rome")).date()
        r = par[(par.campionato == v["campionato"]) & (par.casa == v["casa"]) & (par.trasferta == v["trasferta"])
                & (par.giorno >= g - timedelta(days=1)) & (par.giorno <= g + timedelta(days=1))]
        if v.get("provvisorio") and not len(r):
            if (ora - ini).days > 14:
                v.pop("provvisorio")
            continue
        possibili = [(int(r.iloc[0].corner_c), int(r.iloc[0].corner_t))] if len(r) else corner_veloci(v)
        esiti = {esito_reg(v["mercato"], v["lato"], v["linea"], *x) for x in possibili}
        if len(esiti) == 1:            # con la fonte veloce si chiude solo se un corner in meno non cambia il risultato
            e = esiti.pop()
            chiusi += v["esito"] is None
            v["esito"] = "rimborsata" if e is None else "vinta" if e else "persa"
            v["corner"] = list(possibili[0])
            v["profitto"] = 0 if e is None else round(v["stake"] * (v["quota"] - 1), 3) if e else -v["stake"]
            v["provvisorio"] = True
            if len(r):
                v.pop("provvisorio")
        elif (ora - ini).days > 14:
            v["esito"], v["profitto"] = "non trovata", 0
    PROVE[:] = [*prove.values(), *prove_h.values()]
    os.makedirs(os.path.dirname(FILE_REG), exist_ok=True)
    with open(FILE_REG, "w") as f:
        json.dump(reg, f, ensure_ascii=False, indent=0)
    print(f"Registro conteggi: {len(voci)} segnali ({nuovi} nuovi, {saliti} saliti di livello, {chiusi} chiusi ora), "
          f"candidato 1X2: {len(prove)}, handicap: {len(prove_h)}")
    return sorted(voci.values(), key=lambda v: v["inizio"], reverse=True)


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
    prossime, betaland, perse = [], None, []
    if os.path.exists("dati/partite_future.json"):
        with open("dati/partite_future.json") as f:
            pf_dati = json.load(f)
            betaland = pf_dati.get("betaland")
            perse = list(pf_dati.get("perse") or [])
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
    try:
        registro = aggiorna_registro(segnalazioni, prossime, partite, datetime.now(timezone.utc))
    except Exception as e:  # il registro non deve mai bloccare il sito
        print(f"ATTENZIONE registro conteggi non aggiornato: {type(e).__name__}: {e}")
        registro = []
    beta = []
    try:      # cartellini: giocate vere con ¼ di stake (vedi cartellini.py)
        import cartellini
        cart = cartellini.aggiorna(prossime, partite, datetime.now(timezone.utc))
        NOTIFICHE.extend(cartellini.NUOVE)
        PROVE.extend(cartellini.PROVE_1X2)
        beta = list(cartellini.PROVE_BETALAND)
    except Exception as e:
        print(f"ATTENZIONE cartellini non aggiornati: {type(e).__name__}: {e}")
        cart = []
    try:      # doppie: i segnali da giocare combinati a due a due 
        doppie = aggiorna_doppie(prossime, datetime.now(timezone.utc))
    except Exception as e:
        print(f"ATTENZIONE doppie non aggiornate: {type(e).__name__}: {e}")
        doppie = []
    try:
        invia_notifiche(registro, prossime)
        invia_doppie(prossime)
    except Exception as e:
        print(f"ATTENZIONE notifiche: {type(e).__name__}: {e}")
    dati = {"bc": list(map(float, bc)), "bt": list(map(float, bt)), "campionati": campionati,
            "segnalazioni": segnalazioni, "betaland": betaland, "perse": perse, "registro": registro, "cartellini": cart, "cart_betaland": beta, "prove": PROVE, "doppie": doppie, "doppie_test": DOPPIE_TEST,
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
