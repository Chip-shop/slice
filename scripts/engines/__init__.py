"""Engine backends for scripts/engine_adapter.py.

Each backend exposes one function:

    run(context) -> RawOutcome

and does nothing else.  It translates the Job into whatever its engine wants,
runs it under the attempt's supervisor and budget, and returns the engine's
OWN words, files and numbers.  It never maps a verdict: the mapping into the
tool's vocabulary is one table in engine_adapter.py, because "what is this
answer worth?" is a soundness question and the thing being driven does not get
to decide it about itself.

The Context carries the four things every backend needs and none of them may
invent for itself: the verified execution view of the inputs, the attempt's
budget, the attempt's process supervisor, and the effective configuration the
combination table produced.
"""


class Context:
    """One attempt, as a backend sees it."""

    def __init__(self, job, view, budget, supervisor, work_dir, effective,
                 tools, control_path=None):
        self.job = job
        self.view = view
        self.budget = budget
        self.supervisor = supervisor
        self.work_dir = work_dir
        self.effective = effective
        self.tools = tools
        self.control_path = control_path
        # WHAT HAS HAPPENED SO FAR, readable by the finalizer even when this
        # backend never returns. An attempt cancelled mid-solve still started
        # an engine, wrote logs and imposed limits, and a Result that says
        # "no engine was started" about it is wrong (review R6). Backends
        # append here as they go.
        self.progress = {"commands": [], "logs": [], "time_files": [],
                         "stage_records": [], "limits": None}

    def note_launch(self, command, log=None, time_file=None, limits=None):
        self.progress["commands"].append(list(command))
        if log:
            self.progress["logs"].append(log)
        if time_file:
            self.progress["time_files"].append(time_file)
        if limits is not None:
            self.progress["limits"] = limits

    @property
    def engine(self):
        return self.job["engine"]

    def cap_for(self, rung):
        """The smallest limit that applies to this rung, or None."""
        return self.budget.stage_cap(rung[3] if len(rung) > 3 else None)

    def memory_bytes(self):
        gigabytes = self.engine["memory_gb"]
        return None if gigabytes is None else int(gigabytes * 1024 ** 3)
