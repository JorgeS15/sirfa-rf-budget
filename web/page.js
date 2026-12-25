// Runs the Streamlit app in the browser with stlite (Python compiled to WebAssembly).
import { mount } from "./stlite/stlite.js";

const TEXT = {
  en: {
    boards: "Boards in 3D", simulator: "Simulator", budget: "RF budget", loading: "Loading the tool…",
    first: "The calculations run in your browser, with Python. The first visit takes longer because it downloads Python and its libraries.",
    failed: "The tool could not start. Reload the page to try again.", other: "PT", label: "Mudar para português",
  },
  pt: {
    boards: "Placas em 3D", simulator: "Simulador", budget: "Balanço RF", loading: "A carregar a ferramenta…",
    first: "Os cálculos correm no teu browser, em Python. A primeira visita demora mais, porque descarrega o Python e as bibliotecas.",
    failed: "A ferramenta não arrancou. Recarrega a página para tentar outra vez.", other: "EN", label: "Switch to English",
  },
};
const status = document.getElementById("status");
const button = document.getElementById("lang");

// The choice is shared with the other SIRFA pages
const LANG_KEY = "sirfa-lang";
const saved = () => { try { return localStorage.getItem(LANG_KEY); } catch { return null; } };
const params = new URLSearchParams(location.search);
let lang = (params.get("lang") ?? saved()) === "pt" ? "pt" : "en";

function showLanguage() {
  const t = TEXT[lang];
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-t]").forEach((e) => { e.textContent = t[e.dataset.t]; });
  button.textContent = t.other;
  button.lang = lang === "en" ? "pt" : "en";
  button.setAttribute("aria-label", t.label);
}

// The app has its own language control, hidden here: clicking it changes the language without a restart
function applyToApp() {
  const options = document.querySelectorAll("#app .st-key-idioma input[type=radio]");
  const wanted = options[lang === "pt" ? 1 : 0];
  if (wanted && !wanted.checked) wanted.click();
}

button.addEventListener("click", () => {
  lang = lang === "en" ? "pt" : "en";
  try { localStorage.setItem(LANG_KEY, lang); } catch { /* private window: the choice is not kept */ }
  showLanguage();
  applyToApp();
});
showLanguage();

// A direct address (…/balanco) opens that page: the app is told which one and Streamlit writes the address again
const folder = new URL("./", import.meta.url);
const page = location.pathname.slice(folder.pathname.length);
if (page) history.replaceState(null, "", folder.pathname + location.search);

try {
  const { requirements, files } = await (await fetch(new URL("app.json", folder))).json();
  mount({
    entrypoint: "app.py",
    requirements,
    files: Object.fromEntries(Object.entries(files).map(([name, data]) => [name, { data }])),
    basePath: folder.pathname,
    env: { SIRFA_LANG: lang, SIRFA_PAGINA: page },
    idbfsMountpoints: ["/presets"], // the presets of the user stay in the browser
    streamlitConfig: {
      "global.disableWidgetStateDuplicationWarning": true, // see .streamlit/config.toml
      "theme.primaryColor": "#0b6b52",
      "client.toolbarMode": "minimal",
    },
    disableDocumentStyles: true,
  }, document.getElementById("app"));
} catch (error) {
  console.error(error);
  status.firstElementChild.textContent = TEXT[lang].failed;
}

// stlite gives the menu links an internal address: set the real one before a link is opened in a new tab or copied
for (const type of ["pointerdown", "contextmenu", "focusin"]) {
  document.addEventListener(type, (event) => {
    const link = event.target.closest?.("a[href]");
    if (link?.hostname === "stlite.invalid") link.href = location.origin + link.pathname;
  }, true);
}

// Ready when the page has a title: hide the message and apply a language chosen while loading
const ready = new MutationObserver(() => {
  if (!document.querySelector("#app h1")) return;
  ready.disconnect();
  status.hidden = true;
  applyToApp();
});
ready.observe(document.getElementById("app"), { childList: true, subtree: true });
