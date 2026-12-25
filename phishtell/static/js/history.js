import { $, make } from "./dom.js";

const KEY = "phishtell-recent";
const LIMIT = 8;

function read() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY));
    return Array.isArray(saved) ? saved : [];
  } catch {
    return []; // storage can be blocked or damaged, and the app works without it
  }
}

function write(items) {
  try {
    localStorage.setItem(KEY, JSON.stringify(items));
  } catch {
    /* nothing to do: history is only a convenience */
  }
}

export function remember({ input, level, label }) {
  const others = read().filter((item) => item.input !== input);
  write([{ input, level, label }, ...others].slice(0, LIMIT));
}

export function showHistory(onPick) {
  const items = read();
  $("recent").hidden = !items.length;
  $("history").replaceChildren(
    ...items.map((item) => {
      const button = make("button", { type: "button", class: item.level }, [
        make("span", { text: item.input }),
        make("b", { text: item.label }),
      ]);
      button.addEventListener("click", () => onPick(item.input));
      return make("li", {}, [button]);
    }),
  );
}

export function clearHistory() {
  write([]);
}
