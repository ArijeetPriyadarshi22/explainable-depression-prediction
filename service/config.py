import json
import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    dsn: str
    tokens: dict[str, str] = field(repr=False)
    deadline: float = 120
    call_timeout: float = 30
    attempt_limit: int = 12
    attempts_per_call: int = 2
    poll: float = 0.1
    tool_server: str = "service.tool_server"
    fake_provider: bool = False

    @classmethod
    def from_env(cls, *, api=True):
        tokens = json.loads(os.environ["XAI_API_TOKENS"]) if api else {}
        if api and (not isinstance(tokens, dict) or not tokens
                or any(not isinstance(secret, str) or not secret or not isinstance(owner, str) or not owner
                       for secret, owner in tokens.items())):
            raise ValueError("XAI_API_TOKENS must map nonempty bearer tokens to owner names")
        fixture = os.getenv("XAI_TEST_PROFILE") == "1"
        limits = dict(
            deadline=float(os.getenv("XAI_DEADLINE_SECONDS", "120")),
            call_timeout=float(os.getenv("XAI_CALL_TIMEOUT_SECONDS", "30")),
            attempt_limit=int(os.getenv("XAI_ATTEMPT_LIMIT", "12")),
            attempts_per_call=int(os.getenv("XAI_ATTEMPTS_PER_CALL", "2")),
        )
        if any(not 0 < value <= 3600 for value in limits.values()):
            raise ValueError("Invalid execution limits")
        return cls(os.environ["XAI_DATABASE_URL"], tokens, **limits,
                   fake_provider=fixture,
                   tool_server="benchmarks.mcp_service_fixture" if fixture else "service.tool_server")
