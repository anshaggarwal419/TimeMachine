
import time

from pydantic import BaseModel, Field, PositiveInt

from backend.replay import (
    replay_request,
    compare_responses
)


class SessionRequest(BaseModel):

    request_ids: list[PositiveInt] = Field(
        min_length=1,
        max_length=20
    )

    stop_on_error: bool = False


async def replay_session(
    records,
    target_url,
    stop_on_error=False
):

    start_time = time.perf_counter()

    results = []

    successful = 0
    failed = 0
    changed = 0

    for original in records:

        replayed = await replay_request(
            original,
            target_url
        )

        comparison = compare_responses(
            original,
            replayed
        )

        status = replayed["status_code"]

        if 200 <= status < 300:
            successful += 1
            success = True
        else:
            failed += 1
            success = False

        if not comparison["responses_identical"]:
            changed += 1

        results.append({
            "request_id": original["id"],
            "method": original["method"],
            "path": original["path"],
            "original_status": original["status_code"],
            "replayed_status": status,
            "original_latency": original["latency"],
            "replayed_latency": replayed["latency"],
            "success": success,
            "comparison": comparison,
            "original_response": original["response_body"],
            "replayed_response": replayed["response_body"]
        })

        if stop_on_error and not success:
            break

    total_time = (
        time.perf_counter() - start_time
    ) * 1000

    return {
        "total_requested": len(records),
        "total_executed": len(results),
        "successful": successful,
        "failed": failed,
        "changed_responses": changed,
        "skipped": len(records) - len(results),
        "total_time_ms": round(total_time, 2),
        "results": results
    }
