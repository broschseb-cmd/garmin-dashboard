/**
 * Zeigt eine Strecke auf der OpenStreetMap-Karte.
 * Anfang und Ende fehlen schon in den Daten, damit niemand die Wohnadresse erkennt.
 */

import * as leaflet from "../bibliotheken/leaflet/leaflet-src.esm.js";
import { html } from "./elemente.js";

const KARTENBILDER = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const QUELLE = '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';

export function hatStrecke(aktivitaet) {
  return Boolean(aktivitaet.strecke?.length);
}

export function streckenkarte(aktivitaet) {
  const flaeche = html("div", { class: "streckenkarte", role: "region", style: `--leuchtfarbe:var(--${aktivitaet.sport})`, "aria-label": `Strecke: ${aktivitaet.art}` });
  // Leaflet braucht die endgültige Größe, deshalb erst nach dem Einfügen in die Seite
  requestAnimationFrame(() => {
    if (!flaeche.isConnected) return;
    const karte = leaflet.map(flaeche, { scrollWheelZoom: false, attributionControl: false });
    leaflet.control.attribution({ prefix: false }).addTo(karte);
    leaflet.tileLayer(KARTENBILDER, { maxZoom: 19, attribution: QUELLE }).addTo(karte);
    const farbe = getComputedStyle(flaeche).getPropertyValue(`--${aktivitaet.sport}`);
    const linie = leaflet.polyline(aktivitaet.strecke, { color: farbe, weight: 5, lineJoin: "round" }).addTo(karte);
    karte.fitBounds(linie.getBounds(), { padding: [28, 28], animate: false });
  });
  return flaeche;
}
