/** Trainingsplan: vier Wochen mit allen Einheiten und Tempobereichen. */

import { plusTage } from "../auswertung.js";
import { abschnitt, html, kennzahlen } from "../elemente.js";
import { distanz, kurzdatum, tagUndDatum, tempo } from "../format.js";

const SPORTNAMEN = { laufen: "Laufen", schwimmen: "Schwimmen" };

function statustext(einheit) {
  if (einheit.status === "erledigt") return `Erledigt: ${distanz(einheit.absolviert_m, einheit.sport)}`;
  return einheit.status === "ausgelassen" ? "Ausgelassen" : null;
}

/** Liste von Einheiten; auch die Übersicht nutzt sie. */
export function einheitenliste(einheiten, heute) {
  if (!einheiten.length) return html("p", { class: "leise", style: "padding-block:14px" }, "Keine Einheiten geplant.");
  return html("ul", { class: "einheiten" }, einheiten.map((einheit) => {
    const status = statustext(einheit);
    return html("li", { class: `einheit ${einheit.status} ${einheit.datum === heute ? "heute" : ""}`.trim() },
      html("span", { class: "tag" }, einheit.datum === heute ? "Heute" : tagUndDatum(einheit.datum)),
      html("span", { class: "titel" },
        html("span", { class: `sportpunkt ${einheit.sport}`, role: "img", "aria-label": SPORTNAMEN[einheit.sport] }),
        einheit.titel),
      html("span", { class: "umfang" }, distanz(einheit.distanz_m, einheit.sport)),
      // Vergangene Einheiten zeigen das Ergebnis, kommende den Ablauf
      status
        ? html("span", { class: "tempo" }, status)
        : [
          html("span", { class: "ablauf" }, einheit.ablauf),
          einheit.tempo ? html("span", { class: "tempo" }, `Tempo ${einheit.tempo}`) : null,
          einheit.hinweis ? html("span", { class: "ablauf" }, einheit.hinweis) : null,
        ]);
  }));
}

function wochenblock(woche, heute) {
  return html("section", { class: "karte breite-6 woche" },
    html("header", null,
      html("h3", null, `${kurzdatum(woche.montag)} bis ${kurzdatum(plusTage(woche.montag, 6))}`),
      html("p", { class: "leise" },
        `${woche.bezeichnung}: ${distanz(woche.laufen_m, "laufen")} laufen, ${distanz(woche.schwimmen_m, "schwimmen")} schwimmen`)),
    einheitenliste(woche.einheiten, heute));
}

export function plan(daten) {
  const { wochen, tempi, ziel } = daten.plan;
  const bereich = (werte) => (werte ? `${tempo(werte[0])}–${tempo(werte[1])}` : "–");
  const untertitel = ziel
    ? `Ausgerichtet auf ${ziel.name} am ${kurzdatum(ziel.datum)}`
    : "Noch ohne Wettkampfziel: drei Wochen Aufbau, dann eine Woche Entlastung.";
  return [
    abschnitt({ titel: "Trainingsplan", untertitel },
      html("div", { class: "raster-karten" }, wochen.map((woche) => wochenblock(woche, daten.heute)))),
    abschnitt({ titel: "Deine Tempobereiche", untertitel: "Geschätzt aus deinen Einheiten der letzten 90 Tage" },
      html("div", { class: "karte" }, tempi.laufen_locker || tempi.schwimmen_locker ? kennzahlen([
        { name: "Laufen locker", wert: bereich(tempi.laufen_locker), vergleich: "min/km" },
        { name: "Laufen Tempo", wert: bereich(tempi.laufen_tempo), vergleich: "min/km" },
        { name: "Laufen Intervalle", wert: bereich(tempi.laufen_intervall), vergleich: "min/km" },
        { name: "Schwimmen locker", wert: bereich(tempi.schwimmen_locker), vergleich: "min/100 m" },
        { name: "Schwimmen Intervalle", wert: bereich(tempi.schwimmen_intervall), vergleich: "min/100 m" },
      ]) : html("p", null, "Für eine Schätzung fehlen noch Einheiten. Bis dahin gilt: nach Gefühl trainieren.")),
      html("p", { class: "leise", style: "margin-top:28px;max-width:70ch" },
        "Der Plan ersetzt keine ärztliche oder sportmedizinische Beratung. Bei Schmerzen oder Krankheit bitte pausieren.")),
  ];
}
