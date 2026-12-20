import time

import httpx


def request(send, method, url, **kwargs):
    """Only replay safe reads. A timed-out upload may already have succeeded."""
    for attempt in range(3):
        try:
            response = send(method, url, **kwargs)
        except httpx.TransportError:
            if method != "GET" or attempt == 2:
                raise
        else:
            if (
                method != "GET"
                or attempt == 2
                or response.status_code not in (502, 503, 504)
            ):
                return response
        time.sleep(2**attempt)
