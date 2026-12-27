/** Zeichnet Säulen- und Liniendiagramme als SVG, jeweils mit Kurzinfo und Tabelle. */

import { html, svg, tabelle } from "./elemente.js";
import { alsDatum, kurzdatum, tagUndDatum } from "./format.js";

const HOEHE = 220;
const RAND = { oben: 22, rechts: 8, unten: 26, links: 44 };
const MAX_SAEULENBREITE = 24;
const MINDESTABSTAND_BESCHRIFTUNG = 58;

// ---------------------------------------------------------------- Kurzinfo

const kurzinfo = document.getElementById("kurzinfo");

function zeigeKurzinfo(x, y, wert, bezeichnung) {
  // Ein offenes Fenster liegt über allem, deshalb muss die Kurzinfo hinein
  (document.querySelector("dialog[open]") ?? document.body).append(kurzinfo);
  kurzinfo.replaceChildren(html("strong", null, wert), bezeichnung);
  kurzinfo.hidden = false;
  // Nicht über den Fensterrand hinausragen
  const links = Math.min(Math.max(8, x + 12), innerWidth - kurzinfo.offsetWidth - 8);
  kurzinfo.style.left = `${links}px`;
  kurzinfo.style.top = `${Math.max(8, y - kurzinfo.offsetHeight - 12)}px`;
}

function verbergeKurzinfo() {
  kurzinfo.hidden = true;
}
addEventListener("scroll", verbergeKurzinfo, { passive: true });

// ---------------------------------------------------------------- Achsen

/** Wählt runde Achsenwerte; schritte sind die erlaubten Abstände. */
function achsenwerte(kleinster, groesster, schritte) {
  const spanne = Math.max(groesster - kleinster, schritte[0]);
  const schritt = schritte.find((s) => spanne / s <= 4) ?? schritte.at(-1);
  const werte = [];
  for (let w = Math.floor(kleinster / schritt) * schritt; w < groesster + schritt; w += schritt) werte.push(w);
  // Bei lauter gleichen Werten braucht die Achse trotzdem eine Spanne
  if (werte.length < 2) werte.push(werte[0] + schritt);
  return werte;
}

const ZEHNERSCHRITTE = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000];
const TEMPOSCHRITTE = [2, 5, 10, 15, 30, 60, 120, 300];

/** Zeichnet neu, sobald sich die Breite ändert. */
function beiBreite(flaeche, zeichne) {
  let letzteBreite = 0;
  new ResizeObserver(() => {
    const breite = flaeche.clientWidth;
    if (breite && breite !== letzteBreite) {
      letzteBreite = breite;
      flaeche.replaceChildren(...zeichne(breite));
    }
  }).observe(flaeche);
}

function rasterlinien(werte, y, breite, format) {
  return werte.map((wert) => svg("g", null,
    svg("line", { class: "raster", x1: RAND.links, x2: breite - RAND.rechts, y1: y(wert), y2: y(wert) }),
    svg("text", { class: "achse", x: RAND.links - 8, y: y(wert) + 4, "text-anchor": "end" }, format(wert))));
}

function rahmen({ titel, untertitel, spalten, zeilen, mitTabelle = true }, zeichne) {
  const flaeche = svg("svg", { role: "group", "aria-label": titel });
  beiBreite(flaeche, zeichne);
  return html("figure", { class: "diagramm" },
    html("figcaption", null, html("h3", null, titel), untertitel ? html("p", { class: "leise" }, untertitel) : null),
    flaeche,
    mitTabelle ? html("details", null, html("summary", null, "Als Tabelle"), tabelle(spalten, zeilen)) : null);
}

// ---------------------------------------------------------------- Säulen

/** Hinweis statt eines leeren Diagramms. */
function leerstand(titel, text) {
  return html("figure", { class: "diagramm" },
    html("figcaption", null, html("h3", null, titel)),
    html("p", { class: "leerstand" }, text));
}

/**
 * Säulen je Woche oder Tag; punkte: [{ datum, wert, anzahl }]. Mit anzahl steht jede Säule für eine Woche.
 * beiKlick(punkt) macht die Säulen anklickbar.
 */
export function saeulendiagramm({ titel, untertitel, punkte, farbe, format, achsenformat, spaltentitel = "Umfang", leertext = "Für diesen Zeitraum liegen noch keine Werte vor.", beiKlick, mitTabelle = true }) {
  const jeWoche = punkte.some((p) => p.anzahl !== undefined);
  const spalten = [
    { titel: jeWoche ? "Woche ab" : "Datum", wert: (p) => kurzdatum(p.datum) },
    { titel: spaltentitel, wert: (p) => format(p.wert), istZahl: true },
    jeWoche ? { titel: "Einheiten", wert: (p) => String(p.anzahl), istZahl: true } : null,
  ].filter(Boolean);
  const bezeichne = (p) => (jeWoche
    ? `Woche ab ${kurzdatum(p.datum)}, ${p.anzahl} ${p.anzahl === 1 ? "Einheit" : "Einheiten"}`
    : tagUndDatum(p.datum));

  if (!punkte.some((p) => p.wert > 0)) return leerstand(titel, leertext);

  return rahmen({ titel, untertitel, spalten, zeilen: punkte.toReversed(), mitTabelle }, (breite) => {
    const groesster = Math.max(...punkte.map((p) => p.wert), 1);
    const werte = achsenwerte(0, groesster, ZEHNERSCHRITTE);
    const nullLinie = HOEHE - RAND.unten;
    const y = (wert) => nullLinie - (wert / werte.at(-1)) * (nullLinie - RAND.oben);
    const feldbreite = (breite - RAND.links - RAND.rechts) / punkte.length;
    const saeulenbreite = Math.min(MAX_SAEULENBREITE, Math.max(2, feldbreite - 2));
    const jedesWievielte = Math.ceil(MINDESTABSTAND_BESCHRIFTUNG / feldbreite);
    const letzter = punkte.length - 1;

    const saeulen = punkte.map((punkt, i) => {
      const mitte = RAND.links + feldbreite * (i + 0.5);
      const oben = y(punkt.wert);
      const hoehe = nullLinie - oben;
      const radius = Math.min(4, saeulenbreite / 2, hoehe);
      const links = mitte - saeulenbreite / 2;
      const bezeichnung = bezeichne(punkt);
      const zeige = (x, yPosition) => zeigeKurzinfo(x, yPosition, format(punkt.wert), bezeichnung);
      return svg("g", {
        class: beiKlick ? "saeule-ziel anklickbar" : "saeule-ziel", tabindex: 0, role: beiKlick ? "button" : "img",
        onclick: beiKlick ? () => beiKlick(punkt) : null,
        onkeydown: beiKlick ? (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); beiKlick(punkt); } } : null,
        "aria-label": `${format(punkt.wert)}, ${bezeichnung}`,
        onpointermove: (e) => zeige(e.clientX, e.clientY),
        onpointerleave: verbergeKurzinfo,
        onfocus: (e) => { const r = e.currentTarget.getBoundingClientRect(); zeige(r.x, r.y + 20); },
        onblur: verbergeKurzinfo,
      },
        // Unsichtbare Trefferfläche über die volle Höhe
        svg("rect", { x: mitte - feldbreite / 2, y: RAND.oben, width: feldbreite, height: nullLinie - RAND.oben, fill: "transparent" }),
        // Oben gerundet, an der Nulllinie gerade
        hoehe > 0 ? svg("path", {
          class: "saeule", fill: farbe,
          d: `M${links} ${nullLinie}V${oben + radius}q0 ${-radius} ${radius} ${-radius}h${saeulenbreite - 2 * radius}q${radius} 0 ${radius} ${radius}V${nullLinie}z`,
        }) : null,
        (letzter - i) % jedesWievielte === 0
          ? svg("text", { class: "achse", x: mitte, y: HOEHE - 6, "text-anchor": i === letzter && feldbreite < 40 ? "end" : "middle" }, kurzdatum(punkt.datum))
          : null);
    });
    return [...rasterlinien(werte, y, breite, achsenformat), ...saeulen];
  });
}

// ---------------------------------------------------------------- Linie

/**
 * Zeitlinie; punkte: [{ datum, wert, unten, oben }].
 * unten/oben ergeben ein Band für den Normalbereich.
 * istTempo dreht die Achse: Schneller steht oben.
 * zeitwert und zeitformat erlauben andere Zeitachsen, etwa Minuten eines Tages.
 */
export function liniendiagramm({ titel, untertitel, punkte, farbe, format, spaltentitel, istTempo = false, zeitwert = (p) => alsDatum(p.datum).getTime(), zeitformat = (p) => kurzdatum(p.datum), zeittitel = "Datum" }) {
  if (punkte.length < 2) {
    return leerstand(titel, punkte.length
      ? `Bisher ein Wert: ${format(punkte[0].wert)}. Ab zwei Werten erscheint hier der Verlauf.`
      : "Für diesen Zeitraum liegen noch keine Werte vor.");
  }
  const spalten = [
    { titel: zeittitel, wert: zeitformat },
    { titel: spaltentitel, wert: (p) => format(p.wert), istZahl: true },
  ];
  const mitBand = punkte.filter((p) => p.unten && p.oben);
  if (mitBand.length) {
    spalten.push({ titel: "Normalbereich", wert: (p) => (p.unten && p.oben ? `${p.unten}–${p.oben}` : "–"), istZahl: true });
  }

  return rahmen({ titel, untertitel, spalten, zeilen: punkte.toReversed() }, (breite) => {
    const alleWerte = [...punkte.map((p) => p.wert), ...mitBand.flatMap((p) => [p.unten, p.oben])];
    const werte = achsenwerte(Math.min(...alleWerte), Math.max(...alleWerte), istTempo ? TEMPOSCHRITTE : ZEHNERSCHRITTE);
    const [achseMin, achseMax] = [werte[0], werte.at(-1)];
    const zeichenhoehe = HOEHE - RAND.unten - RAND.oben;
    const y = (wert) => {
      const anteil = (wert - achseMin) / (achseMax - achseMin);
      return RAND.oben + zeichenhoehe * (istTempo ? anteil : 1 - anteil);
    };
    const [zeitVon, zeitBis] = [zeitwert(punkte[0]), zeitwert(punkte.at(-1))];
    // Rechts bleibt Platz für die Beschriftung des letzten Werts
    const rechts = breite - RAND.rechts - 46;
    const x = (punkt) => RAND.links + 6 + ((zeitwert(punkt) - zeitVon) / (zeitBis - zeitVon || 1)) * (rechts - RAND.links - 6);

    const pfad = punkte.map((p, i) => `${i ? "L" : "M"}${x(p).toFixed(1)} ${y(p.wert).toFixed(1)}`).join("");
    const band = mitBand.length > 1
      ? svg("path", {
        fill: farbe, opacity: 0.13,
        d: `M${mitBand.map((p) => `${x(p)} ${y(p.oben)}`).join("L")}L${mitBand.toReversed().map((p) => `${x(p)} ${y(p.unten)}`).join("L")}z`,
      })
      : null;

    const letzter = punkte.at(-1);
    const fadenkreuz = svg("line", { stroke: "var(--schrift-leise)", y1: RAND.oben, y2: HOEHE - RAND.unten, visibility: "hidden" });
    const marke = svg("circle", { r: 5, fill: farbe, stroke: "var(--karte)", "stroke-width": 2, visibility: "hidden" });
    const zeigePunkt = (punkt, seiteX, seiteY) => {
      for (const [name, wert] of [["x1", x(punkt)], ["x2", x(punkt)], ["visibility", "visible"]]) fadenkreuz.setAttribute(name, wert);
      for (const [name, wert] of [["cx", x(punkt)], ["cy", y(punkt.wert)], ["visibility", "visible"]]) marke.setAttribute(name, wert);
      const zusatz = punkt.unten && punkt.oben ? `, Normalbereich ${punkt.unten}–${punkt.oben}` : "";
      zeigeKurzinfo(seiteX, seiteY, format(punkt.wert), `${zeitformat(punkt)}${zusatz}`);
    };
    const verberge = () => {
      fadenkreuz.setAttribute("visibility", "hidden");
      marke.setAttribute("visibility", "hidden");
      verbergeKurzinfo();
    };
    let gewaehlt = punkte.length - 1;
    const trefferflaeche = svg("rect", {
      x: RAND.links, y: 0, width: breite - RAND.links, height: HOEHE - RAND.unten, fill: "transparent",
      tabindex: 0, role: "img", "aria-label": `${titel}, zuletzt ${format(letzter.wert)}. Pfeiltasten zeigen einzelne Werte.`,
      onpointermove: (e) => {
        const zeigerX = e.clientX - e.currentTarget.ownerSVGElement.getBoundingClientRect().x;
        gewaehlt = punkte.reduce((bester, p, i) =>
          Math.abs(x(p) - zeigerX) < Math.abs(x(punkte[bester]) - zeigerX) ? i : bester, 0);
        zeigePunkt(punkte[gewaehlt], e.clientX, e.clientY);
      },
      onpointerleave: verberge,
      onblur: verberge,
      onkeydown: (e) => {
        const richtung = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
        if (!richtung) return;
        e.preventDefault();
        gewaehlt = Math.min(punkte.length - 1, Math.max(0, gewaehlt + richtung));
        const r = e.currentTarget.ownerSVGElement.getBoundingClientRect();
        zeigePunkt(punkte[gewaehlt], r.x + x(punkte[gewaehlt]), r.y + y(punkte[gewaehlt].wert));
      },
    });

    // Bei wenigen Messungen erscheint jedes Datum nur einmal
    const anzahlDaten = Math.max(2, Math.min(6, Math.floor((rechts - RAND.links) / 90)));
    const datumsachse = [...new Set(Array.from({ length: anzahlDaten }, (_, i) => Math.round((i * (punkte.length - 1)) / (anzahlDaten - 1))))].map((i) => {
      const punkt = punkte[i];
      return svg("text", { class: "achse", x: x(punkt), y: HOEHE - 6, "text-anchor": "middle" }, zeitformat(punkt));
    });

    return [
      ...rasterlinien(werte, y, breite, istTempo ? format : (w) => w.toLocaleString("de-DE")),
      ...(band ? [band] : []),
      svg("path", { class: "linie", style: `--leuchtfarbe:${farbe}`, d: pfad, fill: "none", stroke: farbe, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }),
      svg("circle", { cx: x(letzter), cy: y(letzter.wert), r: 5, fill: farbe, stroke: "var(--karte)", "stroke-width": 2 }),
      svg("text", { class: "beschriftung", x: x(letzter) + 10, y: y(letzter.wert) + 5 }, format(letzter.wert)),
      ...datumsachse, fadenkreuz, marke, trefferflaeche,
    ];
  });
}

// ---------------------------------------------------------------- Pulszonen

const ZONENNAMEN = ["Sehr locker", "Locker", "Moderat", "Schwelle", "Maximal"];

/** Ein geteilter Balken: Anteil der Trainingszeit je Pulszone. */
export function zonendiagramm(aktivitaeten, untergrenzen) {
  const sekunden = [0, 1, 2, 3, 4].map((i) => aktivitaeten.reduce((s, a) => s + a.zonen_s[i], 0));
  const gesamt = sekunden.reduce((a, b) => a + b, 0);
  const titel = html("h3", null, "Zeit in den Pulszonen");
  if (!gesamt) return leerstand("Zeit in den Pulszonen", "Hier liegen keine Pulsdaten vor.");

  const anteil = (i) => Math.round((sekunden[i] / gesamt) * 100);
  const lockerAnteil = Math.round(((sekunden[0] + sekunden[1]) / gesamt) * 100);
  return html("div", null, titel,
    html("p", { class: "leise", style: "margin-bottom:18px" }, `${lockerAnteil} % der Zeit lagen in den lockeren Zonen 1 und 2.`),
    html("div", { class: "zonenbalken", "aria-hidden": "true" }, sekunden.map((s, i) =>
      s > 0 ? html("span", { style: `flex:${s};background:var(--zone${i + 1})` }) : null)),
    html("ul", { class: "zonenliste" }, sekunden.map((s, i) => html("li", null,
      html("i", { style: `background:var(--zone${i + 1})` }),
      html("span", null, `Zone ${i + 1}, ${ZONENNAMEN[i]}`,
        untergrenzen ? html("span", { class: "leise" }, ` ab ${untergrenzen[i]} Schlägen`) : null),
      html("strong", null, `${anteil(i)} %`)))));
}
