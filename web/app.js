const form = document.querySelector("#ask-form");
const question = document.querySelector("#question");
const version = document.querySelector("#version");
const askButton = document.querySelector("#ask-button");
const reply = document.querySelector("#reply");
const replyHeading = document.querySelector("#reply-heading");
const replyText = document.querySelector("#reply-text");
const followUp = document.querySelector("#follow-up");
const citations = document.querySelector("#citations");
const citationList = document.querySelector("#citation-list");
const status = document.querySelector("#status");

const headings = {
  answer: "Answer",
  clarify_version: "Blender version needed",
  abstain: "No documented answer found",
};

let lastQuestion = "";

function showReply(result) {
  replyHeading.textContent = headings[result.action] ?? "Request failed";
  replyText.textContent = result.text;
  followUp.hidden = result.action !== "clarify_version";

  citationList.replaceChildren();
  for (const citation of result.citations) {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = citation.url;
    link.textContent = citation.version
      ? `Blender ${citation.version} · ${citation.title}`
      : citation.title;
    item.append(link);
    citationList.append(item);
  }
  citations.hidden = result.citations.length === 0;
  reply.hidden = false;
  status.textContent = result.text;
}

question.addEventListener("input", () => question.setCustomValidity(""));

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (askButton.disabled) return;

  const text = question.value.trim();
  if (!text) {
    question.setCustomValidity("Enter a question about the Blender manual.");
    question.reportValidity();
    return;
  }

  lastQuestion = text;
  const payload = { question: text, version: version.value || null };
  askButton.disabled = true;
  askButton.textContent = "Searching…";
  reply.hidden = true;
  status.textContent = "Searching the manual.";

  try {
    const response = await fetch("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (response.status === 503) {
      const result = await response.json();
      showReply({ action: "error", text: result.detail, citations: [] });
      return;
    }
    if (!response.ok) throw new Error(`Request failed: ${response.status}`);
    showReply(await response.json());
  } catch {
    showReply({ action: "error", text: "The request failed. Please try again.", citations: [] });
  } finally {
    askButton.disabled = false;
    askButton.textContent = "Ask VersionDesk";
  }
});

for (const button of followUp.querySelectorAll("button")) {
  button.addEventListener("click", () => {
    question.value = lastQuestion;
    question.setCustomValidity("");
    version.value = button.dataset.version;
    form.requestSubmit();
  });
}

for (const button of document.querySelectorAll(".example-list button")) {
  button.addEventListener("click", () => {
    if (askButton.disabled) return;
    question.value = button.textContent.trim();
    question.setCustomValidity("");
    version.value = "";
    form.requestSubmit();
  });
}
