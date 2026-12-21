import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


def get_endpoint(req_or_url: str | urllib.request.Request) -> str:
    full_url = (
        req_or_url.full_url
        if isinstance(req_or_url, urllib.request.Request)
        else str(req_or_url)
    )
    return urllib.parse.urlparse(full_url).path or "/"


def request(
    req_or_url: str | urllib.request.Request,
    retries: int = 3,
    retry_wait: int = 5,
    timeout: float = 15.0,
) -> tuple[int, str]:
    ep = get_endpoint(req_or_url)
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req_or_url, timeout=timeout) as res:
                print(f"{ep}: OK ({res.status})")
                return int(res.status), res.read().decode("utf-8")
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt == retries - 1:
                raise
            print(f"{ep}: Retrying, {e}, attempt {attempt + 1}")
            time.sleep(retry_wait)
    return -1, ""


def post_json(url: str, payload: dict[str, object]) -> urllib.request.Request:
    return urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )


def main() -> None:
    base_url = (
        sys.argv[1]
        if len(sys.argv) > 1
        else os.environ.get("SERVICE_URL", "http://localhost:8000")
    ).rstrip("/")

    status, body = request(f"{base_url}/health")
    assert status == 200 and json.loads(body)["status"] == "ok"

    status, _ = request(f"{base_url}/openapi.json")
    assert status == 200

    status, _ = request(f"{base_url}/docs")
    assert status == 200

    status, body = request(f"{base_url}/problems/modes")
    assert status == 200 and len(json.loads(body)["modes"]) > 0

    status, body = request(f"{base_url}/problems/stoich.mass_to_moles")
    assert status == 200
    token = json.loads(body)["token"]

    status, body = request(
        post_json(f"{base_url}/problems/check", {"token": token, "answer": 0})
    )
    assert status == 200
    correct_answer = json.loads(body)["correct_answer"]

    status, body = request(
        post_json(
            f"{base_url}/problems/check", {"token": token, "answer": correct_answer}
        )
    )
    assert status == 200
    result = json.loads(body)
    assert result["is_correct"] is True and result["recorded"] is False

    print("All smoke checks passed!")


if __name__ == "__main__":
    main()
