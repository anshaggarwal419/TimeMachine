
import json
from itertools import islice


def find_differences(before, after, path=""):

    # Compare dictionaries

    if isinstance(before, dict) and isinstance(after, dict):

        keys = sorted(before.keys() | after.keys())

        for key in keys:

            safe_key = key.replace("~", "~0").replace("/", "~1")

            current_path = path + "/" + safe_key

            if key not in before:

                yield {
                    "path": current_path,
                    "type": "added",
                    "after": after[key]
                }

            elif key not in after:

                yield {
                    "path": current_path,
                    "type": "removed",
                    "before": before[key]
                }

            else:

                yield from find_differences(
                    before[key],
                    after[key],
                    current_path
                )

    # Compare lists

    elif isinstance(before, list) and isinstance(after, list):

        for i in range(max(len(before), len(after))):

            current_path = path + "/" + str(i)

            if i >= len(before):

                yield {
                    "path": current_path,
                    "type": "added",
                    "after": after[i]
                }

            elif i >= len(after):

                yield {
                    "path": current_path,
                    "type": "removed",
                    "before": before[i]
                }

            else:

                yield from find_differences(
                    before[i],
                    after[i],
                    current_path
                )

    # Compare individual values

    elif json.dumps(before, sort_keys=True) != json.dumps(
        after, sort_keys=True
    ):

        yield {
            "path": path,
            "type": "modified",
            "before": before,
            "after": after
        }


def diff_bodies(original_body, replayed_body):

    try:

        before = json.loads(original_body)
        after = json.loads(replayed_body)

    except (ValueError, TypeError):

        before = original_body
        after = replayed_body

    changes = list(
        islice(find_differences(before, after), 101)
    )

    return {
        "changes": changes[:100],
        "truncated": len(changes) > 100
    }
