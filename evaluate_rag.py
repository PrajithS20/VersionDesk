"""Run a small smoke test against the real local model."""

from rag import make_assistant


# These questions are evaluation inputs. The web app does not load this file.
CASES = (
    ("What does Denoise Node do?", None, "answer", "denoise.html#denoise-node"),
    ("Albedo what is it?", None, "answer", "denoise.html#inputs"),
    ("What does Despeckle do?", None, "answer", "despeckle.html#despeckle-node"),
    ("Where is the HDR control?", None, "clarify_version", None),
    ("Where is the HDR control?", "4.2", "answer", "denoise.html#properties"),
    ("Where is the HDR control?", "4.5", "answer", "denoise.html#inputs"),
    ("Can the Blur node use an image as a mask for the blur radius?", "4.5", "answer", "blur.html#inputs"),
    ("Exactly how many seconds will the Denoise Node take on my laptop?", None, "abstain", None),
    ("What keyboard shortcut joins meshes?", None, "abstain", None),
)


def main() -> None:
    assistant = make_assistant()
    passed = 0
    for question, version, action, anchor in CASES:
        reply = assistant.respond(question, version)
        expected_versions = {version} if version else {"4.2", "4.5"}
        matched_versions = {
            source.split("/manual/en/", 1)[1].split("/", 1)[0]
            for source in reply.sources
            if anchor and "/manual/en/" in source and source.endswith(anchor)
        }
        correct = reply.action == action and (matched_versions == expected_versions if anchor else not reply.sources)
        passed += correct
        print(f"{'PASS' if correct else 'MISS'} {question} ({version or 'version unspecified'})")
        print(f"  {reply.action}: {reply.text}")
        for source in reply.sources:
            print(f"  {source}")
        if not correct:
            print(f"  Expected {action}" + (f" with {anchor}" if anchor else ""))
    print(f"{passed}/{len(CASES)} expected actions and required sources.")
    if passed != len(CASES):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
