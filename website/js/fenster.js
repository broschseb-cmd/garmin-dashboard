/** Ein Fenster über der Seite, dessen Inhalt wechseln kann. */

import { html } from "./elemente.js";

const kurzinfo = document.getElementById("kurzinfo");
let fenster = null;

function raeumeAuf() {
  // Die Kurzinfo gehört zur Seite und darf nicht mit dem Fenster verschwinden
  kurzinfo.hidden = true;
  document.body.append(kurzinfo);
  fenster?.remove();
  fenster = null;
}

export function schliesseFenster() {
  fenster?.close();
}
addEventListener("hashchange", schliesseFenster);

/** Zeigt den Inhalt; ist das Fenster schon offen, wird er ausgetauscht. */
export function zeigeFenster({ titel, untertitel, zurueck }, ...inhalt) {
  const teile = [
    html("div", { class: "fenster-kopf" },
      zurueck ? html("button", { type: "button", class: "fensterknopf", "aria-label": "Zurück zum Rückblick", onclick: zurueck }, "←") : null,
      html("div", { class: "fenster-titel" }, html("h2", { id: "fenster-titel" }, titel), html("p", { class: "leise" }, untertitel)),
      html("button", { type: "button", class: "fensterknopf", "aria-label": "Schließen", onclick: schliesseFenster }, "×")),
    ...inhalt.filter(Boolean),
  ];
  if (fenster) {
    kurzinfo.hidden = true;
    document.body.append(kurzinfo);
    fenster.replaceChildren(...teile);
    fenster.scrollTop = 0;
    fenster.focus();
    return;
  }
  fenster = html("dialog", { class: "fenster", "aria-labelledby": "fenster-titel", tabindex: -1 }, ...teile);
  // Ein Klick neben das Fenster trifft das dialog-Element selbst
  fenster.addEventListener("click", (ereignis) => { if (ereignis.target === fenster) schliesseFenster(); });
  fenster.addEventListener("close", raeumeAuf);
  document.body.append(fenster);
  fenster.showModal();
}
