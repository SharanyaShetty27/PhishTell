const $ = (id) => document.getElementById(id);

async function checkPage() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!/^https?:/.test(tab?.url || "")) {
    $("title").textContent = "Nothing to check here";
    $("summary").textContent = "Open a website first.";
    return;
  }
  const server = await getServer();
  let reply;
  try {
    reply = await fetch(`${server}/api/scan`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: tab.url.slice(0, 2048) }),
    });
  } catch {
    $("title").textContent = "Can't reach PhishTell";
    $("summary").textContent = `Is it running at ${server}? You can change the address in this extension's options.`;
    return;
  }
  const result = await reply.json();
  if (!reply.ok) {
    $("title").textContent = "Couldn't check this page";
    $("summary").textContent = result.error;
    return;
  }
  document.body.className = result.level;
  $("title").textContent = result.label;
  $("site").textContent = `You are on ${result.real_site}`;
  $("summary").textContent = result.summary;
  for (const finding of result.findings.slice(0, 3)) {
    const item = document.createElement("li");
    item.textContent = finding.title;
    $("findings").append(item);
  }
  $("more").href = `${server}/#check=${encodeURIComponent(tab.url)}`;
  $("more").hidden = false;
}

checkPage();
