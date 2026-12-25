/** Send something to be checked. Rejects with a message that can be shown to the user. */
async function post(path, body) {
  let response;
  try {
    response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("We couldn't reach PhishTell. Check your connection and try again.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || "Something went wrong. Please try again.");
  }
  return data;
}

export const checkLink = (url) => post("/api/scan", { url });
export const checkMessage = (text) => post("/api/scan-message", { text });
