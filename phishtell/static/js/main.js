import { checkLink, checkMessage } from "./api.js";
import { $ } from "./dom.js";
import { clearHistory, remember, showHistory } from "./history.js";
import { readCode } from "./qr.js";
import { showLinkResult, showMessageResult, showPaymentCode } from "./results.js";

const EXAMPLE_MESSAGE =
  "Dear customer, your SBI YONO account will be blocked today. Update your PAN card " +
  "immediately at http://sbi-yono-kyc.top/update to avoid suspension.";

const result = $("result");
let latest = 0; // ignores a slow reply if a newer check has started

async function run(work, show) {
  const mine = ++latest;
  $("error").hidden = true;
  result.hidden = true;
  $("status").textContent = "Checking…";
  try {
    const data = await work();
    if (mine !== latest) {
      return;
    }
    show(data);
    document.body.classList.add("checked"); // shrinks the yellow band to a strip
    result.hidden = false;
    result.focus({ preventScroll: true });
    result.scrollIntoView({ block: "nearest" });
  } catch (error) {
    if (mine === latest) {
      $("error").textContent = error.message;
      $("error").hidden = false;
    }
  } finally {
    if (mine === latest) {
      $("status").textContent = "";
    }
  }
}

function runLink(url) {
  selectTab("link");
  $("link-input").value = url;
  return run(
    () => checkLink(url),
    (data) => {
      showLinkResult(result, data);
      remember(data);
      showHistory(runLink);
    },
  );
}

/* ---- Tabs ---- */
const tabs = [...document.querySelectorAll("[role=tab]")];

function selectTab(name) {
  for (const tab of tabs) {
    const chosen = tab.id === `tab-${name}`;
    tab.setAttribute("aria-selected", chosen);
    tab.tabIndex = chosen ? 0 : -1;
    $(tab.getAttribute("aria-controls")).hidden = !chosen;
  }
}
tabs.forEach((tab, index) => {
  tab.addEventListener("click", () => {
    selectTab(tab.id.replace("tab-", ""));
    result.hidden = true;
    $("error").hidden = true;
  });
  tab.addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (step) {
      const next = tabs[(index + step + tabs.length) % tabs.length];
      next.focus();
      next.click();
    }
  });
});

/* ---- Link ---- */
$("pane-link").addEventListener("submit", (event) => {
  event.preventDefault();
  runLink($("link-input").value);
});
document.querySelectorAll("[data-example]").forEach((button) => {
  button.addEventListener("click", () => runLink(button.dataset.example));
});

/* ---- Message ---- */
$("pane-message").addEventListener("submit", (event) => {
  event.preventDefault();
  run(
    () => checkMessage($("message-input").value),
    (data) => showMessageResult(result, data),
  );
});
$("message-example").addEventListener("click", () => {
  $("message-input").value = EXAMPLE_MESSAGE;
  $("pane-message").requestSubmit();
});

/* ---- QR code ---- */
async function runPicture(file) {
  if (!file?.type.startsWith("image/")) {
    return;
  }
  selectTab("qr");
  let code = null;
  await run(
    async () => {
      code = await readCode(file).catch(() => null);
      if (!code) {
        throw new Error("We couldn't find a QR code in that picture. Try a closer, sharper one.");
      }
      return code.toLowerCase().startsWith("upi:") ? null : checkLink(code);
    },
    (data) => (data ? showLinkResult(result, data) : showPaymentCode(result, code)),
  );
}
$("qr-input").addEventListener("change", (event) => {
  runPicture(event.target.files[0]);
  event.target.value = ""; // lets the same picture be chosen again
});
$("pane-qr").addEventListener("submit", (event) => event.preventDefault());
const drop = $("qr-drop");
drop.addEventListener("dragover", (event) => {
  event.preventDefault();
  drop.classList.add("over");
});
drop.addEventListener("dragleave", () => drop.classList.remove("over"));
drop.addEventListener("drop", (event) => {
  event.preventDefault();
  drop.classList.remove("over");
  runPicture(event.dataTransfer.files[0]);
});
document.addEventListener("paste", (event) => {
  const picture = [...event.clipboardData.files].find((file) => file.type.startsWith("image/"));
  if (picture) {
    runPicture(picture);
  }
});

/* ---- Recent checks ---- */
$("clear-history").addEventListener("click", () => {
  clearHistory();
  showHistory(runLink);
});
showHistory(runLink);

/* The browser extension opens /#check=<link>. The part after # is never sent to the server. */
function checkFromAddress() {
  if (!location.hash.startsWith("#check=")) {
    return;
  }
  let shared = "";
  try {
    shared = decodeURIComponent(location.hash.slice(7));
  } catch {
    /* a damaged address: show the normal page */
  }
  history.replaceState(null, "", location.pathname);
  if (shared) {
    runLink(shared);
  }
}
addEventListener("hashchange", checkFromAddress);
checkFromAddress();
