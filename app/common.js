"use strict";

const $ = id => document.getElementById(id);

/* Instrument Serif and Instrument Sans (SIL Open Font Licence). Added from here so a page with no
   internet still draws at once, in the system fonts named in common.css. */
document.head.append(Object.assign(document.createElement("link"), { rel: "stylesheet",
  href: "https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600;700&family=Instrument+Serif:ital@0;1&display=swap" }));

function el(tag, props, ...children) {
  const node = document.createElement(tag);
  Object.assign(node, props || {});
  node.append(...children.flat().filter(c => c !== null && c !== undefined && c !== false));
  return node;
}

async function api(path, payload) {
  const options = payload === undefined ? {} :
    { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) };
  const response = await fetch(path, options);
  const body = await response.json();
  if (response.status === 401 && path !== "/api/login" && window.onSignedOut) window.onSignedOut();
  if (!response.ok) throw Object.assign(new Error(body.error || response.statusText), { status: response.status });
  return body;
}

function say(message) {
  $("problem").textContent = message || "";
  $("problem").hidden = !message;
}

let draw = null, offline = false, source = () => "/api/state";
let offlineText = "No answer from TN RoadSOS. Is it still running on the computer?";

async function refresh() {
  try {
    const state = await api(source());
    if (offline) say("");
    offline = false;
    draw(state);
  } catch (e) {
    offline = true;
    say(offlineText);
  }
}

/* Polls once a second. render() decides what actually needs redrawing. */
function watch(render, path) {
  draw = render;
  if (path) source = path;
  const again = async () => { await refresh(); setTimeout(again, 1000); };
  again();
}

/* True the first time, and whenever the value differs from last time. */
const seen = {};
function changed(key, value) {
  const text = JSON.stringify(value);
  if (seen[key] === text) return false;
  seen[key] = text;
  return true;
}

async function act(path, payload) {
  try {
    say("");
    const result = await api(path, payload);
    await refresh();
    return result;
  } catch (e) {
    say(e.message);
    return null;
  }
}

/* The map and places hardly change, so keep a copy for when the network drops. */
async function kept(path) {
  try {
    const value = await api(path);
    try { localStorage.setItem(path, JSON.stringify(value)); } catch (e) { /* full or blocked */ }
    return value;
  } catch (e) {
    let copy = null;
    try { copy = localStorage.getItem(path); } catch (ignored) { /* blocked */ }
    if (copy) return JSON.parse(copy);
    throw e;
  }
}

/* Only as many of the three questions as the destination needs. */
function nextQuestion(answers) {
  if (!("breathing" in answers)) return "breathing";
  if (answers.breathing !== "no") return null;
  if (!("head" in answers)) return "head";
  if (answers.head !== "no") return null;
  return "bone" in answers ? null : "bone";
}

function km(a, b) {
  const rad = d => d * Math.PI / 180;
  const s = Math.sin(rad(b.lat - a.lat) / 2) ** 2 +
    Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(rad(b.lon - a.lon) / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(s));
}

/* Same assumption as the server: road = 1.4 x straight line, 25 km/h. */
const driveMinutes = distance => Math.max(1, Math.round(distance * 1.4 / 25 * 60));
const usable = p => p.kind !== "hospital" || !["specialist", "closed", "small"].some(f => p.flags.includes(f));
const nearest = (places, at, kind, count) => places.filter(p => p.kind === kind && usable(p))
  .map(p => ({ ...p, km: km(at, p) })).sort((a, b) => a.km - b.km).slice(0, count);
const directions = p => "https://www.google.com/maps/dir/?api=1&destination=" + p.lat + "," + p.lon;
const dial = phone => "tel:" + phone.replace(/[^\d+]/g, "");

/* One element per recording, reused, so redrawing the page does not restart it. */
const players = {};
function player(incident, item) {
  // The report time keeps a new incident from reusing an old one's player after a reset.
  const url = "/media/" + incident.id + "/" + item.file + "?v=" + incident.events[0].t;
  if (!players[url]) players[url] = el("div", {},
    item.kind === "image" ? el("img", { src: url, alt: "Photo from the scene", className: "recording" }) :
    el(item.kind === "video" ? "video" : "audio",
      { controls: true, preload: "metadata", playsInline: true, src: url, className: "recording" }),
    el("a", { href: url, download: "", className: "small", textContent: "Save the file if it does not play" }));
  return players[url];
}

function recordings(incident) {
  if (!(incident.media || []).length) return null;
  return el("div", {}, el("h3", { textContent: "From the scene" }),
    incident.media.map(item => player(incident, item)),
    el("p", { className: "small soft",
      textContent: "Sent by whoever is there. Not checked; faces and voices are not hidden." }));
}

const whole = minutes => Math.max(1, Math.round(minutes));

/* The chosen hospital. */
function board(door, heading, minutesText, waiting) {
  return el("div", { className: waiting ? "board waiting" : "board" },
    el("div", { className: "board-head", textContent: heading }),
    el("div", { className: "board-row" },
      el("div", { className: "board-name", textContent: door.name }),
      el("div", { className: "board-min", textContent: minutesText || whole(door.minutes) + " min" })));
}

const SOURCE = {
  camera: "CCTV", highway_camera: "Highway camera", bystander: "Public report", "112": "112 call"
};
const PRIORITY = { high: "High", medium: "Medium", low: "Low" };
const BUTTON = (text, cls, onClick) =>
  Object.assign(el("button", { className: cls || "", textContent: text, type: "button" }), { onclick: onClick });
const clock = seconds => new Date(seconds * 1000).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
const STATUS = {
  alert: "Needs a person to check", confirmed: "Waiting for answers", asking: "Asking hospital",
  accepted: "Hospital accepted", arrived: "Arrived", rejected: "False alarm", no_hospital: "Call 108"
};
const CATEGORY = {
  airway_bleeding: "Breathing or bleeding", head: "Head injury", fracture: "Broken bone",
  unsure: "Not sure"
};
const status = s => el("span", { className: "status " + s, textContent: STATUS[s] || s });
const OPEN = ["alert", "confirmed", "asking", "accepted", "no_hospital"];
