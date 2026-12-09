import argparse
from collections import Counter
from functools import cache

from assistant import respond
from retrieval import METHODS, RetrievalIndex
from validate_evaluation import read_json


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare three version-filtered retrieval methods.")
    parser.add_argument("--split", choices=("development", "held_out"), default="development")
    args = parser.parse_args()

    sections = read_json("data/sections.json")
    cases = read_json(f"evaluation/{args.split}.json")
    versions = sorted({section["version"] for section in sections})
    index = RetrievalIndex(sections)
    totals = Counter(case["expected_action"] for case in cases)
    print(f"{args.split}: {len(cases)} cases")

    for method in METHODS:
        retrieve = cache(index.retriever(method))
        hit_at_1 = hit_at_5 = unsupported = correct_replies = 0
        errors = []
        for case in cases:
            question, version = case["question"], case["version"]
            action, gold = case["expected_action"], set(case["expected_sources"])
            if action == "answer":
                rankings = [retrieve(question, v) for v in ([version] if version else versions)]
                first_urls = {section["url"] for ranking in rankings for _, section in ranking[:1]}
                top_urls = {section["url"] for ranking in rankings for _, section in ranking}
                hit_at_1 += gold <= first_urls
                hit_at_5 += gold <= top_urls
                if not gold <= first_urls:
                    metric = "Hit@1" if gold <= top_urls else "Hit@5"
                    errors.append(f"{case['id']} {metric} miss: {question}")

            reply = respond(sections, question, version, retrieve=retrieve)
            unsupported += action == "abstain" and reply.action == "answer"
            if reply.action == action and set(reply.sources) == gold:
                correct_replies += 1
            else:
                errors.append(f"{case['id']} reply mismatch: expected {action}, got {reply.action}. "
                              f"{question} Reply: {reply.text}")

        print(f"\n{method}")
        print(f"  Hit@5: {hit_at_5}/{totals['answer']}")
        print(f"  Hit@1: {hit_at_1}/{totals['answer']}")
        print(f"  Unsupported answers: {unsupported}/{totals['abstain']}")
        print(f"  Expected action and source set: {correct_replies}/{len(cases)}")
        for error in errors:
            print(f"  {error}")


if __name__ == "__main__":
    main()
