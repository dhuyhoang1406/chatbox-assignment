import time

import httpx

from . import config


def request(send, method, url, **kwargs):
    """Only replay safe reads. A timed-out upload may already have succeeded."""
    delays = config.RETRY_DELAYS_SECONDS if method == "GET" else ()
    for attempt in range(len(delays) + 1):
        try:
            response = send(method, url, **kwargs)
        except httpx.TransportError:
            if attempt == len(delays):
                raise
        else:
            if (
                attempt == len(delays)
                or response.status_code not in config.RETRY_STATUSES
            ):
                return response
        time.sleep(delays[attempt])
