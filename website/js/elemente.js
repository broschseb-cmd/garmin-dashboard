/**
 * Baut Seitenelemente. Texte werden immer als Text eingesetzt, nie als HTML,
 * damit Inhalte aus den Daten keinen Code einschleusen können.
 */

const SVG_NAMENSRAUM = "http://www.w3.org/2000/svg";

function befuelle(element, eigenschaften, kinder) {
  for (const [name, wert] of Object.entries(eigenschaften ?? {})) {
    if (wert === null || wert === undefined || wert === false) continue;
    if (name.startsWith("on")) element.addEventListener(name.slice(2), wert);
    else element.setAttribute(name, wert === true ? "" : wert);
  }
  element.append(...kinder.flat().filter((kind) => kind !== null && kind !== undefined));
  return element;
}

/** Erstellt ein HTML-Element. */
export function html(name, eigenschaften, ...kinder) {
  return befuelle(document.createElement(name), eigenschaften, kinder);
}

/** Erstellt ein SVG-Element. */
export function svg(name, eigenschaften, ...kinder) {
  return befuelle(document.createElementNS(SVG_NAMENSRAUM, name), eigenschaften, kinder);
}

/** Tabelle; spalten: [{ titel, wert(zeile), istZahl }]. */
export function tabelle(spalten, zeilen) {
  const klasse = (spalte) => (spalte.istZahl ? "zahl" : null);
  return html("div", { class: "rollbar" },
    html("table", null,
      html("thead", null, html("tr", null, spalten.map((s) => html("th", { scope: "col", class: klasse(s) }, s.titel)))),
      html("tbody", null, zeilen.map((zeile) =>
        html("tr", null, spalten.map((s) => html("td", { class: klasse(s) }, s.wert(zeile)))))),
    ));
}

/** Kennzahlenreihe; eintraege: [{ name, wert, einheit, vergleich }]. */
export function kennzahlen(eintraege, klasse = "") {
  return html("dl", { class: `kennzahlen ${klasse}`.trim() }, eintraege.map((eintrag) =>
    html("div", null,
      html("dt", null, eintrag.name),
      html("dd", null, eintrag.wert, eintrag.einheit ? html("small", null, ` ${eintrag.einheit}`) : null),
      eintrag.vergleich ? html("dd", { class: "vergleich" }, eintrag.vergleich) : null)));
}

/** Seitenabschnitt mit Überschrift und optionalem Bedienelement rechts. */
export function abschnitt({ titel, untertitel, rechts }, ...inhalt) {
  return html("section", { class: "abschnitt" },
      html("div", { class: "abschnitt-kopf" },
        html("div", null, html("h2", null, titel), untertitel ? html("p", { class: "leise" }, untertitel) : null),
        rechts),
      ...inhalt);
}

/** Karte im Zwölf-Spalten-Raster; breite ist die Anzahl der Spalten. */
export function karte(breite, ...inhalt) {
  return html("div", { class: `karte breite-${breite}` }, ...inhalt);
}
