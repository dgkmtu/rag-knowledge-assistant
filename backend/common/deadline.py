from time import monotonic

class DeadlineExceededError(TimeoutError):
    pass

class Deadline:
    def __init__(self, timeout_seconds: float):
        if timeout_seconds <= 0:
            raise ValueError("Timeout must be positive")
        
        self.expires_at = monotonic() + timeout_seconds

    def remaining(self) -> float:
        remaining = self.expires_at - monotonic()

        if remaining <= 0:
            raise DeadlineExceededError("Operation deadline exceeded")
        
        return remaining
    
    def check(self):
        self.remaining()