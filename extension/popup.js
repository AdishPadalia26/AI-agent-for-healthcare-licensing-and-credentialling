const APP = "http://localhost:3000";
const $ = (id) => document.getElementById(id);
const say = (text, err) => { $("status").textContent = text; $("status").className = err ? "err" : ""; };

async function activeTab() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  return tab;
}

async function init() {
  const tab = await activeTab();
  if (/\.pdf($|[?#])/i.test(tab?.url || "")) {
    // Chrome's PDF viewer cannot be scripted, so hand off to the app.
    $("fill").style.display = "none";
    $("pdf").style.display = "block";
    say("PDFs can't be filled in the tab.");
    $("pdf").onclick = () => chrome.tabs.create({ url: `${APP}/upload` });
  }
}

$("fill").onclick = async () => {
  $("fill").disabled = true;
  say("Reading form...");
  try {
    const tab = await activeTab();
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["content.js"] });
    const fields = await chrome.tabs.sendMessage(tab.id, { type: "formai-collect" });
    if (!fields || !fields.length) return say("No fillable fields found on this page.", true);

    say("Asking FormAI...");
    // Fetched from the extension page: host_permissions bypasses CORS and sends the app's session cookie.
    let res;
    try {
      res = await fetch(`${APP}/api/backend/extension/map`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fields }),
      });
    } catch {
      return say("Can't reach FormAI at localhost:3000.", true);
    }
    if (res.status === 401) return say("Sign in to FormAI at localhost:3000 first.", true);
    const body = await res.json().catch(() => ({}));
    if (!res.ok) return say(body.error || `Error ${res.status}`, true);

    const out = await chrome.tabs.sendMessage(tab.id, { type: "formai-apply", results: body.results });
    say(`Filled ${out.filled} of ${fields.length} fields`);
  } catch (e) {
    say("Can't access this page (use a normal http/https page).", true);
  } finally {
    $("fill").disabled = false;
  }
};

init();
