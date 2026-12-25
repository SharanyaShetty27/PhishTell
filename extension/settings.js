const DEFAULT_SERVER = "http://127.0.0.1:5000";

async function getServer() {
  const { server } = await chrome.storage.local.get("server");
  return server || DEFAULT_SERVER;
}
