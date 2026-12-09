"""Build the searchable snapshot from Blender's pinned English manual sources."""

import argparse
from collections import Counter
import gzip
import io
import json
from pathlib import Path
import subprocess
import tempfile
import textwrap
from urllib.parse import quote

from index_manual import ATTRIBUTION, CORPUS_FILE, LICENSE_URL, MANUAL_ROOT, REFERENCE


ROOT = Path(__file__).resolve().parent
FULL_CORPUS_FILE = ROOT / "data" / "manual.json.gz"
SOURCE_CACHE = ROOT / "data" / ".manual-cache"
REPOSITORY = "https://projects.blender.org/blender/blender-manual"
REVISIONS = {
    "4.2": "1bccf29bf87b081c1e2cd539ccca34696b2f1ba0",
    "4.5": "c2b171709bbca119846f1cd8cda70ad719cf6296",
}
SPARSE_PATHS = (
    "/LICENSE", "/requirements.txt", "/manual/conf.py", "/manual/**/*.rst", "/manual/**/*.inc",
    "/manual/**/*.txt", "/build_files/extensions/**",
)
CHUNK_LIMIT = 1350


def git(*args: str, cwd: Path | None = None, stdin: str | None = None) -> str:
    result = subprocess.run(
        ["git", "-c", "core.longpaths=true", "-c", "core.autocrlf=false", *args],
        cwd=cwd, input=stdin, check=True, text=True, stdout=subprocess.PIPE,
    )
    return result.stdout.strip()


def checkout(cache: Path, version: str, revision: str) -> Path:
    repo = cache / version
    if not (repo / ".git").exists():
        git("clone", "--depth", "1", "--filter=blob:none", "--no-checkout", "--branch",
            f"blender-v{version}-release", f"{REPOSITORY}.git", str(repo))
    current = git("rev-parse", "HEAD", cwd=repo)
    if current != revision:
        git("fetch", "--depth", "1", "origin", revision, cwd=repo)
    git("sparse-checkout", "set", "--no-cone", "--stdin", cwd=repo,
        stdin="\n".join(SPARSE_PATHS) + "\n")
    git("checkout", "--detach", revision, cwd=repo)
    return repo / "manual"


def section_blocks(section):
    """Read prose, retaining the label and indentation of definition-list entries."""
    from docutils import nodes
    from sphinx import addnodes

    ignored = (nodes.title, nodes.section, nodes.target, nodes.comment, nodes.raw,
               nodes.system_message, nodes.image, addnodes.index, addnodes.toctree)
    for child in section.children:
        if isinstance(child, ignored):
            continue
        if isinstance(child, nodes.definition_list):
            for item in child.children:
                term = item.next_node(nodes.term)
                definition = item.next_node(nodes.definition)
                if term is not None and definition is not None:
                    yield f"{term.astext()}\n{textwrap.indent(definition.astext().strip(), '   ')}"
        elif text := child.astext().strip():
            yield text


def chunks(blocks, limit: int = CHUNK_LIMIT):
    pending = ""
    for block in blocks:
        pieces = [block] if len(block) <= limit else textwrap.wrap(
            block, width=limit, replace_whitespace=False, break_on_hyphens=False,
        )
        for piece in pieces:
            if pending and len(pending) + len(piece) + 2 > limit:
                yield pending
                pending = ""
            pending = f"{pending}\n\n{piece}" if pending else piece
    if pending:
        yield pending


def read_manual(src: Path, version: str, revision: str) -> tuple[list[dict], dict]:
    from docutils import nodes
    from sphinx.application import Sphinx

    with tempfile.TemporaryDirectory(prefix="sphinx-", dir=src.parent) as build:
        output = Path(build)
        warnings = io.StringIO()
        app = Sphinx(
            str(src), str(src), str(output / "out"), str(output / "trees"), "dummy",
            confoverrides={"intersphinx_mapping": {}, "locale_dirs": [], "html_theme": "basic"},
            status=io.StringIO(), warning=warnings, freshenv=True,
        )
        app.build()
        (src.parent / "index-build.log").write_text(warnings.getvalue(), encoding="utf-8")
        if app.statuscode:
            raise RuntimeError(f"Blender {version} could not be parsed. See {src.parent / 'index-build.log'}.")

        passages = []
        pages = Counter()
        for name in sorted(app.env.found_docs):
            tree = app.env.get_doctree(name)
            title = app.env.titles[name].astext()
            path = quote(name, safe="/")
            for section in tree.findall(nodes.section):
                heading = next((node.astext() for node in section.children if isinstance(node, nodes.title)),
                               title)
                label = "Overview" if heading == title else heading
                ids = section["ids"]
                anchor = f"#{quote(ids[0], safe='')}" if ids else ""
                for text in chunks(section_blocks(section)):
                    pages[name] += 1
                    passages.append({
                        "version": version,
                        "title": f"{title} — {label}",
                        "text": text,
                        "url": f"{MANUAL_ROOT}/{version}/{path}.html{anchor}",
                        "source_url": f"{REPOSITORY}/src/commit/{revision}/manual/{path}.rst",
                    })
        if not pages:
            raise RuntimeError(f"No Blender {version} manual pages produced searchable text.")
        metadata = {
            "revision": revision,
            "source_pages": len(app.env.found_docs),
            "indexed_pages": len(pages),
            "passages": len(passages),
        }
        return passages, metadata


def build(cache: Path, output: Path) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    snapshot = {"attribution": ATTRIBUTION, "license_url": LICENSE_URL, "versions": {}, "sections": []}
    for version, revision in REVISIONS.items():
        src = checkout(cache, version, revision)
        sections, metadata = read_manual(src, version, revision)
        snapshot["sections"].extend(sections)
        snapshot["versions"][version] = metadata
        print(f"Blender {version}: {metadata['indexed_pages']}/{metadata['source_pages']} pages, "
              f"{len(sections)} passages.", flush=True)
    references = json.loads(CORPUS_FILE.read_text(encoding="utf-8"))
    snapshot["sections"].extend(section for section in references if section["version"] == REFERENCE)

    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as file:
        temp = Path(file.name)
    try:
        payload = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        temp.write_bytes(gzip.compress(payload, mtime=0))
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)
    print(f"Saved {output} ({output.stat().st_size:,} bytes).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=SOURCE_CACHE)
    parser.add_argument("--output", type=Path, default=FULL_CORPUS_FILE)
    args = parser.parse_args()
    build(args.cache.resolve(), args.output.resolve())
