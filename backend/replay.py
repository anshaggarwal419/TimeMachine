from backend.response_diff import diff_bodies
import httpx
import time
import json
from datetime import datetime, timezone


async def replay_request(record, target_url):

    start_time = time.perf_counter()

    url = target_url + record["path"]

    if record["query_string"]:
        url += "?" + record["query_string"]

    headers = {}

    if record["request_content_type"]:
        headers["content-type"] = record["request_content_type"]

    body = record["request_body"].encode("utf-8")

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:

            response = await client.request(
                method=record["method"],
                url=url,
                headers=headers,
                content=body
            )

        status_code = response.status_code
        response_body = response.content.decode(
            "utf-8", errors="replace"
        )

    except httpx.TimeoutException:

        status_code = 504
        response_body = json.dumps({
            "detail": "Backend request timed out"
        })

    except httpx.RequestError:

        status_code = 502
        response_body = json.dumps({
            "detail": "Backend is unavailable"
        })

    latency = (time.perf_counter() - start_time) * 1000

    return {
        "original_request_id": record["id"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "method": record["method"],
        "path": record["path"],
        "status_code": status_code,
        "response_body": response_body,
        "latency": round(latency, 2)
    }


def normalize_body(body):

    try:
        return json.dumps(
            json.loads(body),
            sort_keys=True
        )

    except (ValueError, TypeError):
        return body



def compare_responses(original, replayed):

    status_changed = (
        original["status_code"] != replayed["status_code"]
    )

    body_changed = (
        normalize_body(original["response_body"])
        != normalize_body(replayed["response_body"])
    )

    latency_difference = round(
        replayed["latency"] - original["latency"], 2
    )

    differences = diff_bodies(
        original["response_body"],
        replayed["response_body"]
    )

    return {
        "status_changed": status_changed,
        "body_changed": body_changed,
        "latency_difference": latency_difference,
        "responses_identical": (
            not status_changed and not body_changed
        ),
        "body_diff": differences
    }


    status_changed = (
        original["status_code"] != replayed["status_code"]
    )

    body_changed = (
        normalize_body(original["response_body"])
        != normalize_body(replayed["response_body"])
    )

    latency_difference = round(
        replayed["latency"] - original["latency"], 2
    )

    return {
        "status_changed": status_changed,
        "body_changed": body_changed,
        "latency_difference": latency_difference,
        "responses_identical": (
            not status_changed and not body_changed
        )
    }
