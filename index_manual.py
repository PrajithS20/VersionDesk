"""Build the compositor corpus from the official Blender manual source."""

import json
import re
from pathlib import Path
from urllib.request import urlopen


CORPUS_FILE = Path(__file__).resolve().parent / "data" / "compositor.json"
VERSIONS = ("4.2", "4.5")
PAGES = ("filter/denoise", "filter/despeckle", "filter/blur/blur")
HEADINGS = {"Inputs", "Properties", "Outputs"}
SOURCE_ROOT = "https://projects.blender.org/blender/blender-manual/raw/branch"
MANUAL_ROOT = "https://docs.blender.org/manual/en"
ATTRIBUTION = "Blender Manual contributors, Creative Commons Attribution-ShareAlike 4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
REFERENCE = "reference"
OIDN_SOURCE = "https://raw.githubusercontent.com/RenderKit/oidn/v2.3.3/doc/api.md"
OIDN_SECTION = "https://github.com/RenderKit/oidn/blob/v2.3.3/doc/api.md#albedos"


def fetch(url: str) -> str:
    with urlopen(url, timeout=20) as response:
        return response.read().decode("utf-8").replace("\r\n", "\n")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def page_sections(source: str) -> tuple[str, dict[str, str]]:
    """Extract headings and prose from these pages' reStructuredText layout."""
    lines = source.splitlines()
    title_index = next(i for i, line in enumerate(lines) if re.fullmatch(r"\*{3,}", line)) + 1
    title = lines[title_index].strip()
    heading = "Overview"
    buckets: dict[str, list[str]] = {heading: []}
    in_directive = False

    for i, line in enumerate(lines[title_index + 2:], start=title_index + 2):
        if i + 1 < len(lines) and line and re.fullmatch(r"={3,}", lines[i + 1]):
            heading = line
            buckets[heading] = []
            in_directive = False
        elif line.startswith(".. "):
            in_directive = True
        elif in_directive and (not line or line[0].isspace()):
            continue
        elif not re.fullmatch(r"={3,}", line):
            in_directive = False
            buckets[heading].append(line)

    sections = {}
    for heading, content in buckets.items():
        if heading != "Overview" and heading not in HEADINGS:
            continue
        text = "\n".join(content).strip()
        text = re.sub(r"(?::[\w-]+:)?`([^`<>]+?)\s*<[^>]+>`_*", r"\1", text)
        text = re.sub(r"\*([^*\n]+)\*", r"\1", text)
        if text:
            sections[heading] = text
    if set(sections) != HEADINGS | {"Overview"}:
        raise ValueError(f"Unexpected manual sections for {title}: {', '.join(sections)}")
    return title, sections


def build_corpus() -> list[dict[str, str]]:
    chunks = []
    for version in VERSIONS:
        for page in PAGES:
            path = f"compositing/types/{page}"
            source_url = f"{SOURCE_ROOT}/blender-v{version}-release/manual/{path}.rst"
            title, sections = page_sections(fetch(source_url))
            for heading, text in sections.items():
                anchor = slug(title if heading == "Overview" else heading)
                chunks.append({
                    "version": version,
                    "title": f"{title} — {heading}",
                    "text": text,
                    "url": f"{MANUAL_ROOT}/{version}/{path}.html#{anchor}",
                    "source_url": source_url,
                    "attribution": ATTRIBUTION,
                    "license_url": LICENSE_URL,
                })
    oidn = fetch(OIDN_SOURCE)
    albedo = re.search(r"^#### Albedos\n\n(.+?)(?:\n\n|\Z)", oidn, re.M | re.S)
    if not albedo:
        raise ValueError("Missing Albedos introduction in the Open Image Denoise reference.")
    chunks.append({
        "version": REFERENCE,
        "title": "Open Image Denoise — Albedos",
        "topic": "albedo",
        "text": " ".join(albedo.group(1).split()),
        "url": OIDN_SECTION,
        "source_url": OIDN_SOURCE,
        "attribution": "Open Image Denoise contributors, Apache License 2.0",
        "license_url": "https://www.apache.org/licenses/LICENSE-2.0",
    })
    return chunks


if __name__ == "__main__":
    corpus = build_corpus()
    CORPUS_FILE.write_text(json.dumps(corpus, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Indexed {len(corpus) - 1} manual sections and one denoiser reference.")
