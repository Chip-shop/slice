"""What a backend hands back: the engine's own answer, and nothing decided.

Deliberately not a verdict. `status' here is the backend's own word --
`proved-by-induction', `PROVED up to bound 5', `refused-by-translator' -- and
engine_adapter.py owns the single table that says what each of those is
worth. A backend that could name its own verdict could name a wrong one.
"""

import dataclasses
import typing


@dataclasses.dataclass
class RawOutcome:
    # The engine's own word for what happened, verbatim.
    status: str
    # The engine's own prose beside it, verbatim.
    detail: str = ""
    # `ok' when the backend ran to completion, whatever the engine said;
    # anything else is an adapter-level failure with this as its reason.
    adapter_status: str = "ok"

    # What ran.
    command: typing.List[str] = dataclasses.field(default_factory=list)
    engine_version: str = ""
    solver_version: str = ""
    requested_solver: typing.Optional[str] = None
    effective_solver: typing.Optional[str] = None
    # True only when the backend deliberately ran something other than what
    # was asked for. It never should: an unsupported request is refused.
    solver_substituted: bool = False

    # Where the evidence is.
    log_paths: typing.List[str] = dataclasses.field(default_factory=list)
    record_path: typing.Optional[str] = None
    trace_paths: typing.List[dict] = dataclasses.field(default_factory=list)

    # What it cost. `elapsed_s' is a breakdown, not one number: preparation,
    # compilation, each ladder stage and the audit are separately recorded
    # (Astra R5).
    started_at: str = ""
    finished_at: str = ""
    elapsed_s: dict = dataclasses.field(default_factory=dict)
    peak_memory: typing.Optional[dict] = None
    limits: dict = dataclasses.field(default_factory=dict)

    # The premise audit, when the backend performs one.
    premise_audit: typing.Optional[dict] = None
    # Anything else worth keeping, backend-specific.
    extra: dict = dataclasses.field(default_factory=dict)
