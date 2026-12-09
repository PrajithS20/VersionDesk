import argparse
import json
import re
from dataclasses import dataclass
from functools import partial

from retrieval import METHODS, RetrievalIndex
from search import SECTIONS_FILE, Retriever, Section, search


@dataclass(frozen=True)
class AnswerRule:
    pattern: str
    answer: str
    heading: str


@dataclass(frozen=True)
class Reply:
    action: str
    text: str
    sources: tuple[str, ...] = ()


# These rules describe the questions we can support with the local summaries.
# Each answer still needs its supporting heading in the retrieved results.
RULES = (
    AnswerRule(
        r"\bwhat (?:does (?:the )?denoise node do|is (?:the )?denoise node (?:used )?for)"
        r"(?: in blender \d+\.\d+(?:\.\d+)?)?[?.!\s]*$",
        "The compositor’s Denoise Node uses Open Image Denoise to reduce grain in rendered images. "
        "This can let you render with fewer samples.",
        "Overview",
    ),
    AnswerRule(
        r"\bhdr\b.*\b(preserve|keep|do)\b|\b(preserve|keep|leave)\b.*\bhdr\b",
        "HDR preserves color values outside the 0–1 range.",
        "hdr",
    ),
    AnswerRule(
        r"\b(where|which (section|socket|input)|inputs or properties)\b.*\bhdr\b"
        r"|\bhdr\b.*\b(where|which (section|socket|input)|inputs or properties)\b",
        "HDR appears under {heading}.",
        "hdr",
    ),
    AnswerRule(
        r"\b(setting|enable|access|expose|reveals?|get)\b.*\bdenoising (normal|albedo)\b"
        r"|\bdenoising (normal|albedo)\b.*\b(setting|enable|access|expose|get)\b"
        r"|\bwhat setting exposes both passes\b",
        "In Cycles, enable Denoising Data to get the Denoising Normal and Denoising Albedo passes.",
        "cycles",
    ),
    AnswerRule(
        r"\b(mandatory|required|have to|optional|disconnected)\b.*\b(normal|albedo)\b"
        r"|\b(normal|albedo)\b.*\b(mandatory|required|optional|disconnected)\b",
        "The Normal and Albedo inputs are optional.",
        "Inputs",
    ),
    AnswerRule(
        r"\bwhy (would|should|do) i connect\b.*\b(normal|albedo)\b"
        r"|\bbenefit\b.*\bpasses?\b|\bwhich optional passes\b.*\b(preserve|retain)\b.*\bdetail\b",
        "The optional Normal and Albedo passes help preserve detail.",
        "Inputs",
    ),
    AnswerRule(
        r"\b(where|which|what)\b.*\b(noisy|grainy|main picture)\b"
        r"|\bwhat goes into\b.*\bimage\b",
        "Connect the noisy image or render to the Image input.",
        "Inputs",
    ),
    AnswerRule(
        r"\b(options|choices|modes|none)\b.*\bprefilter\b"
        r"|\bprefilter\b.*\b(options|choices|modes|none)\b",
        "The Prefilter options are None, Fast, and Accurate.",
        "Properties",
    ),
    AnswerRule(
        r"\b(what|how)\b.*\baccurate\b.*\bbefore denoising\b",
        "Accurate prefilters the input passes before denoising.",
        "Properties",
    ),
    AnswerRule(
        r"\btradeoff\b.*\baccurate\b.*\bfast\b"
        r"|\bwhich prefilter\b.*\b(more detail|processing time)\b",
        "Accurate generally preserves more detail than Fast, with longer processing time.",
        "Properties",
    ),
)


def respond(
    sections: list[Section],
    question: str,
    version: str | None = None,
    *,
    retrieve: Retriever | None = None,
) -> Reply:
    if retrieve is None:
        retrieve = partial(search, sections)
    versions = sorted({section["version"] for section in sections})
    abstention = Reply("abstain", "I couldn't find an answer in the Blender manual sections I searched.")
    if version is None:
        mentioned_version = re.search(r"\bblender\s+(\d+\.\d+)(?:\.\d+)?\b", question, re.IGNORECASE)
        if mentioned_version:
            version = mentioned_version.group(1)
    if version is not None and version not in versions:
        return abstention

    rule = next((rule for rule in RULES if re.search(rule.pattern, question, re.IGNORECASE)), None)
    term = definition_term(question) if rule is None else None
    if rule is None and term is None:
        return abstention

    answers = {}
    source_urls = []
    for candidate in [version] if version is not None else versions:
        for _, section in retrieve(question, candidate):
            answer = section_answer(section, rule, term)
            if answer:
                answers[candidate] = answer
                source_urls.append(section["url"])
                break

    if not answers:
        return abstention
    if version is None and (len(answers) != len(versions) or len(set(answers.values())) > 1):
        return Reply("clarify_version", f"Which Blender version are you using ({' or '.join(versions)})?")
    return Reply("answer", next(iter(answers.values())), tuple(source_urls))


def definition_term(question: str) -> str | None:
    match = re.fullmatch(
        r"(?:what is (?:the )?([a-z ]+?)|define ([a-z ]+?)|what does ([a-z ]+?) mean"
        r"|([a-z ]+?)[, ]+what is it)"
        r"(?: in blender \d+\.\d+(?:\.\d+)?)?[?.!\s]*",
        question.strip().casefold(),
    )
    if not match:
        return None
    term = next(part.strip() for part in match.groups() if part)
    return term.removesuffix(" pass").removesuffix(" input")


def section_answer(section: Section, rule: AnswerRule | None, term: str | None) -> str | None:
    if rule is None:
        for line in section["text"].splitlines():
            label, separator, definition = line.partition(": ")
            if separator and label.casefold() == term:
                return definition
        return None

    if not section["title"].startswith("Denoise Node — "):
        return None
    heading = section["title"].rsplit(" — ", 1)[-1]
    if rule.heading == "hdr":
        supported = re.search(r"\bhdr\b", section["text"], re.IGNORECASE)
    elif rule.heading == "cycles":
        supported = "Denoising Data" in section["text"]
    else:
        supported = heading == rule.heading
    return rule.answer.format(heading=heading) if supported else None


def main() -> None:
    sections = json.loads(SECTIONS_FILE.read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description="Ask a question about the Blender Denoise node.")
    parser.add_argument("--version", choices=sorted({section["version"] for section in sections}))
    parser.add_argument("--method", choices=METHODS, default="keyword")
    parser.add_argument("question")
    args = parser.parse_args()
    retrieve = RetrievalIndex(sections).retriever(args.method)
    reply = respond(sections, args.question, args.version, retrieve=retrieve)
    print(reply.text)
    for url in reply.sources:
        print(url)


if __name__ == "__main__":
    main()
