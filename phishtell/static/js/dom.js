export const $ = (id) => document.getElementById(id);

/** Make an element. Text is added as text, never as HTML, so a link can't inject code. */
export function make(tag, options = {}, children = []) {
  const { text, ...attributes } = options;
  const node = document.createElement(tag);
  if (text !== undefined) {
    node.textContent = text;
  }
  for (const [name, value] of Object.entries(attributes)) {
    node.setAttribute(name, value);
  }
  node.append(...children.filter(Boolean));
  return node;
}

export function meter(score) {
  const namespace = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(namespace, "svg");
  svg.setAttribute("viewBox", "0 0 100 8");
  svg.setAttribute("preserveAspectRatio", "none");
  svg.setAttribute("class", "meter");
  svg.setAttribute("aria-hidden", "true");
  for (const [name, width] of [["track", 100], ["fill", score]]) {
    const bar = document.createElementNS(namespace, "rect");
    bar.setAttribute("class", name);
    bar.setAttribute("width", width);
    bar.setAttribute("height", 8);
    svg.append(bar);
  }
  return svg;
}
