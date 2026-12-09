import argparse
import json
import re
from pathlib import Path
from typing import Callable


SECTIONS_FILE = Path(__file__).resolve().parent / "data" / "sections.json"
TOP_K = 5
Section = dict[str, str]
RankedSections = list[tuple[float, Section]]
Retriever = Callable[[str, str], RankedSections]


def tokenize(text: str) -> set[str]:
    """Return the distinct lowercase words and numbers in the text."""
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def search(sections: list[Section], query: str, version: str) -> RankedSections:
    """Rank matching sections for one Blender version by shared tokens."""
    query_words = tokenize(query)
    matches = []

    for section in sections:
        if section["version"] != version:
            continue

        section_words = tokenize(f"{section['title']} {section['text']}")
        score = len(query_words & section_words)
        if score:
            matches.append((score, section))

    return sorted(matches, key=lambda match: match[0], reverse=True)[:TOP_K]


def main() -> None:
    sections = json.loads(SECTIONS_FILE.read_text(encoding="utf-8"))
    versions = sorted({section["version"] for section in sections})

    parser = argparse.ArgumentParser(description="Search a small set of Blender manual sections.")
    parser.add_argument("--version", choices=versions, required=True)
    parser.add_argument("query", help="Keyword or phrase to search for")
    args = parser.parse_args()

    matches = search(sections, args.query, args.version)
    if not matches:
        print(f"No keyword matches found for Blender {args.version}.")
        return

    for rank, (score, section) in enumerate(matches, start=1):
        print(f"{rank}. {section['title']} (Blender {args.version}, score {score})")
        print(f"   {section['text']}")
        print(f"   {section['url']}")


if __name__ == "__main__":
    main()
