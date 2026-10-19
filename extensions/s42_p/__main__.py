"""Read-only administrative CLI. No start, stop, tunnel or inference command."""

import json

from .cloud import INSTANCE_ID, RESOURCE, GCloud, identity, utc


def main() -> None:
    try:
        value = GCloud().describe(10)
        print(
            json.dumps(
                {
                    "resource": RESOURCE,
                    "id": INSTANCE_ID,
                    "state": identity(value),
                    "observed_at": utc().isoformat(),
                    "provenance": "GCP_ADMINISTRATIVE",
                }
            )
        )
    except Exception:
        print('{"state":"UNVERIFIED","error":"ADMIN_QUERY_FAILED"}')
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
