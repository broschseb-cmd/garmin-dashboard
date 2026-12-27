/** Kleine Karten mit den Werten des heutigen Tages. */

import { montagVon, summe } from "../auswertung.js";
import { html } from "../elemente.js";
import { zahl } from "../format.js";

function tageskarte({ name, wert, einheit, zusatz, anteil }) {
  return html("div", { class: "tageskarte" },
    html("span", { class: "name" }, name),
    html("span", { class: "wert" }, zahl(wert), einheit ? html("small", null, ` ${einheit}`) : null),
    zusatz ? html("span", { class: "zusatz" }, zusatz) : null,
    anteil === undefined ? null
      : html("div", { class: "fortschritt", "aria-hidden": "true" }, html("span", { style: `width:${Math.min(100, Math.round(anteil * 100))}%` })));
}

/** Fehlende Werte entfallen, damit keine leeren Karten erscheinen. */
export function tageskarten(daten) {
  const heute = daten.gesundheit.find((tag) => tag.datum === daten.heute) ?? {};
  const woche = daten.gesundheit.filter((tag) => tag.datum >= montagVon(daten.heute));
  // Garmin zählt intensive Minuten doppelt
  const intensiv = summe(woche, "intensiv_moderat") + 2 * summe(woche, "intensiv_hoch");
  const karten = [
    { name: "Schritte", wert: heute.schritte, zusatz: heute.schrittziel ? `Ziel ${zahl(heute.schrittziel)}` : null, anteil: heute.schrittziel ? heute.schritte / heute.schrittziel : undefined },
    { name: "Body Battery", wert: heute.energie, einheit: "/ 100", zusatz: `heute höchstens ${zahl(heute.energie_max)}`, anteil: heute.energie / 100 },
    { name: "Stress", wert: heute.stress > 0 ? heute.stress : null, zusatz: `höchstens ${zahl(heute.stress_max)}` },
    { name: "Kalorien", wert: heute.kalorien, einheit: "kcal", zusatz: `${zahl(heute.kalorien_aktiv)} durch Aktivität` },
    { name: "Intensitätsminuten", wert: intensiv || heute.intensiv_ziel ? intensiv : null, zusatz: heute.intensiv_ziel ? `diese Woche, Ziel ${zahl(heute.intensiv_ziel)}` : "diese Woche", anteil: heute.intensiv_ziel ? intensiv / heute.intensiv_ziel : undefined },
    { name: "Etagen", wert: heute.etagen },
  ].filter((k) => k.wert !== null && k.wert !== undefined);
  return karten.length ? html("div", { class: "tageskarten" }, karten.map(tageskarte)) : null;
}
