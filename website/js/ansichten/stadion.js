/** Die Woche als Stadionrunde: Jede Sportart läuft auf ihrer eigenen Bahn zum Wochenziel. */

import { filtere, montagVon, plusTage, summe } from "../auswertung.js";
import { html, svg } from "../elemente.js";
import { distanz, tagUndDatum, wochentagVon, zahl } from "../format.js";

const BREITE = 480;
const HOEHE = 280;
const BAHNBREITE = 26;
const SPORTNAMEN = { laufen: "Laufen", schwimmen: "Schwimmen", andere: "Andere Sportart" };

/** Stadionoval ab der Ziellinie unten in der Mitte, gegen den Uhrzeigersinn wie im Stadion. */
function bahnverlauf(abstand) {
  const [links, oben, rechts, unten] = [abstand, abstand, BREITE - abstand, HOEHE - abstand];
  const radius = (unten - oben) / 2;
  return `M${BREITE / 2} ${unten}H${rechts - radius}A${radius} ${radius} 0 0 0 ${rechts - radius} ${oben}`
    + `H${links + radius}A${radius} ${radius} 0 0 0 ${links + radius} ${unten}H${BREITE / 2}`;
}

function bahn(sport, abstand, anteil) {
  const verlauf = { d: bahnverlauf(abstand), stroke: `var(--${sport})`, pathLength: 100 };
  return [
    svg("path", { ...verlauf, class: "spur" }),
    anteil > 0 ? svg("path", { ...verlauf, style: `--leuchtfarbe:var(--${sport})`, "stroke-dasharray": `${anteil * 100} 200` }) : null,
  ];
}

/** Sieben Tage: gefüllte Zeichen sind gemacht, Umrisse noch geplant. */
function wochentage(daten, montag) {
  const einheiten = daten.plan.wochen[0].einheiten;
  return html("ul", { class: "wochentage" }, [0, 1, 2, 3, 4, 5, 6].map((versatz) => {
    const datum = plusTage(montag, versatz);
    const gemacht = daten.aktivitaeten.filter((a) => a.datum === datum);
    const geplant = einheiten.filter((e) => e.datum === datum && e.status === "geplant");
    const beschreibung = [
      ...gemacht.map((a) => `${SPORTNAMEN[a.sport]} gemacht`), ...geplant.map((e) => `${SPORTNAMEN[e.sport]} geplant`),
    ].join(", ") || "keine Einheit";
    return html("li", { class: datum === daten.heute ? "wochentag heute" : "wochentag", title: `${tagUndDatum(datum)}: ${beschreibung}` },
      html("span", null, wochentagVon(datum)),
      html("span", { class: "tagesmarken", role: "img", "aria-label": beschreibung },
        gemacht.map((a) => html("span", { class: `marke gemacht ${a.sport}` })),
        geplant.map((e) => html("span", { class: `marke ${e.sport}` }))));
  }));
}

function sportstand(sport, geschafft, ziel, offen) {
  const offenText = offen ? `, noch ${offen} ${offen === 1 ? "Einheit" : "Einheiten"}` : "";
  const [menge, einheit] = sport === "laufen" ? [zahl(geschafft / 1000, 1), "km"] : [zahl(geschafft), "m"];
  return html("dl", null,
    html("dt", null, html("span", { class: `sportpunkt ${sport}` }), SPORTNAMEN[sport]),
    html("dd", { class: "gross" }, menge, html("small", null, ` ${einheit}`)),
    html("dd", { class: "leise" }, `von ${distanz(ziel, sport)}${offenText}`));
}

export function wochenkarte(daten) {
  const montag = montagVon(daten.heute);
  const woche = daten.plan.wochen[0];
  const stand = Object.fromEntries(["laufen", "schwimmen"].map((sport) => {
    const ziel = woche[`${sport}_m`];
    const geschafft = summe(filtere(daten.aktivitaeten, sport, montag), "distanz_m");
    const offen = woche.einheiten.filter((e) => e.sport === sport && e.status === "geplant").length;
    return [sport, { geschafft, ziel, offen, anteil: ziel ? Math.min(1, geschafft / ziel) : 0 }];
  }));
  const minuten = Math.round(summe(daten.aktivitaeten.filter((a) => a.datum >= montag), "dauer_s") / 60);
  const zeit = minuten >= 60 ? `${Math.floor(minuten / 60)} h ${minuten % 60} min` : `${minuten} min`;

  return html("div", { class: "karte breite-8 wochenkarte" },
    html("div", { class: "stadion" },
      svg("svg", {
        viewBox: `0 0 ${BREITE} ${HOEHE}`, role: "img",
        "aria-label": `Wochenziel: Laufen ${zahl(stand.laufen.anteil * 100)} %, Schwimmen ${zahl(stand.schwimmen.anteil * 100)} %`,
      },
        ...bahn("laufen", BAHNBREITE / 2 + 1, stand.laufen.anteil).filter(Boolean),
        ...bahn("schwimmen", BAHNBREITE * 1.5 + 6, stand.schwimmen.anteil).filter(Boolean),
        svg("path", { class: "ziellinie", d: `M${BREITE / 2} ${HOEHE}V${HOEHE - BAHNBREITE * 2 - 8}` })),
      html("p", { class: "stadion-mitte" }, html("strong", null, zeit), html("span", null, "diese Woche trainiert"))),
    html("div", { class: "sportstand" }, Object.entries(stand).map(([sport, s]) => sportstand(sport, s.geschafft, s.ziel, s.offen))),
    wochentage(daten, montag),
    html("p", { class: "legende", "aria-hidden": "true" },
      html("span", null, html("span", { class: "marke gemacht" }), "gemacht"),
      html("span", null, html("span", { class: "marke" }), "geplant")));
}
