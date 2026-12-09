"""Run a small smoke test against the real local model."""

import argparse
import json

from index_manual import CORPUS_FILE
from rag import LocalModel, ManualIndex, RagAssistant, make_assistant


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

FULL_CASES = (
    ("What does Clipping do in the Mirror modifier?", "4.2", "answer", "modeling/modifiers/generate/mirror.html#options"),
    ("How do I use Pack Resources to make a blend file self-contained?", "4.5", "answer", "packed_data.html#pack-resources"),
    ("What does the Holdout shader do?", "4.5", "answer", "holdout.html#holdout"),
    ("What is the Profile Curve input on Curve to Mesh for?", "4.5", "answer", "curve_to_mesh.html#inputs"),
    ("What keyboard shortcut joins selected objects?", "4.2", "answer", "scene_layout/object/editing/join.html#join"),
    ("What does the Set Mesh Normal node do?", "4.5", "answer", "set_mesh_normal.html#set-mesh-normal-node"),
    ("What does the Set Mesh Normal node do?", "4.2", "abstain", None),
    ("What does Constant interpolation do between keyframes?", "4.2", "answer", "editors/graph_editor/fcurves/properties.html#active-keyframe"),
    ("Where is HDR on the Denoise node?", None, "clarify_version", None),
    ("Albedo what is it?", None, "answer", "denoise.html#inputs"),
    ("How many seconds will the Mirror modifier take on my laptop?", "4.5", "abstain", None),
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="Evaluate the full English manual index.")
    args = parser.parse_args()
    if args.full:
        assistant, cases = make_assistant(), FULL_CASES
    else:
        sections = json.loads(CORPUS_FILE.read_text(encoding="utf-8"))
        assistant, cases = RagAssistant(ManualIndex(sections), LocalModel()), CASES
    passed = 0
    for question, version, action, anchor in cases:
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
    print(f"{passed}/{len(cases)} expected actions and required sources.")
    if passed != len(cases):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
