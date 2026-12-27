/** Übersicht: Wochenstand, Erholung, heutige Werte, letzte und nächste Einheiten, Umfang. */

import { wochenumfaenge } from "../auswertung.js";
import { saeulendiagramm } from "../diagramme.js";
import { abschnitt, html, karte, kennzahlen, svg } from "../elemente.js";
import { dauer, tagUndDatum, tempo, zahl } from "../format.js";
import { adresseVon, mengeVon } from "./einheiten.js";
import { einheitenliste } from "./plan.js";
import { wochenkarte } from "./stadion.js";
import { tageskarten } from "./tageskarten.js";

const ANZAHL_NAECHSTE_EINHEITEN = 3;

const ERHOLUNGSTEXTE = {
  gut: { titel: "Gut erholt", text: "Deine Werte sind unauffällig. Das Training kann wie geplant laufen." },
  mittel: { titel: "Teilweise erholt", text: "Trainiere nach Gefühl und kürze, wenn es schwerfällt." },
  niedrig: { titel: "Wenig erholt", text: "Harte Einheiten von heute sind im Plan durch lockere ersetzt." },
  vorlaeufig: { titel: "Noch offen", text: "Für eine Einschätzung braucht es etwa eine Woche mit Messwerten." },
  unbekannt: { titel: "Keine Angabe", text: "Für heute und gestern liegen noch keine Werte vor." },
};
const ERHOLUNGSZEICHEN = {
  gut: { farbe: "#18883a", pfad: "M12 23l7 7 14-15" },
  mittel: { farbe: "#b87700", pfad: "M12 22h20" },
  niedrig: { farbe: "#dc3c3d", pfad: "M22 11v14M22 32v.5" },
  vorlaeufig: { farbe: "#6d797f", pfad: "M12 22h20" },
  unbekannt: { farbe: "#6d797f", pfad: "M12 22h20" },
};

/** Neueste Messwerte unter der Einschätzung; fehlende Werte entfallen. */
function messwerte(gesundheit) {
  const neuester = (feld) => gesundheit.findLast((tag) => tag[feld] != null)?.[feld];
  return kennzahlen([
    { name: "HFV", zahlenwert: neuester("hfv"), stellen: 0, einheit: "ms" },
    { name: "Ruhepuls", zahlenwert: neuester("ruhepuls"), stellen: 0 },
    { name: "Schlaf", zahlenwert: neuester("schlaf_h"), stellen: 1, einheit: "h" },
    { name: "Schlafwert", zahlenwert: neuester("schlafwert"), stellen: 0, einheit: "/ 100" },
  ].filter((e) => e.zahlenwert != null).map((e) => ({ ...e, wert: zahl(e.zahlenwert, e.stellen) })));
}

function erholungsblock(erholung) {
  const { titel, text } = ERHOLUNGSTEXTE[erholung.stufe];
  const { farbe, pfad } = ERHOLUNGSZEICHEN[erholung.stufe];
  return html("div", { class: "erholung" },
    svg("svg", { viewBox: "0 0 44 44", "aria-hidden": "true" },
      svg("circle", { cx: 22, cy: 22, r: 22, fill: farbe }),
      svg("path", { d: pfad, fill: "none", stroke: "#fff", "stroke-width": 4, "stroke-linecap": "round", "stroke-linejoin": "round" })),
    html("div", null, html("strong", null, titel), html("p", null, text),
      erholung.gruende.length ? html("ul", { class: "hinweisliste" }, erholung.gruende.map((g) => html("li", null, g))) : null));
}

/** Neueste Einheit als farbige Karte; ein Klick öffnet alle Einzelheiten. */
function letzteEinheit(aktivitaet) {
  const [menge, einheit] = mengeVon(aktivitaet).split(" ");
  return html("a", { class: `karte breite-5 letzte ${aktivitaet.sport}`, href: adresseVon(aktivitaet) },
    html("div", null, html("h3", null, `Letzte Einheit: ${aktivitaet.art}`),
      html("p", null, [tagUndDatum(aktivitaet.datum), aktivitaet.beginn && `${aktivitaet.beginn} Uhr`, aktivitaet.ort].filter(Boolean).join(", "))),
    html("p", { class: "distanz" }, menge, html("small", null, ` ${einheit}`)),
    kennzahlen([
      { name: "Dauer", wert: dauer(aktivitaet.dauer_s) },
      aktivitaet.tempo_s ? { name: "Tempo", wert: tempo(aktivitaet.tempo_s), einheit: aktivitaet.sport === "schwimmen" ? "min/100 m" : "min/km" } : null,
      aktivitaet.puls ? { name: "Puls im Schnitt", wert: zahl(aktivitaet.puls), einheit: "bpm" } : null,
      aktivitaet.kalorien ? { name: "Kalorien", wert: zahl(aktivitaet.kalorien), einheit: "kcal" } : null,
    ].filter(Boolean)));
}

export function uebersicht(daten, wochen, zeitraumwahl) {
  const naechste = daten.plan.wochen.flatMap((w) => w.einheiten)
    .filter((e) => e.status === "geplant").slice(0, ANZAHL_NAECHSTE_EINHEITEN);
  const zeigtGesundheit = daten.erholung.stufe !== "verborgen";
  const letzte = daten.aktivitaeten.at(-1);
  const umfang = (sport, titel, leertext) => saeulendiagramm({
    titel, leertext,
    untertitel: "je Woche, die letzte Säule ist die laufende Woche",
    punkte: wochenumfaenge(daten.aktivitaeten, sport, daten.heute, wochen)
      .map((w) => ({ ...w, wert: sport === "laufen" ? w.distanz_m / 1000 : w.distanz_m })),
    farbe: `var(--${sport})`,
    format: (wert) => (sport === "laufen" ? `${zahl(wert, 1)} km` : `${zahl(wert)} m`),
    achsenformat: (wert) => zahl(wert),
  });

  return [
    abschnitt({ titel: "Diese Woche" },
      html("div", { class: "raster-karten" },
        wochenkarte(daten),
        zeigtGesundheit ? html("div", { class: "karte breite-4 erholungskarte" },
          html("div", null, html("h3", null, "Erholung heute"), erholungsblock(daten.erholung)),
          messwerte(daten.gesundheit)) : null),
      zeigtGesundheit ? tageskarten(daten) : null),
    abschnitt({ titel: "Training" }, html("div", { class: "raster-karten" },
      letzte ? letzteEinheit(letzte) : null,
      karte(letzte ? 7 : 12, html("h3", null, "Als Nächstes"), einheitenliste(naechste, daten.heute)))),
    abschnitt({ titel: "Umfang", rechts: zeitraumwahl }, html("div", { class: "raster-karten" },
      karte(6, umfang("laufen", "Laufen in km", "In diesem Zeitraum gibt es keine Läufe.")),
      karte(6, umfang("schwimmen", "Schwimmen in m", "In diesem Zeitraum gibt es keine Schwimmeinheiten.")))),
  ];
}
