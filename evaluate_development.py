from collections import Counter

from assistant import respond
from validate_evaluation import read_json


def main() -> None:
    sections = read_json("data/sections.json")
    cases = read_json("evaluation/development.json")
    totals = Counter()
    passed = Counter()
    unsupported_answers = 0

    for case in cases:
        expected = case["expected_action"]
        totals[expected] += 1
        reply = respond(sections, case["question"], case["version"])
        unsupported_answers += expected == "abstain" and reply.action == "answer"
        if reply.action == expected and set(reply.sources) == set(case["expected_sources"]):
            passed[expected] += 1
            continue
        print(f"{case['id']}: {case['question']}")
        print(f"  Expected {expected}: {case['expectation']}")
        print(f"  Got {reply.action}: {reply.text}")
        if reply.sources:
            print(f"  Sources: {', '.join(reply.sources)}")

    print(f"Action and exact source set: {sum(passed.values())}/{len(cases)}")
    for action, count in sorted(totals.items()):
        print(f"  {action}: {passed[action]}/{count}")
    print(f"Unsupported answers: {unsupported_answers}/{totals['abstain']}")
    print("Review the answer text separately for factual correctness.")


if __name__ == "__main__":
    main()
