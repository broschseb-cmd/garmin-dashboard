/** Detailansicht für Laufen oder Schwimmen. */

import {
  filtere, mittelwert, mittleresTempo, plusTage, summe, vergleichMitVorher, zeitraumBeginn,
} from "../auswertung.js";
import { liniendiagramm, zonendiagramm } from "../diagramme.js";
import { abschnitt, html, karte, kennzahlen, tabelle } from "../elemente.js";
import { dauer, distanz, tagUndDatum, tempo, zahl } from "../format.js";

const MAX_TABELLENZEILEN = 10;

/** Kennzahlen, die nur beim Laufen oder nur beim Schwimmen sinnvoll sind. */
function besondereKennzahl(daten, sport, einheiten) {
  if (sport === "schwimmen") {
    const swolf = mittelwert(einheiten, "swolf");
    return swolf ? { name: "Ø SWOLF", wert: zahl(swolf), vergleich: "Züge plus Sekunden je Bahn" } : null;
  }
  const letzter = daten.gesundheit.findLast((tag) => tag.vo2max != null);
  return letzter ? { name: "VO₂max", wert: zahl(letzter.vo2max, 1), vergleich: "laut Garmin" } : null;
}

function zweitesDiagramm(daten, sport, einheiten, beginn) {
  if (sport === "laufen") {
    return liniendiagramm({
      titel: "VO₂max", untertitel: "Garmins Schätzung deiner Ausdauer", spaltentitel: "VO₂max",
      punkte: daten.gesundheit.filter((t) => t.vo2max != null && t.datum >= beginn).map((t) => ({ datum: t.datum, wert: t.vo2max })),
      farbe: "var(--laufen)", format: (w) => zahl(w, 1),
    });
  }
  return liniendiagramm({
    titel: "SWOLF", untertitel: "Züge plus Sekunden je Bahn, weniger ist effizienter", spaltentitel: "SWOLF",
    punkte: einheiten.filter((a) => a.swolf != null).map((a) => ({ datum: a.datum, wert: a.swolf })),
    farbe: "var(--schwimmen)", format: (w) => zahl(w),
  });
}

export function sportart(daten, sport, wochen, zeitraumwahl) {
  const istLauf = sport === "laufen";
  const beginn = zeitraumBeginn(daten.heute, wochen);
  const einheiten = filtere(daten.aktivitaeten, sport, beginn);
  // Gleich langer Vergleichszeitraum, nur wenn die Daten weit genug zurückreichen
  const tageImZeitraum = Math.round((new Date(daten.heute) - new Date(beginn)) / 86_400_000) + 1;
  const vorherBeginn = plusTage(beginn, -tageImZeitraum);
  const reichtZurueck = daten.aktivitaeten[0]?.datum <= vorherBeginn;
  const vorher = reichtZurueck ? filtere(daten.aktivitaeten, sport, vorherBeginn, beginn) : [];
  const gesamt = summe(einheiten, "distanz_m");
  const tempoEinheit = istLauf ? "min/km" : "min/100 m";
  const laengste = Math.max(0, ...einheiten.map((a) => a.distanz_m));

  const spalten = [
    { titel: "Datum", wert: (a) => (a.beginn ? `${tagUndDatum(a.datum)} ${a.beginn}` : tagUndDatum(a.datum)) },
    { titel: "Art", wert: (a) => a.art },
    { titel: "Distanz", wert: (a) => distanz(a.distanz_m, sport), istZahl: true },
    { titel: "Dauer", wert: (a) => dauer(a.dauer_s), istZahl: true },
    { titel: tempoEinheit, wert: (a) => tempo(a.tempo_s), istZahl: true },
    { titel: "Ø Puls", wert: (a) => zahl(a.puls), istZahl: true },
    istLauf
      ? { titel: "Höhenmeter", wert: (a) => zahl(a.hoehenmeter), istZahl: true }
      : { titel: "SWOLF", wert: (a) => zahl(a.swolf), istZahl: true },
  ];

  return [
    abschnitt({ titel: istLauf ? "Laufen" : "Schwimmen", rechts: zeitraumwahl },
      kennzahlen([
        { name: "Distanz", ...zahlMitEinheit(gesamt, sport), vergleich: vergleichMitVorher(gesamt, summe(vorher, "distanz_m")) },
        { name: "Einheiten", wert: String(einheiten.length), vergleich: `${dauer(summe(einheiten, "dauer_s"))} insgesamt` },
        { name: "Ø Tempo", wert: tempo(mittleresTempo(einheiten)), einheit: tempoEinheit },
        { name: istLauf ? "Längster Lauf" : "Längste Einheit", ...zahlMitEinheit(laengste, sport) },
        besondereKennzahl(daten, sport, einheiten),
      ].filter(Boolean), `karten ${sport}`)),
    abschnitt({ titel: "Entwicklung" }, html("div", { class: "raster-karten" },
      karte(7, liniendiagramm({
        titel: `Tempo in ${tempoEinheit}`, untertitel: "je Einheit, schneller steht oben", spaltentitel: "Tempo",
        punkte: einheiten.map((a) => ({ datum: a.datum, wert: a.tempo_s })),
        farbe: `var(--${sport})`, format: tempo, istTempo: true,
      })),
      karte(5, zweitesDiagramm(daten, sport, einheiten, beginn)))),
    abschnitt({ titel: "Intensität und Einheiten" }, html("div", { class: "raster-karten" },
      karte(5, zonendiagramm(einheiten, istLauf ? daten.pulszonen : null)),
      karte(7,
        html("h3", null, einheiten.length > MAX_TABELLENZEILEN ? `Letzte ${MAX_TABELLENZEILEN} Einheiten` : "Alle Einheiten"),
        tabelle(spalten, einheiten.toReversed().slice(0, MAX_TABELLENZEILEN))))),
  ];
}

function zahlMitEinheit(meter, sport) {
  return sport === "laufen" ? { wert: zahl(meter / 1000, 1), einheit: "km" } : { wert: zahl(meter), einheit: "m" };
}
