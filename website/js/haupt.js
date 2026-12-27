/** Startpunkt der Website: lädt die Daten und zeigt die gewählte Ansicht. */

import { plan } from "./ansichten/plan.js";
import { sportart } from "./ansichten/sportart.js";
import { uebersicht } from "./ansichten/uebersicht.js";
import { html } from "./elemente.js";

const ZEITRAEUME_WOCHEN = [4, 12, 26, 52];
const inhalt = document.getElementById("inhalt");
let daten;
let gewaehlteWochen = 12;

const ANSICHTEN = {
  uebersicht: () => uebersicht(daten, gewaehlteWochen, zeitraumwahl()),
  laufen: () => sportart(daten, "laufen", gewaehlteWochen, zeitraumwahl()),
  schwimmen: () => sportart(daten, "schwimmen", gewaehlteWochen, zeitraumwahl()),
  plan: () => plan(daten),
};

/** Schaltflächen für den Zeitraum; gilt für alle Ansichten gemeinsam. */
function zeitraumwahl() {
  return html("div", { class: "zeitraum", role: "group", "aria-label": "Zeitraum in Wochen" }, ZEITRAEUME_WOCHEN.map((wochen) =>
    html("button", {
      type: "button", id: `zeitraum-${wochen}`, "aria-pressed": String(wochen === gewaehlteWochen),
      onclick: () => {
        gewaehlteWochen = wochen;
        const scrollposition = scrollY;
        zeige();
        scrollTo(0, scrollposition);
        document.getElementById(`zeitraum-${wochen}`).focus({ preventScroll: true });
      },
    }, `${wochen} Wo.`)));
}

/** Zeigt die Ansicht, die in der Adresse hinter # steht. */
function zeige() {
  const name = location.hash.slice(1) in ANSICHTEN ? location.hash.slice(1) : "uebersicht";
  inhalt.replaceChildren(...ANSICHTEN[name]().filter(Boolean));
  for (const verweis of document.querySelectorAll("#navigation a")) {
    if (verweis.hash === `#${name}`) verweis.setAttribute("aria-current", "page");
    else verweis.removeAttribute("aria-current");
  }
}

async function starte() {
  try {
    // no-cache: Nach einem Abruf sollen sofort die neuen Daten erscheinen
    const antwort = await fetch("daten/dashboard.json", { cache: "no-cache" });
    if (!antwort.ok) throw new Error(`HTTP ${antwort.status}`);
    daten = await antwort.json();
  } catch (fehler) {
    console.error(fehler);
    inhalt.replaceChildren(html("p", { class: "rahmen laden" }, "Die Trainingsdaten konnten nicht geladen werden. Bitte lade die Seite neu."));
    return;
  }
  document.getElementById("beispielhinweis").hidden = !daten.ist_beispiel;
  const stand = new Date(daten.erstellt).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short", timeZone: "Europe/Berlin" });
  document.getElementById("datenstand").textContent = `Stand: ${stand} Uhr. Quelle: ${daten.ist_beispiel ? "erfundene Beispieldaten" : "Garmin Connect"}.`;
  addEventListener("hashchange", () => { zeige(); scrollTo(0, 0); });
  zeige();
}

starte();
