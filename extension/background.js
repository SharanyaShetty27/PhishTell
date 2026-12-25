importScripts("settings.js");

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "check-link",
    title: "Check this link with PhishTell",
    contexts: ["link"],
  });
});

chrome.contextMenus.onClicked.addListener(async (info) => {
  // The part after # stays in the browser, so the link never appears in server logs.
  const server = await getServer();
  chrome.tabs.create({ url: `${server}/#check=${encodeURIComponent(info.linkUrl)}` });
});
