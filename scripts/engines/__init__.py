"""Engine backends for scripts/engine_adapter.py.

Each backend exposes one function:

    run(job, deadline, work_dir) -> RawOutcome

and does nothing else.  It translates the Job into whatever its engine wants,
runs it, and returns the engine's OWN words, files and numbers.  It never
maps a verdict: the mapping into the tool's vocabulary is one table in
engine_adapter.py, because "what is this answer worth?" is a soundness
question and the thing being driven does not get to decide it about itself.
"""
