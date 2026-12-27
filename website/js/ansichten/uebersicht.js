/** Übersicht: Wochenstand, nächste Einheiten, Umfang und Erholung. */

import { filtere, montagVon, summe, wochenumfaenge, zeitraumBeginn } from "../auswertung.js";
import { liniendiagramm, saeulendiagramm } from "../diagramme.js";
import { abschnitt, html, kennzahlen, svg } from "../elemente.js";
import { distanz, zahl } from "../format.js";
import { einheitenliste } from "./plan.js";

const ANZAHL_NAECHSTE_EINHEITEN = 3;

const ERHOLUNGSTEXTE = {
  gut: { titel: "Gut erholt", text: "HFV, Ruhepuls und Schlaf sind unauffällig. Das Training kann wie geplant laufen." },
  mittel: { titel: "Teilweise erholt", text: "Trainiere nach Gefühl und kürze, wenn es schwerfällt." },
  niedrig: { titel: "Wenig erholt", text: "Harte Einheiten von heute sind im Plan durch lockere ersetzt." },
  unbekannt: { titel: "Keine Angabe", text: "Für heute und gestern liegen noch keine Werte vor." },
};
const ERHOLUNGSZEICHEN = {
  gut: { farbe: "#0aac23", pfad: "M12 23l7 7 14-15" },
  mittel: { farbe: "#b87700", pfad: "M12 22h20" },
  niedrig: { farbe: "#dc3c3d", pfad: "M22 11v14M22 32v.5" },
  unbekannt: { farbe: "#7b878d", pfad: "M12 22h20" },
};

/** Eine Bahn zeigt, wie viel vom Wochenziel geschafft ist. */
function bahn(daten, sport) {
  const planwoche = daten.plan.wochen[0];
  const zielMeter = planwoche[`${sport}_m`];
  const einheiten = filtere(daten.aktivitaeten, sport, montagVon(daten.heute));
  const geschafft = summe(einheiten, "distanz_m");
  const offen = planwoche.einheiten.filter((e) => e.sport === sport && e.status === "geplant").length;
  const prozent = zielMeter ? Math.min(100, (geschafft / zielMeter) * 100) : 0;
  const istLauf = sport === "laufen";
  const offenText = offen === 0 ? "Keine Einheit mehr offen." : `Noch ${offen} ${offen === 1 ? "Einheit" : "Einheiten"} offen.`;

  return html("section", { class: `bahn ${sport}` },
    html("div", { class: "bahn-stand", style: `width:${prozent}%` }),
    html("div", { class: "rahmen bahn-inhalt" },
      html("p", { class: "bahn-zahl" }, istLauf ? zahl(geschafft / 1000, 1) : zahl(geschafft), html("small", null, istLauf ? " km" : " m")),
      html("p", { class: "bahn-text" }, `diese Woche ${istLauf ? "gelaufen" : "geschwommen"}, geplant sind ${distanz(zielMeter, sport)}. ${offenText}`)));
}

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
    html("div", null, html("h3", null, titel), html("p", null, text),
      erholung.gruende.length ? html("ul", { class: "hinweisliste" }, erholung.gruende.map((g) => html("li", null, g))) : null));
}

export function uebersicht(daten, wochen, zeitraumwahl) {
  const naechste = daten.plan.wochen.flatMap((w) => w.einheiten)
    .filter((e) => e.status === "geplant").slice(0, ANZAHL_NAECHSTE_EINHEITEN);
  const zeigtGesundheit = daten.erholung.stufe !== "verborgen";
  const beginn = zeitraumBeginn(daten.heute, wochen);
  const gesundheit = daten.gesundheit.filter((tag) => tag.datum >= beginn);
  const reihe = (feld) => gesundheit.filter((tag) => tag[feld] != null)
    .map((tag) => ({ datum: tag.datum, wert: tag[feld] }));
  const umfang = (sport, titel) => saeulendiagramm({
    titel,
    untertitel: "je Woche, die letzte Säule ist die laufende Woche",
    punkte: wochenumfaenge(daten.aktivitaeten, sport, daten.heute, wochen)
      .map((w) => ({ ...w, wert: sport === "laufen" ? w.distanz_m / 1000 : w.distanz_m })),
    farbe: `var(--${sport})`,
    format: (wert) => (sport === "laufen" ? `${zahl(wert, 1)} km` : `${zahl(wert)} m`),
    achsenformat: (wert) => zahl(wert),
  });

  return [
    bahn(daten, "laufen"),
    bahn(daten, "schwimmen"),
    html("section", { class: "abschnitt" }, html("div", { class: "rahmen zwei" },
      html("div", null, html("h2", null, "Als Nächstes"), einheitenliste(naechste, daten.heute)),
      zeigtGesundheit ? html("div", null, html("h2", { style: "margin-bottom:18px" }, "Erholung heute"), erholungsblock(daten.erholung),
        html("div", { class: "messwerte" }, messwerte(daten.gesundheit))) : null)),
    abschnitt({ titel: "Umfang", rechts: zeitraumwahl, getoent: true },
      html("div", { class: "zwei" }, umfang("laufen", "Laufen in km"), umfang("schwimmen", "Schwimmen in m"))),
    zeigtGesundheit ? abschnitt({ titel: "Erholung im Verlauf" }, html("div", { class: "zwei" },
      liniendiagramm({
        titel: "HFV in ms", untertitel: "nächtlicher Mittelwert, hinterlegt ist dein Normalbereich", spaltentitel: "HFV",
        punkte: gesundheit.filter((t) => t.hfv != null).map((t) => ({ datum: t.datum, wert: t.hfv, unten: t.hfv_unten, oben: t.hfv_oben })),
        farbe: "var(--schwimmen)", format: (w) => zahl(w),
      }),
      liniendiagramm({
        titel: "Ruhepuls", untertitel: "Schläge pro Minute", spaltentitel: "Ruhepuls",
        punkte: reihe("ruhepuls"), farbe: "var(--laufen)", format: (w) => zahl(w),
      }))) : null,
  ];
}
