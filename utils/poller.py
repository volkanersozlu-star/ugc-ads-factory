import time
from typing import Callable, Any, Optional


class PollTimeout(Exception):
    pass


class PollFailed(Exception):
    def __init__(self, message: str, data: Any = None):
        super().__init__(message)
        self.data = data


def poll(
    fetch_fn: Callable[[], Any],
    success_check: Callable[[Any], bool],
    fail_check: Callable[[Any], bool],
    interval_sec: float = 30.0,
    timeout_sec: float = 1800.0,
    on_tick: Optional[Callable[[Any, float], None]] = None,
) -> Any:
    """Poll fetch_fn until success or failure, raising on timeout or explicit failure."""
    start = time.time()
    while True:
        result = fetch_fn()
        elapsed = time.time() - start

        if success_check(result):
            return result

        if fail_check(result):
            raise PollFailed(f"Task failed after {elapsed:.0f}s", data=result)

        if elapsed >= timeout_sec:
            raise PollTimeout(f"Timed out after {timeout_sec}s")

        if on_tick:
            on_tick(result, elapsed)

        time.sleep(interval_sec)
