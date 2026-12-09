"""Verify the running VersionDesk API over HTTP without credentials."""

import argparse
import json
from urllib.request import Request, urlopen


def request_json(base_url: str, path: str, payload: dict | None = None) -> dict:
    body = json.dumps(payload).encode() if payload is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    with urlopen(Request(base_url + path, data=body, headers=headers), timeout=120) as response:
        return json.load(response)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Base URL of the running app")
    base_url = parser.parse_args().url.rstrip("/")

    require(request_json(base_url, "/healthz") == {"status": "ok"}, "Health check failed.")
    with urlopen(base_url, timeout=15) as response:
        require(b"Ask the Blender manual" in response.read(), "The app page did not load.")

    clarification = request_json(base_url, "/ask", {"question": "Where is HDR on the Denoise node?"})
    require(clarification["action"] == "clarify_version", "The version follow-up did not appear.")
    unsupported = request_json(base_url, "/ask", {
        "question": "What does the Set Mesh Normal node do?", "version": "4.2",
    })
    require(unsupported["action"] == "abstain", "The unsupported answer check failed.")

    reply = request_json(base_url, "/ask", {
        "question": "What does Clipping do in the Mirror modifier?", "version": "4.2",
    })
    expected = "https://docs.blender.org/manual/en/4.2/modeling/modifiers/generate/mirror.html#options"
    require(reply["action"] == "answer" and "mirror plane" in reply["text"].lower(),
            f"Expected a supported Mirror modifier answer. Received {reply!r}.")
    require(any(source["url"] == expected for source in reply["citations"]),
            f"Expected the Mirror Modifier Options citation. Received {reply['citations']!r}.")
    print("Passed health, web page, version follow-up, abstention, and cited answer.")


if __name__ == "__main__":
    main()
