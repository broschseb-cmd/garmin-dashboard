/** Alles zu einem einzelnen Tag: Einheiten, Verlauf von Puls und Body Battery, alle Werte. */

import { html, kennzahlen } from "../elemente.js";
import { zeigeFenster } from "../fenster.js";
import { stundenUndMinuten, tagUndDatum, zahl } from "../format.js";
import { adresseVon, mengeVon } from "./einheiten.js";
import { verlaufsdiagramm } from "./verlauf.js";

function tageswerte(tag) {
  return kennzahlen([
    { name: "Schritte", roh: tag.schritte, vergleich: tag.schrittziel ? `Ziel ${zahl(tag.schrittziel)}` : null },
    { name: "Strecke zu Fuß", roh: tag.tagesstrecke_m, wert: zahl(tag.tagesstrecke_m / 1000, 1), einheit: "km" },
    { name: "Etagen", roh: tag.etagen },
    { name: "Kalorien", roh: tag.kalorien, einheit: "kcal", vergleich: `${zahl(tag.kalorien_aktiv)} durch Aktivität` },
    { name: "Body Battery", roh: tag.energie_max, vergleich: `niedrigster Stand ${zahl(tag.energie_min)}` },
    { name: "Stress", roh: tag.stress > 0 ? tag.stress : null, vergleich: `höchstens ${zahl(tag.stress_max)}` },
    { name: "Intensive Minuten", roh: tag.intensiv_hoch, vergleich: `${zahl(tag.intensiv_moderat)} moderate` },
    { name: "Ruhepuls", roh: tag.ruhepuls, einheit: "bpm", vergleich: tag.puls_max ? `höchstens ${zahl(tag.puls_max)}` : null },
    { name: "HFV", roh: tag.hfv, einheit: "ms" },
    { name: "Schlaf", roh: tag.schlaf_h, wert: stundenUndMinuten(tag.schlaf_h * 3600), vergleich: tag.eingeschlafen ? `${tag.eingeschlafen} bis ${tag.aufgewacht}` : null },
    { name: "Schlafwert", roh: tag.schlafwert, einheit: "/ 100" },
    { name: "Atmung", roh: tag.atmung, einheit: "/min" },
    { name: "Gewicht", roh: tag.gewicht_kg, wert: zahl(tag.gewicht_kg, 1), einheit: "kg" },
    { name: "Blutsauerstoff", roh: tag.sauerstoff, einheit: "%" },
    { name: "VO₂max", roh: tag.vo2max, wert: zahl(tag.vo2max, 1) },
  ].filter((e) => e.roh != null).map((e) => ({ ...e, wert: e.wert ?? zahl(e.roh) })));
}

function einheitenDesTages(aktivitaeten) {
  return html("ul", { class: "tagesliste" }, aktivitaeten.map((a) => html("li", null,
    html("a", { href: adresseVon(a) },
      html("span", null, a.beginn ?? ""),
      html("span", { class: "titel" }, html("span", { class: `sportpunkt ${a.sport}` }), a.art),
      html("strong", null, mengeVon(a)),
      html("span", { class: "leise", "aria-hidden": "true" }, "›")))));
}

/** zurueck führt zum Rückblick, aus dem der Tag geöffnet wurde. */
export function zeigeTag(daten, datum, zurueck) {
  const position = daten.gesundheit.findIndex((tag) => tag.datum === datum);
  const tag = daten.gesundheit[position];
  const aktivitaeten = daten.aktivitaeten.filter((a) => a.datum === datum);
  const verlauf = daten.verlaeufe?.[datum];
  const blaettern = (nachbar, text) => html("button", {
    type: "button", class: "blaettern", disabled: !nachbar, onclick: () => zeigeTag(daten, nachbar.datum, zurueck),
  }, text);

  zeigeFenster(
    { titel: tagUndDatum(datum), untertitel: datum === daten.heute ? "Heute, der Tag läuft noch" : "Alle Werte dieses Tages", zurueck },
    html("div", { class: "blaetterleiste" },
      blaettern(position > 0 ? daten.gesundheit[position - 1] : null, "← Tag davor"),
      blaettern(daten.gesundheit[position + 1], "Tag danach →")),
    aktivitaeten.length ? einheitenDesTages(aktivitaeten) : null,
    tageswerte(tag),
    verlauf?.puls?.length > 1 ? verlaufsdiagramm("puls", verlauf.puls) : null,
    verlauf?.energie?.length > 1 ? verlaufsdiagramm("energie", verlauf.energie) : null,
  );
}
