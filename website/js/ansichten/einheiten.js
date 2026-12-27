/** Alle Einheiten aller Sportarten, links die Liste, rechts die gewählte Einheit mit Karte. */

import { zeitraumBeginn } from "../auswertung.js";
import { zonendiagramm } from "../diagramme.js";
import { abschnitt, html, kennzahlen } from "../elemente.js";
import { dauer, distanz, tagUndDatum, tempo, zahl } from "../format.js";
import { hatStrecke, streckenkarte } from "../streckenkarte.js";

/** Adresse einer Einheit, zum Beispiel #einheiten/2026-12-26-1244. */
export function adresseVon(aktivitaet) {
  return `#einheiten/${kennungVon(aktivitaet)}`;
}

function kennungVon(aktivitaet) {
  return `${aktivitaet.datum}-${(aktivitaet.beginn ?? "").replace(":", "")}`;
}

export function mengeVon(aktivitaet) {
  return aktivitaet.distanz_m ? distanz(aktivitaet.distanz_m, aktivitaet.sport) : dauer(aktivitaet.dauer_s);
}

function liste(einheiten, gewaehlte) {
  return html("ul", { class: "karte breite-4 einheitenliste" }, einheiten.map((a) =>
    html("li", null, html("a", { href: adresseVon(a), "aria-current": a === gewaehlte ? "true" : null },
      html("span", { class: `sportpunkt ${a.sport}` }),
      html("span", { class: "art" }, a.art),
      html("span", { class: "menge" }, mengeVon(a)),
      html("span", { class: "wann" }, [tagUndDatum(a.datum), a.beginn].filter(Boolean).join(", ")),
      html("span", { class: "dauer" }, a.distanz_m ? dauer(a.dauer_s) : "")))));
}

/** Balken je Kilometer: Je länger, desto schneller. */
function kilometerliste(aktivitaet) {
  const schnellstes = Math.min(...aktivitaet.kilometer.map((k) => k.tempo_s));
  return html("div", { class: "karte" }, html("h3", null, "Tempo je Kilometer"),
    html("ol", { class: "kilometer", style: `--balkenfarbe:var(--${aktivitaet.sport})` }, aktivitaet.kilometer.map((k, i) =>
      html("li", null,
        html("span", { class: "leise" }, k.km < 0.95 ? zahl(k.km, 2) : String(i + 1)),
        html("span", { class: "balken", style: `width:${Math.round((schnellstes / k.tempo_s) * 100)}%` }),
        html("strong", { class: "zahl" }, tempo(k.tempo_s)),
        html("span", { class: "zahl leise" }, k.puls ? `${k.puls} bpm` : "")))));
}

function alleWerte(a) {
  const jeStrecke = a.sport === "schwimmen" ? "min/100 m" : "min/km";
  return kennzahlen([
    { name: "Dauer", roh: a.dauer_s, wert: dauer(a.dauer_s) },
    { name: "Tempo", roh: a.tempo_s, wert: tempo(a.tempo_s), einheit: jeStrecke },
    { name: "Puls im Schnitt", roh: a.puls, einheit: "bpm" },
    { name: "Puls höchstens", roh: a.puls_max, einheit: "bpm" },
    { name: "Kalorien", roh: a.kalorien, einheit: "kcal" },
    { name: "Höhenmeter", roh: a.hoehenmeter, einheit: "m" },
    { name: "Schrittfrequenz", roh: a.trittfrequenz, einheit: "/min" },
    { name: "Schrittlänge", roh: a.schrittlaenge_cm, einheit: "cm" },
    { name: "Bodenkontakt", roh: a.bodenkontakt_ms, einheit: "ms" },
    { name: "Vertikale Bewegung", roh: a.vertikal_cm, stellen: 1, einheit: "cm" },
    { name: "Leistung", roh: a.leistung, einheit: "W" },
    { name: "Schritte", roh: a.schritte },
    { name: "SWOLF", roh: a.swolf },
    { name: "Bahnlänge", roh: a.bahnlaenge_m, einheit: "m" },
    { name: "Effekt aerob", roh: a.effekt_aerob, stellen: 1, einheit: "/ 5" },
    { name: "Effekt anaerob", roh: a.effekt_anaerob, stellen: 1, einheit: "/ 5" },
    { name: "Body Battery", roh: a.body_battery },
    { name: "Belastung", roh: a.belastung, einheit: "Punkte" },
  ].filter((e) => e.roh != null).map((e) => ({ ...e, wert: e.wert ?? zahl(e.roh, e.stellen ?? 0) })));
}

function einzelansicht(aktivitaet, pulszonen) {
  const zeile = [tagUndDatum(aktivitaet.datum), aktivitaet.beginn && `${aktivitaet.beginn} Uhr`, aktivitaet.ort, aktivitaet.nutzen];
  return html("div", { class: "breite-8 einzelansicht" },
    html("div", { class: "karte einzelkopf" },
      html("div", null, html("h3", null, aktivitaet.art), html("p", { class: "leise" }, zeile.filter(Boolean).join(", "))),
      html("p", { class: "gross" }, mengeVon(aktivitaet))),
    hatStrecke(aktivitaet) ? streckenkarte(aktivitaet) : null,
    html("div", { class: "karte" }, alleWerte(aktivitaet)),
    aktivitaet.kilometer?.length ? kilometerliste(aktivitaet) : null,
    html("div", { class: "karte" }, zonendiagramm([aktivitaet], aktivitaet.sport === "laufen" ? pulszonen : null)));
}

export function einheiten(daten, wochen, zeitraumwahl, gesuchte) {
  const beginn = zeitraumBeginn(daten.heute, wochen);
  const neuesteZuerst = daten.aktivitaeten.toReversed();
  const imZeitraum = neuesteZuerst.filter((a) => a.datum >= beginn);
  const gewaehlte = neuesteZuerst.find((a) => kennungVon(a) === gesuchte) ?? imZeitraum[0];
  return [abschnitt({ titel: "Einheiten", rechts: zeitraumwahl }, gewaehlte
    ? html("div", { class: "raster-karten" }, liste(imZeitraum, gewaehlte), einzelansicht(gewaehlte, daten.pulszonen))
    : html("p", { class: "leerstand" }, "In diesem Zeitraum gibt es keine Einheiten."))];
}
