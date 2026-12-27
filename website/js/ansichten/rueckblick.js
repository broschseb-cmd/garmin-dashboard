/** Rückblick auf die letzten 30 Tage eines Tageswerts; ein Klick auf einen Tag öffnet die Tagesansicht. */

import { plusTage } from "../auswertung.js";
import { saeulendiagramm } from "../diagramme.js";
import { html, kennzahlen } from "../elemente.js";
import { zeigeFenster } from "../fenster.js";
import { tagUndDatum, zahl } from "../format.js";
import { zeigeTag } from "./tagesansicht.js";

const TAGE = 30;

/**
 * Öffnet den Rückblick.
 * messwert: { name, untertitel, einheit, farbe, lies(tag), ziel(tag) }; ziel ist optional.
 */
export function zeigeRueckblick(daten, messwert) {
  const beginn = plusTage(daten.heute, -(TAGE - 1));
  const punkte = daten.gesundheit.filter((tag) => tag.datum >= beginn && messwert.lies(tag) != null)
    .map((tag) => ({ datum: tag.datum, wert: messwert.lies(tag), ziel: messwert.ziel?.(tag) }));
  const format = (wert) => `${zahl(wert)}${messwert.einheit ? ` ${messwert.einheit}` : ""}`;
  const oeffneTag = (punkt) => zeigeTag(daten, punkt.datum, () => zeigeRueckblick(daten, messwert));

  zeigeFenster(
    {
      titel: messwert.name,
      untertitel: `Letzte ${TAGE} Tage${punkte.length < TAGE ? `, bisher ${punkte.length} mit Werten` : ""}`,
    },
    zusammenfassung(punkte, daten.heute, messwert.einheit),
    saeulendiagramm({
      titel: "Verlauf", untertitel: messwert.untertitel, spaltentitel: messwert.name, punkte, farbe: messwert.farbe,
      format, achsenformat: (wert) => zahl(wert), beiKlick: oeffneTag, mitTabelle: false,
    }),
    tagesliste(punkte, daten.heute, format, messwert.farbe, oeffneTag),
  );
}

/** Alle Tage als Liste, auch am Handy gut zu treffen; neueste zuerst. */
function tagesliste(punkte, heute, format, farbe, oeffneTag) {
  const groesster = Math.max(...punkte.map((p) => p.wert), 1);
  return html("ul", { class: "tagesliste" }, punkte.toReversed().map((punkt) => html("li", null,
    html("button", { type: "button", onclick: () => oeffneTag(punkt) },
      html("span", null, punkt.datum === heute ? "Heute" : tagUndDatum(punkt.datum)),
      html("span", { class: "tagesbalken", "aria-hidden": "true" },
        html("span", { style: `width:${Math.round((punkt.wert / groesster) * 100)}%;background:${farbe}` })),
      html("strong", null, format(punkt.wert)),
      html("span", { class: "leise", "aria-hidden": "true" }, "›")))));
}

/** Der heutige Tag läuft noch und würde Durchschnitt und Tiefstwert verfälschen. */
function zusammenfassung(punkte, heute, einheit) {
  const abgeschlossene = punkte.filter((p) => p.datum < heute);
  if (!abgeschlossene.length) return null;
  const nachWert = abgeschlossene.toSorted((a, b) => a.wert - b.wert);
  const [niedrigster, hoechster] = [nachWert[0], nachWert.at(-1)];
  const mitZiel = abgeschlossene.filter((p) => p.ziel);
  const durchschnitt = abgeschlossene.reduce((s, p) => s + p.wert, 0) / abgeschlossene.length;
  return kennzahlen([
    { name: "Durchschnitt", wert: zahl(durchschnitt), einheit, vergleich: "ohne heute" },
    { name: "Höchster Tag", wert: zahl(hoechster.wert), einheit, vergleich: tagUndDatum(hoechster.datum) },
    { name: "Niedrigster Tag", wert: zahl(niedrigster.wert), einheit, vergleich: tagUndDatum(niedrigster.datum) },
    mitZiel.length ? {
      name: "Ziel erreicht", wert: String(mitZiel.filter((p) => p.wert >= p.ziel).length),
      vergleich: `von ${mitZiel.length} ${mitZiel.length === 1 ? "Tag" : "Tagen"}`,
    } : null,
  ].filter(Boolean));
}
