const input = document.getElementById("server");
const status = document.getElementById("status");

getServer().then((server) => (input.value = server));

document.getElementById("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const { origin, protocol } = new URL(input.value);
  if (protocol !== "https:" && origin !== DEFAULT_SERVER) {
    status.textContent = "Use an https:// address.";
    return;
  }
  const allowed = await chrome.permissions.request({ origins: [`${origin}/*`] });
  if (allowed) {
    await chrome.storage.local.set({ server: origin });
    input.value = origin;
  }
  status.textContent = allowed ? "Saved." : "Permission is needed to use that address.";
});
