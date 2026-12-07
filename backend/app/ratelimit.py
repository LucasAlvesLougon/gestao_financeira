import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable

from app.config import LOGIN_MAX_ATTEMPTS, LOGIN_WINDOW_SECONDS


class FailedAttemptLimiter:
    """Limita tentativas de login que falharam, por chave (IP + e-mail).

    Fica em memória: vale para um processo só. Com várias réplicas, cada uma
    mantém a sua contagem; para um limite global seria preciso Redis ou o
    limitador do proxy.
    """

    def __init__(
        self,
        max_attempts: int,
        window_seconds: int,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._clock = clock
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        failures = self._failures[key]
        while failures and now - failures[0] >= self.window_seconds:
            failures.popleft()
        if not failures:
            self._failures.pop(key, None)
        return failures

    def retry_after(self, key: str) -> int:
        """Segundos até poder tentar de novo; 0 se a chave não está bloqueada."""
        with self._lock:
            now = self._clock()
            failures = self._prune(key, now)
            if len(failures) < self.max_attempts:
                return 0
            return max(1, int(self.window_seconds - (now - failures[0])) + 1)

    def register_failure(self, key: str) -> None:
        with self._lock:
            now = self._clock()
            self._prune(key, now)
            self._failures[key].append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()


login_limiter = FailedAttemptLimiter(LOGIN_MAX_ATTEMPTS, LOGIN_WINDOW_SECONDS)
