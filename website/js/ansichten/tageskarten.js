/** Kleine Karten mit den Werten des heutigen Tages; ein Klick öffnet den Rückblick. */

import { montagVon } from "../auswertung.js";
import { html } from "../elemente.js";
import { zahl } from "../format.js";
import { zeigeRueckblick } from "./rueckblick.js";

/** Garmin zählt intensive Minuten doppelt. */
const intensitaet = (tag) => (tag.intensiv_moderat == null ? null : tag.intensiv_moderat + 2 * (tag.intensiv_hoch ?? 0));

/** Was der Rückblick je Karte zeigt. */
const RUECKBLICKE = {
  Schritte: { untertitel: "Schritte je Tag", farbe: "var(--koerper)", lies: (tag) => tag.schritte, ziel: (tag) => tag.schrittziel },
  "Body Battery": { untertitel: "Höchststand je Tag, 100 ist voll", farbe: "var(--koerper)", lies: (tag) => tag.energie_max },
  Stress: { untertitel: "Mittel des Tages, 0 bis 100", farbe: "var(--andere)", lies: (tag) => (tag.stress > 0 ? tag.stress : null) },
  Kalorien: { untertitel: "Gesamtverbrauch je Tag", einheit: "kcal", farbe: "var(--andere)", lies: (tag) => tag.kalorien },
  Intensitätsminuten: { untertitel: "Minuten je Tag, intensive zählen doppelt", farbe: "var(--laufen)", lies: intensitaet },
  Etagen: { untertitel: "Etagen je Tag", farbe: "var(--schwimmen)", lies: (tag) => tag.etagen },
};

function tageskarte(daten, { name, wert, einheit, zusatz, anteil }) {
  const oeffne = () => zeigeRueckblick(daten, { name, ...RUECKBLICKE[name] });
  return html("button", { type: "button", class: "tageskarte", title: "Letzte 30 Tage zeigen", "aria-haspopup": "dialog", onclick: oeffne },
    html("span", { class: "name" }, name),
    html("span", { class: "wert" }, zahl(wert), einheit ? html("small", null, ` ${einheit}`) : null),
    zusatz ? html("span", { class: "zusatz" }, zusatz) : null,
    anteil === undefined ? null
      : html("span", { class: "fortschritt", "aria-hidden": "true" }, html("span", { style: `width:${Math.min(100, Math.round(anteil * 100))}%` })));
}

/** Fehlende Werte entfallen, damit keine leeren Karten erscheinen. */
export function tageskarten(daten) {
  const heute = daten.gesundheit.find((tag) => tag.datum === daten.heute) ?? {};
  const woche = daten.gesundheit.filter((tag) => tag.datum >= montagVon(daten.heute));
  const intensiv = woche.reduce((s, tag) => s + (intensitaet(tag) ?? 0), 0);
  const karten = [
    { name: "Schritte", wert: heute.schritte, zusatz: heute.schrittziel ? `Ziel ${zahl(heute.schrittziel)}` : null, anteil: heute.schrittziel ? heute.schritte / heute.schrittziel : undefined },
    { name: "Body Battery", wert: heute.energie, einheit: "/ 100", zusatz: `heute höchstens ${zahl(heute.energie_max)}`, anteil: heute.energie / 100 },
    { name: "Stress", wert: heute.stress > 0 ? heute.stress : null, zusatz: `höchstens ${zahl(heute.stress_max)}` },
    { name: "Kalorien", wert: heute.kalorien, einheit: "kcal", zusatz: `${zahl(heute.kalorien_aktiv)} durch Aktivität` },
    { name: "Intensitätsminuten", wert: intensiv || heute.intensiv_ziel ? intensiv : null, zusatz: heute.intensiv_ziel ? `diese Woche, Ziel ${zahl(heute.intensiv_ziel)}` : "diese Woche", anteil: heute.intensiv_ziel ? intensiv / heute.intensiv_ziel : undefined },
    { name: "Etagen", wert: heute.etagen },
  ].filter((k) => k.wert !== null && k.wert !== undefined);
  return karten.length ? html("div", { class: "tageskarten" }, karten.map((karte) => tageskarte(daten, karte))) : null;
}
