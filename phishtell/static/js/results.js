import { make, meter } from "./dom.js";

function verdict(result) {
  return make("div", { class: `verdict ${result.level}` }, [
    make("h2", { text: result.label }),
    make("div", { class: "score", "aria-label": `Risk score ${result.score} out of 100` }, [
      make("span", { text: result.score }),
      make("small", { text: " / 100" }),
    ]),
    meter(result.score),
    make("p", { text: result.summary }),
    make("p", { class: "advice", text: result.advice }),
  ]);
}

function address(result) {
  const pieces = result.pieces.map(({ text, mark }) =>
    make("span", mark ? { text, class: mark } : { text }),
  );
  return make("div", { class: "address" }, [
    make("p", { class: "link" }, pieces),
    make("p", {}, [make("span", { text: "The real site is " }), make("strong", { text: result.real_site })]),
  ]);
}

function signList(title, signs) {
  if (!signs.length) {
    return null;
  }
  const items = signs.map((sign) =>
    make("li", {}, [
      make("strong", { text: sign.title }),
      make("span", { class: "points", text: `+${sign.points}` }),
      make("span", { text: sign.detail }),
    ]),
  );
  return make("div", { class: "block" }, [
    make("h3", { text: title }),
    make("ol", { class: "signs" }, items),
  ]);
}

function goodSigns(signs) {
  if (!signs.length) {
    return null;
  }
  return make("div", { class: "block" }, [
    make("h3", { text: "Good signs" }),
    make("ul", { class: "good" }, signs.map((text) => make("li", { text }))),
  ]);
}

function modelNote(model) {
  if (!model.counted) {
    return null; // the address was verified, so the model had no say
  }
  const words = {
    suspicious: "The address closely resembles phishing links it was trained on.",
    unsure: "The address has some patterns in common with phishing links.",
    ordinary: "The address looks like an ordinary one.",
  };
  const added = model.points ? ` (+${model.points})` : "";
  return make("div", { class: "block" }, [
    make("h3", { text: "What the machine learning model thinks" }),
    make("p", { text: words[model.verdict] + added }),
  ]);
}

const linkReasons = (result) => [
  signList("What we noticed", result.findings),
  goodSigns(result.good_signs),
  modelNote(result.model),
];

const columns = (left, right) =>
  make("div", { class: "columns" }, [make("div", {}, left), make("div", {}, right)]);

function linkReport(result) {
  return [
    `PhishTell result: ${result.label} (${result.score}/100)`,
    `Link: ${defang(result.input)}`,
    `Real site: ${defang(result.real_site)}`,
    ...result.findings.map((f) => `- ${f.title}: ${f.detail}`),
  ];
}

/** Break a link on purpose so nobody can tap it by accident in a shared report. */
const defang = (text) => text.replace(/^http/i, "hxxp").replaceAll(".", "[.]");

function actions(lines) {
  const copy = make("button", { type: "button", text: "Copy report" });
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(lines.join("\n"));
      copy.textContent = "Copied";
    } catch {
      copy.textContent = "Couldn't copy";
    }
    setTimeout(() => (copy.textContent = "Copy report"), 2000);
  });
  const print = make("button", { type: "button", text: "Print or save as PDF" });
  print.addEventListener("click", () => window.print());
  return make("div", { class: "row actions" }, [copy, print]);
}

export function showLinkResult(box, result) {
  box.replaceChildren(
    address(result),
    columns([verdict(result), actions(linkReport(result))], linkReasons(result)),
  );
}

export function showMessageResult(box, result) {
  const links = result.links.map((link, index) =>
    make("details", { class: `sublink ${link.level}`, ...(index === 0 && { open: "" }) }, [
      make("summary", {}, [make("span", { text: link.input }), make("b", { text: link.label })]),
      make("div", { class: "body" }, [address(link), ...linkReasons(link)]),
    ]),
  );
  const linkBlock = make("div", { class: "block" }, [
    make("h3", { text: links.length ? "Links in this message" : "No links in this message" }),
    ...links,
  ]);
  const report = [
    `PhishTell result: ${result.label} (${result.score}/100)`,
    ...result.wording.map((s) => `- ${s.title}: “${s.evidence}”`),
    ...result.links.flatMap(linkReport),
  ];
  box.replaceChildren(
    columns(
      [verdict(result), actions(report)],
      [signList("How it's worded", result.wording), linkBlock],
    ),
  );
}

/** A payment QR code isn't a website, so it gets its own explanation. */
export function showPaymentCode(box, code) {
  const details = new URLSearchParams(code.slice(code.indexOf("?") + 1));
  const amount = details.get("am");
  const warning = make("div", { class: "verdict medium" }, [
    make("h2", { text: "This is a payment code" }),
    make("p", { text: "Scanning it sends money. You never scan a code or enter a UPI PIN to receive money." }),
  ]);
  const payee = make("div", { class: "address payee" }, [
    make("p", { text: `Pays: ${details.get("pn") || "no name given"}` }),
    make("p", { text: `UPI ID: ${details.get("pa") || "missing"}` }),
    amount && make("p", { text: `Amount: ₹${amount}` }),
  ]);
  const note = make("p", { class: "block advice", text: "The name in a code can be anything. Trust the name your UPI app shows before you pay." });
  box.replaceChildren(columns([warning], [payee, note]));
}
