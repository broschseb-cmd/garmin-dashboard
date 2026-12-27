/** Gesundheit: heutiger Stand, Tagesverlauf, letzte Nacht und alle Werte im Zeitraum. */

import { zeitraumBeginn } from "../auswertung.js";
import { liniendiagramm, saeulendiagramm } from "../diagramme.js";
import { abschnitt, html, karte, kennzahlen } from "../elemente.js";
import { stundenUndMinuten, tagUndDatum, uhrzeit, zahl } from "../format.js";
import { tageskarten } from "./tageskarten.js";

const SCHLAFPHASEN = [
  { feld: "tief_s", name: "Tiefschlaf", farbe: "color-mix(in oklab, var(--schwimmen) 100%, var(--karte))" },
  { feld: "rem_s", name: "REM-Schlaf", farbe: "color-mix(in oklab, var(--schwimmen) 68%, var(--karte))" },
  { feld: "leicht_s", name: "Leichtschlaf", farbe: "color-mix(in oklab, var(--schwimmen) 40%, var(--karte))" },
  { feld: "wach_s", name: "Wach", farbe: "var(--schrift-leise)" },
];

function tagesverlauf(titel, untertitel, werte, farbe, einheit) {
  return liniendiagramm({
    titel, untertitel, farbe, spaltentitel: titel, zeittitel: "Uhrzeit",
    punkte: werte.map(([minute, wert]) => ({ minute, wert })),
    format: (w) => `${zahl(w)}${einheit}`, zeitwert: (p) => p.minute, zeitformat: (p) => uhrzeit(p.minute),
  });
}

function letzteNacht(nacht) {
  if (!nacht) return html("p", { class: "leerstand" }, "Es liegt noch keine Nacht vor.");
  const phasen = SCHLAFPHASEN.filter((p) => nacht[p.feld] > 0);
  const zeiten = nacht.eingeschlafen && nacht.aufgewacht ? `, ${nacht.eingeschlafen} bis ${nacht.aufgewacht} Uhr` : "";
  return html("div", null,
    html("h3", null, "Letzte Nacht"),
    html("p", { class: "leise", style: "margin-bottom:16px" }, `${tagUndDatum(nacht.datum)}${zeiten}`),
    kennzahlen([
      { name: "Schlafdauer", wert: stundenUndMinuten(nacht.schlaf_h * 3600) },
      { name: "Schlafwert", roh: nacht.schlafwert, wert: zahl(nacht.schlafwert), einheit: "/ 100" },
      { name: "Schlafbedarf", roh: nacht.schlafbedarf_min, wert: stundenUndMinuten(nacht.schlafbedarf_min * 60) },
    ].filter((e) => e.roh !== null && e.roh !== undefined || e.name === "Schlafdauer")),
    html("div", { class: "zonenbalken", style: "margin-top:20px", "aria-hidden": "true" }, phasen.map((p) =>
      html("span", { style: `flex:${nacht[p.feld]};background:${p.farbe}` }))),
    html("ul", { class: "zonenliste" }, phasen.map((p) => html("li", null,
      html("i", { style: `background:${p.farbe}` }), html("span", null, p.name),
      html("strong", null, stundenUndMinuten(nacht[p.feld]))))));
}

export function gesundheit(daten, wochen, zeitraumwahl) {
  if (daten.erholung.stufe === "verborgen") return [abschnitt({ titel: "Gesundheit" }, html("p", { class: "leerstand" }, "Diese Werte sind ausgeblendet."))];
  const beginn = zeitraumBeginn(daten.heute, wochen);
  const tage = daten.gesundheit.filter((tag) => tag.datum >= beginn);
  const reihe = (feld) => tage.filter((tag) => tag[feld] != null).map((tag) => ({ datum: tag.datum, wert: tag[feld] }));
  const linie = (titel, untertitel, feld, farbe, einheit = "", stellen = 0) => liniendiagramm({
    titel, untertitel, spaltentitel: titel, punkte: reihe(feld), farbe, format: (w) => `${zahl(w, stellen)}${einheit}`,
  });
  const saeulen = (titel, untertitel, feld, farbe, einheit = "", stellen = 0) => saeulendiagramm({
    titel, untertitel, spaltentitel: titel, punkte: reihe(feld), farbe,
    format: (w) => `${zahl(w, stellen)}${einheit}`, achsenformat: (w) => zahl(w),
  });
  // Selten gemessene Werte erscheinen nur, wenn es sie gibt
  const optional = [
    reihe("gewicht_kg").length ? linie("Gewicht", "Kilogramm", "gewicht_kg", "var(--koerper)", " kg", 1) : null,
    reihe("sauerstoff").length ? linie("Blutsauerstoff", "Mittel des Tages in Prozent", "sauerstoff", "var(--koerper)", " %") : null,
    reihe("atmung").length ? linie("Atmung", "Atemzüge pro Minute", "atmung", "var(--koerper)") : null,
    reihe("vo2max").length ? linie("VO₂max", "Garmins Schätzung deiner Ausdauer", "vo2max", "var(--laufen)", "", 1) : null,
    reihe("getrunken_ml").some((p) => p.wert > 0) ? saeulen("Getrunken", "Milliliter je Tag", "getrunken_ml", "var(--schwimmen)", " ml") : null,
  ].filter(Boolean);

  return [
    abschnitt({ titel: "Heute" },
      html("div", { class: "raster-karten" },
        karte(7, tagesverlauf("Puls im Tagesverlauf", "Mittel über zehn Minuten", daten.heute_verlauf?.puls ?? [], "var(--laufen)", "")),
        karte(5, tagesverlauf("Body Battery", "0 ist leer, 100 ist voll", daten.heute_verlauf?.energie ?? [], "var(--koerper)", ""))),
      tageskarten(daten)),
    abschnitt({ titel: "Schlaf und Erholung", rechts: zeitraumwahl }, html("div", { class: "raster-karten" },
      karte(5, letzteNacht(daten.gesundheit.findLast((tag) => tag.schlaf_h != null))),
      karte(7, saeulen("Schlafdauer", "Stunden je Nacht", "schlaf_h", "var(--schwimmen)", " h", 1)),
      karte(6, liniendiagramm({
        titel: "Herzfrequenzvariabilität", untertitel: "Millisekunden im Mittel der Nacht, hinterlegt ist dein Normalbereich", spaltentitel: "HFV",
        punkte: tage.filter((t) => t.hfv != null).map((t) => ({ datum: t.datum, wert: t.hfv, unten: t.hfv_unten, oben: t.hfv_oben })),
        farbe: "var(--koerper)", format: (w) => `${zahl(w)} ms`,
      })),
      karte(6, linie("Ruhepuls", "Schläge pro Minute", "ruhepuls", "var(--laufen)")))),
    abschnitt({ titel: "Alltag" }, html("div", { class: "raster-karten" },
      karte(12, saeulen("Schritte", "je Tag", "schritte", "var(--koerper)")),
      karte(6, linie("Stress", "Mittel des Tages, 0 bis 100", "stress", "var(--andere)")),
      karte(6, saeulen("Kalorien", "Verbrauch je Tag in kcal", "kalorien", "var(--andere)", " kcal")))),
    optional.length ? abschnitt({ titel: "Körper" }, html("div", { class: "raster-karten" }, optional.map((diagramm) => karte(6, diagramm)))) : null,
  ];
}
