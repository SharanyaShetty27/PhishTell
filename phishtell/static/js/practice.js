import { $, make } from "./dom.js";

const quiz = $("quiz");
let questions = [];
let position = 0;
let correct = 0;

function show(...nodes) {
  quiz.replaceChildren(...nodes);
}

function button(text, style, action) {
  const node = make("button", { type: "button", text, class: style });
  node.addEventListener("click", action);
  return node;
}

function ask() {
  const question = questions[position];
  const choose = (saidPhishing) => answer(question, saidPhishing);
  show(
    make("p", { class: "quiet", text: `Question ${position + 1} of ${questions.length}` }),
    make("h2", { text: question.from }),
    make("p", { class: "quiz-link", text: question.link }),
    make("div", { class: "row" }, [
      button("Looks genuine", "", () => choose(false)),
      button("Looks like a scam", "", () => choose(true)),
    ]),
  );
}

function answer(question, saidPhishing) {
  const right = saidPhishing === question.phishing;
  correct += right;
  const last = position === questions.length - 1;
  const next = button(last ? "See my score" : "Next question", "primary", () => {
    position += 1;
    last ? finish() : ask();
  });
  show(
    make("p", { class: "quiet", text: `Question ${position + 1} of ${questions.length}` }),
    make("p", { class: "quiz-link", text: question.link }),
    make("div", { class: `answer ${right ? "low" : "high"}` }, [
      make("h2", { text: `${right ? "Right" : "Not quite"}: ${question.phishing ? "it's a scam" : "it's genuine"}` }),
      make("p", { text: question.why }),
    ]),
    next,
  );
  next.focus();
}

function finish() {
  const all = correct === questions.length;
  show(
    make("h2", { text: `You got ${correct} out of ${questions.length}` }),
    make("p", {
      class: "answer",
      text: all
        ? "Every one right. Share this with someone who gets a lot of forwards."
        : "The trick that catches most people is reading the site name from the end. Try again.",
    }),
    button("Start again", "primary", start),
  );
}

function start() {
  position = 0;
  correct = 0;
  questions.sort(() => Math.random() - 0.5);
  ask();
}

try {
  const response = await fetch("/api/practice");
  if (!response.ok) {
    throw new Error();
  }
  questions = await response.json();
  start();
} catch {
  show(make("p", { text: "The quiz couldn't load. Please refresh the page." }));
}
