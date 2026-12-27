/** Startpunkt der Website: lädt die Daten und zeigt die gewählte Ansicht. */

import { einheiten } from "./ansichten/einheiten.js";
import { gesundheit } from "./ansichten/gesundheit.js";
import { plan } from "./ansichten/plan.js";
import { sportart } from "./ansichten/sportart.js";
import { uebersicht } from "./ansichten/uebersicht.js";
import { html } from "./elemente.js";

const ZEITRAEUME_WOCHEN = [4, 12, 26, 52];
// So oft fragt eine offene Seite nach einem neuen Stand
const NACHLADEN_ALLE_MS = 5 * 60_000;
const inhalt = document.getElementById("inhalt");
let daten;
let gewaehlteWochen = 12;

const ANSICHTEN = {
  uebersicht: () => uebersicht(daten, gewaehlteWochen, zeitraumwahl()),
  einheiten: (gesuchte) => einheiten(daten, gewaehlteWochen, zeitraumwahl(), gesuchte),
  laufen: () => sportart(daten, "laufen", gewaehlteWochen, zeitraumwahl()),
  schwimmen: () => sportart(daten, "schwimmen", gewaehlteWochen, zeitraumwahl()),
  gesundheit: () => gesundheit(daten, gewaehlteWochen, zeitraumwahl()),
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

/** Zeigt die Ansicht, die in der Adresse hinter # steht, etwa #laufen oder #einheiten/2026-12-26-1244. */
function zeige() {
  const [gewuenscht, zusatz] = location.hash.slice(1).split("/");
  const name = gewuenscht in ANSICHTEN ? gewuenscht : "uebersicht";
  inhalt.replaceChildren(...ANSICHTEN[name](zusatz).filter(Boolean));
  for (const verweis of document.querySelectorAll("#navigation a")) {
    if (verweis.hash === `#${name}`) verweis.setAttribute("aria-current", "page");
    else verweis.removeAttribute("aria-current");
  }
}

/** Wechselt die Ansicht mit kurzer Überblendung, wo der Browser das kann. */
function wechsle(ereignis) {
  const bereich = (adresse) => new URL(adresse).hash.slice(1).split("/")[0];
  const bleibtImBereich = bereich(ereignis.oldURL) === bereich(ereignis.newURL);
  const listenposition = document.querySelector(".einheitenliste")?.scrollTop;
  const aktualisiere = () => {
    zeige();
    // Beim Blättern durch die Einheiten bleibt die Liste, wo sie ist
    if (bleibtImBereich && listenposition) document.querySelector(".einheitenliste").scrollTop = listenposition;
    else if (!bleibtImBereich) scrollTo(0, 0);
  };
  if (document.startViewTransition && !bleibtImBereich) document.startViewTransition(aktualisiere).ready.catch(() => { /* schneller Wechsel bricht die Überblendung ab */ });
  else aktualisiere();
}

// ---------------------------------------------------------------- Dunkel und hell

const designwahl = document.getElementById("designwahl");

function beschrifteDesignwahl() {
  const text = document.documentElement.dataset.theme === "dark" ? "Helles Design einschalten" : "Dunkles Design einschalten";
  designwahl.setAttribute("aria-label", text);
  designwahl.title = text;
}

designwahl.addEventListener("click", () => {
  const neues = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = neues;
  document.querySelector('meta[name="theme-color"]').content = neues === "dark" ? "#0e1214" : "#f2f4f4";
  // Ohne erlaubten Speicher gilt die Wahl nur für diesen Besuch
  try { localStorage.setItem("design", neues); } catch { /* bleibt ohne Folgen */ }
  beschrifteDesignwahl();
});
beschrifteDesignwahl();

// ---------------------------------------------------------------- Daten

async function ladeDaten() {
  // no-cache: Nach einem Abruf sollen sofort die neuen Daten erscheinen
  const antwort = await fetch("daten/dashboard.json", { cache: "no-cache" });
  if (!antwort.ok) throw new Error(`HTTP ${antwort.status}`);
  return antwort.json();
}

function zeigeDatenstand() {
  document.getElementById("beispielhinweis").hidden = !daten.ist_beispiel;
  const stand = new Date(daten.erstellt).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short", timeZone: "Europe/Berlin" });
  document.getElementById("datenstand").textContent = `Stand: ${stand} Uhr. Quelle: ${daten.ist_beispiel ? "erfundene Beispieldaten" : "Garmin Connect"}.`;
}

/** Holt im Hintergrund den neuesten Stand; ein Fehler lässt die Seite unverändert. */
async function ladeNach() {
  if (document.hidden) return;
  try {
    const neue = await ladeDaten();
    if (neue.erstellt === daten.erstellt) return;
    const inhaltUnveraendert = JSON.stringify({ ...neue, erstellt: 0 }) === JSON.stringify({ ...daten, erstellt: 0 });
    daten = neue;
    zeigeDatenstand();
    if (inhaltUnveraendert) return;
    const scrollposition = scrollY;
    zeige();
    scrollTo(0, scrollposition);
  } catch (fehler) {
    console.warn("Neuer Stand nicht erreichbar", fehler);
  }
}

async function starte() {
  try {
    daten = await ladeDaten();
  } catch (fehler) {
    console.error(fehler);
    inhalt.replaceChildren(html("p", { class: "laden" }, "Die Trainingsdaten konnten nicht geladen werden. Bitte lade die Seite neu."));
    return;
  }
  zeigeDatenstand();
  addEventListener("hashchange", wechsle);
  setInterval(ladeNach, NACHLADEN_ALLE_MS);
  document.addEventListener("visibilitychange", ladeNach);
  zeige();
}

starte();
