"""Re-read original invar bindings using a saved invocation's frontend inputs.

This is the declared trusted CBMC frontend, not a second compiler proof. The
cache is content-bound; missing inputs, changed recorded bytes, parse errors or
budget exhaustion are qualification refusals. No trans() traversal is used.
"""
import hashlib
import contextvars
import math
import json
import pathlib
import os
import resource
import subprocess
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
BUILD = pathlib.Path(os.environ.get('CONSFLOW_BUILD_DIR', str(ROOT / 'build')))
_CACHE = {}


# Only continuous qualification stages activate this context. Solver calls
# happen outside them; a single invocation owns the remaining total.
_ACTIVE_STAGE = contextvars.ContextVar("qualification_stage", default=None)


def finite_positive(value, label):
    if isinstance(value, bool):
        raise ValueError(label + " must be a finite positive number")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(label + " must be a finite positive number")
    if not math.isfinite(number) or number <= 0:
        raise ValueError(label + " must be a finite positive number")
    return number


class QualificationBudget:
    """An invocation's finite remaining budget, shared across solver gaps."""
    def __init__(self, total_s=None, read_cap_s=None):
        self.source = ("legacy-default" if read_cap_s is None else "explicit-read-cap") if total_s is None else "explicit"
        self.requested_invalid_value = None
        self.reason = None
        try:
            self.total_s = None if total_s is None else finite_positive(total_s, "qualification budget")
            self.read_cap_s = finite_positive((20 if self.total_s is None else self.total_s) if read_cap_s is None else read_cap_s,
                                              "qualification read cap")
        except ValueError as exc:
            self.total_s = self.read_cap_s = 0.0
            self.reason = str(exc)
            self.requested_invalid_value = repr((total_s, read_cap_s))
        self.remaining_s = self.total_s
        self.stages = []
        self.audit_path = None

    def stage(self, name):
        return QualificationStage(self, name)

    def persist(self):
        if self.audit_path:
            import consflow_contract
            consflow_contract.atomic_write_json(self.audit_path, self.as_json())

    def resume(self, path, required=False):
        """Restore this exact registration; unknown unfinished cost refuses."""
        self.audit_path = str(path)
        try:
            if not pathlib.Path(path).is_file():
                if required and self.total_s is not None:
                    raise ValueError("explicit resumed qualification budget lacks audit")
                return
            saved = json.loads(pathlib.Path(path).read_text())
            if (saved.get("requested_total_s") != self.total_s or
                    saved.get("read_cap_s") != self.read_cap_s or
                    saved.get("source") != self.source):
                raise ValueError("resumed qualification registration differs")
            stages = saved.get("stages")
            if not isinstance(stages, list) or any(x.get("ended_monotonic") is None for x in stages):
                raise ValueError("resumed qualification has unknown unfinished stage cost")
            remaining = saved.get("remaining_s")
            if self.total_s is not None:
                if isinstance(remaining, bool) or not isinstance(remaining, (int, float)) or not math.isfinite(remaining) or not 0 <= remaining <= self.total_s:
                    raise ValueError("resumed qualification remainder is invalid")
                self.remaining_s = remaining
            elif remaining is not None:
                raise ValueError("legacy qualification unexpectedly has an invocation total")
            self.stages = stages
            self.reason = saved.get("reason") or self.reason
        except (ValueError, OSError, TypeError, AttributeError) as exc:
            self.reason = str(exc)
            if self.total_s is not None:
                self.remaining_s = 0.0

    def as_json(self):
        return {"source": self.source, "requested_total_s": self.total_s,
                "read_cap_s": self.read_cap_s, "remaining_s": self.remaining_s,
                "reason": self.reason, "requested_invalid_value": self.requested_invalid_value,
                "stages": self.stages,
                "cost_basis": "legacy omission: finite per-read cap, no new invocation total; explicit total: continuous qualification wall only, solver gaps excluded"}


class QualificationStage:
    def __init__(self, budget, name):
        self.budget, self.name = budget, name
        self.reason = None
        self.reads = []

    def __enter__(self):
        if _ACTIVE_STAGE.get() is not None:
            raise ValueError("qualification stages must not overlap")
        self.started = time.monotonic()
        self.remaining_before = self.budget.remaining_s
        self.deadline = None if self.remaining_before is None else self.started + self.remaining_before
        self.reason = self.budget.reason
        if self.remaining_before is not None and self.remaining_before <= 0 and not self.reason:
            self.reason = "qualification budget exhausted"
        self.token = _ACTIVE_STAGE.set(self)
        self.row = {"name": self.name, "started_monotonic": self.started,
                    "ended_monotonic": None, "absolute_deadline": self.deadline,
                    "remaining_before_s": self.remaining_before, "reads": self.reads}
        self.budget.stages.append(self.row)
        self.budget.persist()
        return self

    def check(self):
        if self.reason:
            raise ValueError(self.reason)
        if self.deadline is not None and time.monotonic() >= self.deadline:
            raise ValueError("qualification stage deadline exhausted")

    def __exit__(self, kind, value, traceback):
        ended = time.monotonic()
        _ACTIVE_STAGE.reset(self.token)
        wall = ended - self.started
        self.budget.remaining_s = None if self.remaining_before is None else max(0.0, self.remaining_before - wall)
        if self.deadline is not None and ended >= self.deadline and not self.reason:
            self.reason = "qualification stage deadline exhausted"
        self.row.update({"name": self.name,
            "started_monotonic": self.started, "ended_monotonic": ended,
            "absolute_deadline": self.deadline, "wall_s": wall,
            "remaining_before_s": self.remaining_before,
            "remaining_after_s": self.budget.remaining_s,
            "reason": self.reason, "exception": None if kind is None else str(value),
            "reads": self.reads})
        self.budget.persist()
        return False


def _read_budget(timeout_s, deadline):
    stage = _ACTIVE_STAGE.get()
    cap = (stage.budget.read_cap_s if stage is not None else 20.0) if timeout_s is None else finite_positive(timeout_s, "qualification read cap")
    source = (stage.budget.source if stage is not None else "legacy-default") if timeout_s is None else "explicit"
    now = time.monotonic()
    end = now + cap
    if deadline is not None:
        if isinstance(deadline, bool) or not math.isfinite(float(deadline)):
            raise ValueError("qualification deadline must be finite")
        end = min(end, float(deadline))
    if stage is not None:
        stage.check()
        if stage.deadline is not None:
            end = min(end, stage.deadline)
    if end <= now:
        raise ValueError("qualification deadline exhausted")
    return cap, end, source, stage


def digest(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def bind_job(frontend, cfg, job):
    """Bind original compilation inputs to the actual consumer product/RTL."""
    import consflow_product
    rows = job.get('inputs') or []
    products = [r for r in rows if r['role'] == 'product']
    if len(products) != 1 or digest(products[0]['path']) != products[0]['sha256']:
        raise ValueError('actual Job product is unavailable or changed')
    head, _ = consflow_product.parse_product(products[0]['path'])
    if head.get('boundary') != frontend.get('top') or not head.get('boundary_spec'):
        raise ValueError('original frontend top/source differs from actual product boundary')
    from relocated_paths import relocate
    boundary = str(pathlib.Path(relocate(head['boundary_spec'])).resolve())
    files = frontend['file_order']
    argv = cfg.get('argv') or []
    ordered = [str(pathlib.Path(value).resolve()) for value in argv[2:]
               if str(pathlib.Path(value).resolve()) in files]
    if ordered != files:
        raise ValueError('frontend file order differs from recorded invocation argv')
    tops = [argv[i + 1] for i, value in enumerate(argv[:-1]) if value in ('--top', '--module')]
    if not tops or tops[-1] != frontend.get('top'):
        raise ValueError('frontend top differs from recorded invocation argv')
    if files.count(boundary) != 1:
        raise ValueError('original boundary source is absent or ambiguous in frontend file order')
    binary = cfg.get('binary') or {}
    recorded_binary = (job.get('provenance') or {}).get('veval_binary_sha256')
    if not recorded_binary or binary.get('sha256') != recorded_binary or head.get('binary') != recorded_binary:
        raise ValueError('Job/product/frontend binary provenance differs')
    if digest(BUILD / 'veval') != recorded_binary:
        raise ValueError('original frontend binary is unavailable at the current executable')
    identities = {r['path']: r['sha256'] for r in frontend.get('input_identities') or []}
    hardware = [r for r in rows if r['role'] in ('design', 'harness')]
    direct = []
    for row in hardware:
        if digest(row['path']) != row['sha256']:
            raise ValueError('actual Job design/harness input bytes changed')
        if row['path'] in files:
            if identities and identities.get(row['path']) != row['sha256']:
                raise ValueError('original frontend and actual Job design bytes differ')
            if row['path'] != boundary: direct.append(row['path'])
        else:
            raise ValueError('actual Job RTL is not an original frontend input; embedded-source mirrors are unsupported')
    if [p for p in files if p != boundary] != direct:
        raise ValueError('actual Job design/prelude order differs from frontend file order')
    for row in rows:
        if row['role'] == 'include' and (digest(row['path']) != row['sha256'] or
                    identities and identities.get(row['path']) != row['sha256']):
            raise ValueError('actual Job include identity differs from original frontend')
    return {'product_sha256': products[0]['sha256'], 'boundary_source': boundary,
            'actual_design_order': direct,
            'binary_sha256': recorded_binary}


def _failed_read(reason, started, timeout_s=None, deadline=None, frontend=None, job=None):
    stage = _ACTIVE_STAGE.get()
    cap = (stage.budget.read_cap_s if stage is not None else 20.0) if timeout_s is None else timeout_s
    end = deadline if deadline is not None else (stage.deadline if stage is not None else None)
    if end is not None and (not isinstance(end, (int, float)) or not math.isfinite(end)):
        end = None
    audit = {'reason': reason, 'phase': 'pre-read-binding',
             'requested_cap_s': cap if isinstance(cap, (int, float)) and math.isfinite(cap) else repr(cap),
             'absolute_deadline': end, 'wall_s': time.monotonic() - started,
             'budget_source': stage.budget.source if stage is not None else ('legacy-default' if timeout_s is None else 'explicit'),
             'remaining_before_s': stage.remaining_before if stage is not None else None,
             'frontend_top': (frontend or {}).get('top'),
             'recorded_inputs': (frontend or {}).get('input_identities'),
             'job_binary_sha256': ((job or {}).get('provenance') or {}).get('veval_binary_sha256'),
             'effective_config': ((job or {}).get('provenance') or {}).get('effective_config')}
    if stage is not None:
        stage.reads.append(dict(audit))
    return None, audit


def from_job(job, require_identity=False, timeout_s=None, deadline=None):
    started = time.monotonic()
    # Reject an explicit invalid bound before any identity/cache operation.
    try:
        _, deadline, _, _ = _read_budget(timeout_s, deadline)
    except (ValueError, TypeError) as exc:
        return _failed_read(str(exc), started, timeout_s, deadline, job=job)
    ref = ((job or {}).get('provenance') or {}).get('effective_config') or {}
    path = ref.get('path')
    try:
        if not path or not pathlib.Path(path).is_file() or digest(path) != ref.get('sha256'):
            return _failed_read('original frontend config is unavailable or changed', started, timeout_s, deadline, job=job)
        from relocated_paths import relocate
        cfg = relocate(json.loads(pathlib.Path(path).read_text()))
    except (ValueError, OSError) as exc:
        return _failed_read('original frontend config unreadable: ' + str(exc), started, timeout_s, deadline, job=job)
    frontend = cfg.get('frontend') or {}
    declared = job.get('frontend') or {}
    defines = dict((item.split('=', 1) + [''])[:2] if '=' not in item else item.split('=', 1)
                   for item in frontend.get('defines', []))
    if (declared.get('defines') != defines or
            declared.get('include_order') != frontend.get('include_paths', []) or
            declared.get('systemverilog') != frontend.get('system_verilog', True)):
        return _failed_read('actual Job frontend differs from original invocation', started, timeout_s, deadline, frontend, job)
    try:
        link = bind_job(frontend, cfg, job)
    except (OSError, ValueError, KeyError) as exc:
        return _failed_read(str(exc), started, timeout_s, deadline, frontend, job)
    sigma, audit = read(frontend, require_identity, (job.get('engine') or {}).get('memory_gb'), timeout_s, deadline)
    audit['job_input_binding'] = link
    # The read audit reports its own wall. Binding wall is already charged
    # to the encompassing continuous stage, not charged as solver work.
    audit['pre_read_binding_wall_s'] = max(0.0, time.monotonic() - started - audit['wall_s'])
    stage = _ACTIVE_STAGE.get()
    if stage is not None and stage.reads:
        stage.reads[-1].update(audit)
    return sigma, audit


def read(frontend, require_identity=False, memory_gb=None, timeout_s=None, deadline=None):
    started = time.monotonic()
    try:
        cap, end, source, stage = _read_budget(timeout_s, deadline)
    except (ValueError, TypeError) as exc:
        return _failed_read(str(exc), started, timeout_s, deadline, frontend)
    sigma, audit = _read(frontend, require_identity, memory_gb, started, cap, end)
    ended = time.monotonic()
    audit.update({'requested_cap_s': cap, 'absolute_deadline': end,
                  'started_monotonic': started, 'ended_monotonic': ended,
                  'budget_source': source, 'wall_s': ended - started})
    if ended >= end:
        sigma = None
        audit['reason'] = 'qualification read deadline exhausted'
    if stage is not None:
        stage.reads.append(dict(audit))
    return sigma, audit


def _read(frontend, require_identity, memory_gb, started, cap, deadline):
    try:
        files = frontend['file_order']; top = frontend['top']
        includes = frontend.get('include_paths', [])
        defines = frontend.get('defines', [])
        identities = frontend.get('input_identities')
        if require_identity and not identities:
            raise ValueError('original frontend input byte identities are missing')
        paths = set(files)
        # The new producer records every regular file in include roots, a
        # conservative superset rather than fictitious opened-file evidence.
        for directory in includes:
            paths.update(str(p.resolve()) for p in pathlib.Path(directory).rglob('*') if p.is_file())
        current = tuple(sorted((p, digest(p)) for p in paths))
        if identities is not None:
            expected = tuple(sorted((row['path'], row['sha256']) for row in identities))
            if current != expected:
                raise ValueError('original frontend input bytes/include inventory changed')
        executable = BUILD / 'veval'
        key = (top, tuple(files), tuple(includes), tuple(defines),
               bool(frontend.get('system_verilog', True)), current, digest(executable))
        if key in _CACHE:
            sigma, audit = _CACHE[key]
            parsed_hash = hashlib.sha256(json.dumps(sigma, sort_keys=True).encode()).hexdigest()
            if parsed_hash == audit['parsed_sigma_sha256']:
                return sigma, dict(audit, cache_hit=True, production_wall_s=audit['wall_s'],
                    production_sigma_sha256=audit['sigma_sha256'],
                    production_address_space_bytes=audit['address_space_bytes'],
                    address_space_bytes=None, phase_cap_s=None,
                    wall_s=time.monotonic() - started)
            del _CACHE[key]
        command = [str(executable), 'sigma', *files, '--top', top, '--json']
        for directory in includes:
            command += ['-I', directory]
        for define in defines:
            command += ['-D', define]
        if frontend.get('system_verilog') is False:
            command += ['--verilog']
        # Qualification is bounded separately from the already completed
        # proof. This cap and its cost are explicit in the returned evidence.
        memory_bytes = int((memory_gb if memory_gb is not None else 8) * 1024**3)
        def limits():
            if memory_bytes:
                resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
        applied = min(cap, deadline - time.monotonic())
        if applied <= 0:
            raise ValueError('qualification read deadline exhausted before subprocess')
        done = subprocess.run(command, capture_output=True, text=True, timeout=applied, preexec_fn=limits)
        if done.returncode:
            raise ValueError('original source sigma could not be read: ' + done.stderr[-500:])
        sigma = json.loads(done.stdout)
        if not isinstance(sigma.get('edges'), list):
            raise ValueError('original source sigma has no edges')
        output_hash = hashlib.sha256(done.stdout.encode()).hexdigest()
        audit = {'argv': command, 'binary_sha256': key[-1], 'inputs': current,
                 'sigma_sha256': output_hash, 'cache_hit': False,
                 'parsed_sigma_sha256': hashlib.sha256(json.dumps(sigma, sort_keys=True).encode()).hexdigest(),
                 'wall_s': time.monotonic() - started, 'phase_cap_s': applied,
                 'exit_code': done.returncode, 'read_status': 'parsed',
                 'address_space_bytes': memory_bytes,
                 'recorded_input_identity': bool(identities)}
        # Cache bytes as well as parsed content, so internal corruption never
        # becomes a fresh trusted read. Each hit rechecks content below.
        _CACHE[key] = (sigma, audit)
        return sigma, audit
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        return None, {'reason': str(exc), 'wall_s': time.monotonic() - started,
                      'phase_cap_s': locals().get('applied'),
                      'argv': locals().get('command'),
                      'binary_sha256': locals().get('key', (None,))[-1],
                      'inputs': locals().get('current'),
                      'exit_code': getattr(locals().get('done'), 'returncode', None),
                      'read_status': type(exc).__name__,
                      'cache_hit': False}
