import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SPLIT_SIZES = {"development": 30, "held_out": 20}
FIELDS = {"id", "group", "question", "version", "expected_action", "expected_sources", "expectation"}
ACTIONS = {"answer", "clarify_version", "abstain"}


def read_json(path: str):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate() -> None:
    sections = read_json("data/sections.json")
    source_versions = {section["url"]: section["version"] for section in sections}
    ids = set()
    requests = set()
    group_splits = {}

    for split, expected_size in SPLIT_SIZES.items():
        cases = read_json(f"evaluation/{split}.json")
        require(isinstance(cases, list) and len(cases) == expected_size,
                f"{split} must have {expected_size} cases")

        for index, case in enumerate(cases, start=1):
            location = f"{split}, row {index}"
            require(isinstance(case, dict) and case.keys() == FIELDS,
                    f"{location}: unexpected fields")
            for field in ("id", "group", "question", "expectation"):
                require(isinstance(case[field], str) and bool(case[field].strip()),
                        f"{location}: {field} must have text")

            case_id = case["id"]
            version = case["version"]
            action = case["expected_action"]
            sources = case["expected_sources"]
            require(case_id not in ids, f"{location}: duplicate ID {case_id}")
            ids.add(case_id)
            require(version is None or version in source_versions.values(),
                    f"{case_id}: version must be supported or null")
            require(isinstance(action, str) and action in ACTIONS,
                    f"{case_id}: invalid expected action")

            request = (" ".join(case["question"].casefold().split()), version)
            require(request not in requests, f"{case_id}: duplicate question and version")
            requests.add(request)
            group = case["group"].strip().casefold()
            require(group_splits.setdefault(group, split) == split,
                    f"{case_id}: group {group} appears in both splits")

            require(isinstance(sources, list) and all(isinstance(url, str) for url in sources),
                    f"{case_id}: expected_sources must be a list of URLs")
            if action == "answer":
                require(all(url in source_versions and "#" in url for url in sources),
                        f"{case_id}: source must be an indexed section URL")
                require(len(sources) == len(set(sources)), f"{case_id}: duplicate source URL")
                expected_versions = {version} if version else set(source_versions.values())
                require({source_versions[url] for url in sources} == expected_versions,
                        f"{case_id}: sources must cover the expected version(s)")
            else:
                require(not sources, f"{case_id}: {action} must have no expected sources")
                if action == "clarify_version":
                    require(version is None, f"{case_id}: clarification requires a missing version")

        counts = Counter(case["expected_action"] for case in cases)
        breakdown = ", ".join(f"{action}={counts[action]}" for action in sorted(ACTIONS))
        print(f"{split}: {len(cases)} cases ({breakdown})")

    print(f"Validated {len(ids)} cases across {len(group_splits)} groups.")


if __name__ == "__main__":
    try:
        validate()
    except ValueError as error:
        raise SystemExit(f"Validation failed: {error}") from error
