#!/usr/bin/env python3
"""E1 preparation by default; --execute only after repair/E1 release.

No build, adapter, replay or E2 solver invocation. Transport full may perform
its declared symeval relations. Reuses S0 input inventory/monitoring semantics,
but never rewrites S0 and never treats old runtime identity as the repaired one.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
import platform
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
HOME = Path(__file__).resolve().parent
S0 = None
RESERVE = 30 * 1024 ** 3
CAPS = {'coral-npu': (600, 32), 'PLENA_full': (2400, 128)}
SIDES = ('ports-only', 'full')


def configure(runtime_root, evidence_bundle):
    """Bind explicit checkout and immutable input inventory; never execute old docs."""
    global ROOT, S0
    ROOT = Path(runtime_root).resolve()
    S0 = Path(evidence_bundle).resolve() / 'S0'
    if not (ROOT / 'scripts/consflow_product.py').is_file() or not (S0 / 'identity.json').is_file():
        raise ValueError('explicit runtime root or bundle/S0 inventory unavailable')


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, indent=2) + '\n')


def headers(design):
    result = []
    for folder in design['includes']:
        directory = ROOT / folder
        if not directory.is_dir():
            raise ValueError('required include directory missing: ' + str(directory))
        result.extend(str(p.resolve()) for p in sorted(directory.rglob('*')) if p.is_file())
    return list(dict.fromkeys(result))


def memory():
    values = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith(('MemAvailable:', 'MemTotal:')):
            values[line.split(':')[0]] = int(line.split()[1]) * 1024
    group_text = Path('/proc/self/cgroup').read_text()
    rows = {}
    headrooms = [values['MemAvailable']]
    # cgroup v2: record every ancestor including the root, not only the leaf.
    v2 = next((line.split('::', 1)[1] for line in group_text.splitlines() if '::' in line), None)
    if v2 is not None:
        base = Path('/sys/fs/cgroup')
        node = base / v2.lstrip('/')
        while node == base or base in node.parents:
            row = {}
            for name in ('memory.max', 'memory.high', 'memory.current', 'memory.events'):
                p = node / name
                if p.exists():
                    row[name] = p.read_text().strip()
            rows[str(node)] = row
            current = int(row.get('memory.current', '0'))
            for key in ('memory.max', 'memory.high'):
                limit = row.get(key, 'max')
                if limit != 'max':
                    headrooms.append(max(0, int(limit) - current))
            if node == base:
                break
            node = node.parent
    else:
        # Refuse an execution with unknown effective controller limits.
        values['controller_gap'] = 'cgroup-v1/unrecognized; reviewer must provide faithful controller monitoring'
    return dict(values, cgroup_text=group_text, cgroups=rows,
                effective_available_bytes=min(headrooms), reserve_bytes=RESERVE)


def process_table():
    result = {}
    for directory in Path('/proc').iterdir():
        if not directory.name.isdigit():
            continue
        try:
            raw = (directory / 'stat').read_text()
            tail = raw[raw.rfind(')') + 2:].split()
            result[int(directory.name)] = (int(tail[1]), int(tail[19]),
                                           int(tail[21]) * os.sysconf('SC_PAGE_SIZE'))
        except (OSError, ValueError, IndexError):
            pass
    return result


def stop_owned(process, tracked):
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    for signum in (signal.SIGTERM, signal.SIGKILL):
        table = process_table()
        for pid, start in tracked.items():
            if pid in table and table[pid][1] == start:
                try:
                    os.kill(pid, signum)
                except ProcessLookupError:
                    pass
        if signum == signal.SIGTERM:
            time.sleep(.2)
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        table = process_table()
        live = []
        for pid, identity in tracked.items():
            if pid not in table or table[pid][1] != identity:
                continue
            try:
                raw = Path('/proc/%d/stat' % pid).read_text()
                if raw[raw.rfind(')') + 2:].split()[0] != 'Z':
                    live.append(pid)
            except OSError:
                pass
        process.poll()  # Reap our direct child when it has exited.
        if not live:
            break
        time.sleep(.05)
    if process.poll() is None:
        try:
            process.wait(timeout=.5)
        except subprocess.TimeoutExpired:
            pass


def _run_impl(argv, prefix, timeout, gib, env):
    before = memory()
    record = {'argv': argv, 'cwd': str(ROOT), 'PATH': env['PATH'],
              'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
              'wall_cap_s': timeout, 'address_space_bytes': gib * 1024 ** 3,
              'memory_scope': 'inherited per-process RLIMIT_AS, not tree cap',
              'memory_before': before, 'sampling_period_s': .5, 'pid_namespace': os.readlink('/proc/self/ns/pid')}
    if 'controller_gap' in before or before['effective_available_bytes'] < (gib * 1024 ** 3 + RESERVE):
        record.update(status='not-run', reason='insufficient-memory-for-cap-plus-30GiB-reserve', exit=None, wall_s=0)
        write(prefix.with_suffix('.command.json'), record)
        return record
    prefix.parent.mkdir(parents=True, exist_ok=True)
    stop_file = next((folder / 'STOP' for folder in prefix.parents if (folder / 'frozen-plan.json').is_file()), None)
    def limit():
        os.setsid()
        resource.setrlimit(resource.RLIMIT_AS, (gib * 1024 ** 3,) * 2)
    start = time.monotonic()
    tracked = {}
    peak = samples = 0
    reason = None
    with prefix.with_suffix('.stdout').open('w') as out, prefix.with_suffix('.stderr').open('w') as err, prefix.with_suffix('.memory.jsonl').open('w') as monitor:
        proc = subprocess.Popen(['/usr/bin/time', '-v', '-o', str(prefix.with_suffix('.time'))] + argv,
                                cwd=ROOT, env=env, stdout=out, stderr=err, preexec_fn=limit)
        interruption = None
        try:
            while proc.poll() is None:
                table = process_table()
                if proc.pid in table:
                    tracked.setdefault(proc.pid, table[proc.pid][1])
                while True:
                    count = len(tracked)
                    for pid, (parent, identity, rss) in table.items():
                        if parent in tracked and parent in table and table[parent][1] == tracked[parent]:
                            tracked.setdefault(pid, identity)
                    if len(tracked) == count:
                        break
                rss = sum(table[pid][2] for pid, identity in tracked.items()
                          if pid in table and table[pid][1] == identity)
                peak = max(peak, rss)
                sample = memory()
                samples += 1
                monitor.write(json.dumps(dict(sample, elapsed_s=time.monotonic() - start, sampled_descendant_rss_sum_bytes=rss, owned_pid_starttimes=sorted(tracked.items()), process_group=proc.pid)) + '\n')
                monitor.flush()
                if stop_file and stop_file.exists():
                    reason = 'reviewer-checkpoint-stop'
                elif sample['effective_available_bytes'] < RESERVE:
                    reason = 'resource-reserve-stop'
                elif time.monotonic() - start >= timeout:
                    reason = 'outer-wall-cap'
                if reason:
                    stop_owned(proc, tracked)
                    break
                time.sleep(.5)
        except BaseException as exc:
            interruption = {'type': type(exc).__name__, 'text': str(exc)}
            reason = 'driver-interrupted'
        finally:
            if proc.poll() is None or interruption:
                stop_owned(proc, tracked)
            table = process_table()
            remaining = []
            zombies = []
            for pid, identity in tracked.items():
                if pid not in table or table[pid][1] != identity:
                    continue
                try:
                    raw = Path('/proc/%d/stat' % pid).read_text()
                    state = raw[raw.rfind(')') + 2:].split()[0]
                except OSError:
                    continue
                (zombies if state == 'Z' else remaining).append({'pid': pid, 'starttime': identity, 'state': state})
            write(prefix.with_suffix('.cleanup.json'), {'pid_namespace': os.readlink('/proc/self/ns/pid'),
                  'owned_pid_starttimes': sorted(tracked.items()), 'process_group': proc.pid,
                  'remaining_owned_processes': remaining, 'terminated_owned_zombies': zombies, 'interruption': interruption})
            if remaining:
                record.update(status='incomplete', exit=proc.poll(), outer_stop=reason,
                              wall_s=time.monotonic() - start,
                              cleanup_error='owned process identity remains after bounded cleanup',
                              sampled_tree_rss={'peak_sum_rss_bytes': peak, 'samples': samples},
                              memory_after=memory())
                write(prefix.with_suffix('.command.json'), record)
                raise RuntimeError('owned process identity remains after bounded cleanup')
        exit_code = proc.wait()
    record.update(status='completed' if exit_code == 0 and not reason else 'incomplete',
                  exit=exit_code, outer_stop=reason, wall_s=time.monotonic() - start,
                  sampled_tree_rss={'peak_sum_rss_bytes': peak, 'samples': samples,
                                    'method': 'sampled descendant RSS sum; shared pages counted repeatedly; short peaks may be missed'},
                  memory_after=memory())
    timing = prefix.with_suffix('.time')
    match = re.search(r'Maximum resident set size \(kbytes\):\s*(\d+)', timing.read_text()) if timing.exists() else None
    record['max_single_process_rss_kb'] = int(match[1]) if match else None
    write(prefix.with_suffix('.command.json'), record)
    if interruption:
        raise RuntimeError('hardware stage interrupted and safely reaped; no next task')
    return record


def read_profile_prefix(path):
    """Preserve raw JSONL elsewhere; decode only the complete valid prefix."""
    path = Path(path)
    records = []
    truncated = None
    if not path.exists():
        return {'records': records, 'status': 'missing', 'reason': 'profile file absent'}
    for number, raw in enumerate(path.read_bytes().splitlines(keepends=True), 1):
        if not raw.endswith(b'\n'):
            truncated = {'line': number, 'reason': 'unterminated final line'}
            break
        try:
            row = json.loads(raw)
            if not isinstance(row, dict):
                raise ValueError('profile record is not an object')
        except (ValueError, UnicodeDecodeError) as exc:
            truncated = {'line': number, 'reason': str(exc)}
            break
        records.append(row)
    return {'status': 'complete-prefix' if truncated else 'complete-jsonl',
            'records': records, 'truncation': truncated,
            'raw_path': str(path), 'raw_sha256': sha(path),
            'timing_note': 'nested inclusive intervals must not be summed as total cost'}


def run(argv, prefix, timeout, gib, env):
    """Always persist an outer command record, including finally exceptions."""
    start = time.monotonic()
    started = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    failure = None
    try:
        return _run_impl(argv, prefix, timeout, gib, env)
    except BaseException as exc:
        chain = []
        current = exc
        seen = set()
        while current is not None and id(current) not in seen:
            seen.add(id(current))
            chain.append({'type': type(current).__name__, 'reason': str(current)})
            current = current.__cause__ or current.__context__
        failure = {'type': type(exc).__name__, 'reason': str(exc), 'exception_chain': chain}
        raise
    finally:
        end = time.monotonic()
        command_path = prefix.with_suffix('.command.json')
        record = load(command_path) if command_path.exists() else {
            'argv': argv, 'cwd': str(ROOT), 'PATH': env['PATH'],
            'started_utc': started, 'status': 'incomplete', 'exit': None,
            'wall_cap_s': timeout, 'address_space_bytes': gib * 1024 ** 3,
            'missing_measurement_reason': 'command implementation failed before final record'}
        record.update(monotonic_start_s=start, monotonic_end_s=end,
                      finished_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                      total_driver_wall_s=end-start,
                      command_wall_scope='outer command including bounded cleanup; preparation before run excluded')
        if failure:
            record.update(status='incomplete', driver_exception=failure,
                          wall_s=end-start)
            cleanup_path = prefix.with_suffix('.cleanup.json')
            if not cleanup_path.exists():
                write(cleanup_path, {'status': 'cleanup-record-missing',
                                    'reason': failure,
                                    'per_pid_cleanup_verified': False})
        elif record.get('status') != 'not-run':
            record['wall_s'] = end-start
        write(command_path, record)


def verify_identity(plan):
    errors = [path for path, digest in plan['input_hashes'].items() if not Path(path).is_file() or sha(path) != digest]
    manifest = Path(plan['runtime_manifest'])
    if sha(manifest) != plan['runtime_manifest_sha256']:
        errors.append('runtime manifest bytes changed')
    for point in plan['points']:
        if headers(point['design']) != point['include_files']:
            errors.append(point['design']['design'] + ' include directory file set changed')
    frozen = load(manifest)
    for row in frozen['files']:
        path = Path(row['path'])
        if not path.is_absolute():
            path = ROOT / path
        if not path.is_file() or sha(path) != row['sha256']:
            errors.append(str(path))
    if errors:
        raise ValueError('frozen identity mismatch: ' + repr(errors))
    return {'runtime_manifest_sha256': sha(manifest), 'input_files_verified': len(plan['input_hashes']),
            'runtime_files_verified': len(frozen['files']), 'binary_sha256': sha(ROOT / 'build/veval')}


def route_evidence(graph_records, relations, printed):
    """Inventory evidence, not a new qualifier: consume public-reader checks.

    Native blocked/partial and restored field-full paths coexist. Keep all
    paths; a validated exact /3 product does not inherit the native grade.
    Role comes from the actual parsed product, so restored assume is never
    promoted to a property assertion candidate.
    """
    matching_rows = (graph_records.get((printed['source_entry'], printed['instance']), [])
                     if isinstance(graph_records, dict) else [row for row in graph_records
                       if row['entry'] == printed['source_entry'] and row['instance'] == printed['instance']])
    matching = sorted(matching_rows,
                      key=lambda row: json.dumps(row, sort_keys=True))
    certificates = []
    for record in relations:
        validation = record.get('_field_validation') or {}
        product = validation.get('product') or {}
        if (record.get('schema') != 'consflow-symeval/3' or not validation.get('checked')
                or record.get('status') != 'full'
                or record.get('instance') != printed['instance']
                or record.get('source_property') != printed['source_entry']
                or record.get('field', {}).get('derived_entry') != printed['printed_source_entry']):
            continue
        if (product.get('label') == printed['label'] and product.get('role') == printed['keyword']
                and product.get('body') == printed['body']
                and product.get('clock') == printed['clock'] and product.get('edge') == printed['clock_edge']
                and Path(product.get('product_file', '')).resolve() == Path(printed['product']).resolve()
                and product.get('product_sha256') == printed['product_sha256']):
            certificates.append({'record_id': record['id'], 'derived_entry': printed['printed_source_entry'],
                                 'checked': True, 'status': record['status'], 'product': product})
    if len(certificates) > 1:
        raise ValueError('ambiguous public-reader full field product identity')
    field_ids = {row['id'] for row in relations if row.get('schema') == 'consflow-symeval/3' and row.get('id')}
    native_full = [row for row in matching if row['result'] == 'full'
                   and not any(hop.get('relation') in field_ids for hop in row.get('route', []))]
    # For a derived product only its own validated full certificate supplies
    # completeness; a different full native path cannot license that product.
    restored = printed['printed_source_entry'] != printed['source_entry']
    full = bool(certificates) if restored else bool(native_full)
    return {'complete_source_restatement': full, 'all_source_instance_routes': matching,
            'native_full_routes': native_full, 'validated_full_field': certificates,
            'printed_role': printed['keyword'],
            'complete_assertion_candidate': full and printed['keyword'] == 'assert'}


def coverage_opportunities(graph_records, printed_rows):
    """One source+instance+actual role opportunity, separate from raw routes.

    If a product emits a role at a pair, use that actual role; blocked native
    routes cannot invent an extra assert opportunity beside a restored assume.
    Pairs with no emitted product have role not-emitted. Full comes only from
    the inventory's native-full/exact-reader-full evidence; otherwise partial
    if any route is partial, and blocked if all recorded routes are blocked.
    Unknown grades stay unavailable. This is coverage, not proof qualification.
    """
    routes = {}
    for row in graph_records:
        routes.setdefault((row['entry'], row['instance']), []).append(row)
    emitted = {}
    for row in printed_rows:
        emitted.setdefault((row['source_entry'], row['instance']), {}).setdefault(row['keyword'], []).append(row)
    result = []
    for source, instance in sorted(set(routes) | set(emitted), key=lambda pair: (pair[0] or '', pair[1] or '')):
        raw = routes.get((source, instance), [])
        grades = {row['result'] for row in raw}
        roles = emitted.get((source, instance)) or {'not-emitted': []}
        for role, products in sorted(roles.items()):
            full = any(row['route_evidence']['complete_source_restatement'] for row in products)
            grade = ('full' if full else 'partial' if 'partial' in grades
                     else 'blocked' if grades == {'blocked'} else 'unavailable')
            result.append({'source_entry': source, 'instance': instance, 'role': role,
                           'available_restatement': grade,
                           'raw_route_count': len(raw), 'raw_route_grades': sorted(grades),
                           'complete_product_labels': sorted({row['label'] for row in products
                                  if row['route_evidence']['complete_source_restatement']}),
                           'rule': 'any matched complete actual-role product => full; else native partial => partial; else all blocked => blocked; other/missing evidence => unavailable'})
    return result


def inventory(point, destination):
    sys.path.insert(0, str(ROOT / 'scripts'))
    import consflow_lift as lift
    import consflow_product as products
    log = Path(point['log'])
    graph = load(log / 'graph.json')
    transports = load(log / 'transport.json')['transports']
    index = load(Path(point['jobs']) / 'index.json')
    sources = load(point['source_inventory'])
    expected = {row['entry']: row for row in sources['entries']}
    nodes = {row['instance']: row for row in graph['nodes']}
    root = point['design']['root_instance']
    def depth(instance):
        seen = set()
        count = 0
        while instance != root:
            if instance in seen or instance not in nodes or not nodes[instance].get('parent'):
                return None
            seen.add(instance)
            instance = nodes[instance]['parent']
            count += 1
        return count
    relations = lift.symeval_records(str(log))
    # Existing product-bound field validator is the only derived-source mapping authority.
    derived = {}
    for row in relations:
        if (row.get('schema') == 'consflow-symeval/3'
                and row.get('_field_validation', {}).get('checked')
                and row.get('field', {}).get('derived_entry')):
            key = (row['field']['derived_entry'], row['instance'])
            source = row['source_property']
            if key in derived and derived[key] != source:
                raise ValueError('ambiguous field original-source identity at actual instance')
            derived[key] = source
    routes = graph.get('records', [])
    routes_by_pair = {}
    for row in routes:
        routes_by_pair.setdefault((row['entry'], row['instance']), []).append(row)
    printed = {}
    for path in index.get('products', []):
        head, entries = products.parse_product(path)
        for entry in entries:
            original = derived.get((entry['source_entry'], head['instance']), entry['source_entry'])
            key = (original, head['instance'], entry['keyword'], entry['label'])
            printed[key] = {'source_entry': original, 'printed_source_entry': entry['source_entry'], 'instance': head['instance'],
                            'keyword': entry['keyword'], 'label': entry['label'],
                            'relative_depth': depth(head['instance']), 'product': path,
                            'body': entry['body'], 'design_binding': entry.get('design_binding'), 'clock': entry['clock'],
                            'clock_edge': entry['clock_edge'], 'product_sha256': sha(path)}
    for row in printed.values():
        row['source_identity_status'] = 'original-source' if row['source_entry'] in expected else 'derived-or-unrecognized-source'
        row['coverage_exclusion_reason'] = None
        if row['source_entry'] is None:
            valid, reason = products.check_design_binding(dict(row, text=row['body']), nodes.get(row['instance'], {}))
            row['design_binding_validation'] = {'checked': valid, 'reason': reason}
            row['source_identity_status'] = 'validated-fixed-design-fact' if valid else 'missing-source-identity'
            row['coverage_exclusion_reason'] = ('fixed design fact has no original authored source identity' if valid else 'missing source identity: ' + str(reason))
        row['route_evidence'] = route_evidence(routes_by_pair, relations, row)
    write(destination / 'printed-entry-inventory.json', list(printed.values()))
    write(destination / 'unmatched-printed-identities.json', [row for row in printed.values() if row['source_entry'] not in expected])
    identity_gaps = [row for row in printed.values() if row['source_identity_status'] == 'missing-source-identity']
    if identity_gaps:
        raise ValueError('unclassified printed entries missing source identity; see preserved printed-entry-inventory.json')
    placements = []
    for source in sources['entries']:
        if source['kind'] != 'P':
            continue
        candidates = []
        excluded = []
        for printed_row in printed.values():
            if printed_row['source_entry'] != source['entry'] or printed_row['keyword'] != 'assert':
                continue
            route = printed_row['route_evidence']
            d = printed_row['relative_depth']
            reasons = []
            if not route['complete_source_restatement']:
                reasons.append('neither native full route nor exact public-reader validated full field product')
            if d is None:
                reasons.append('outside design-under-study parent chain')
            matching = [row for row in index['jobs']
                        if row['source_entry'] == printed_row['printed_source_entry']
                        and row['instance'] == printed_row['instance'] and row['label'] == printed_row['label']]
            if len(matching) > 1:
                raise ValueError('ambiguous actual Job for printed assertion')
            skipped = [row for row in index.get('skipped', [])
                       if row.get('instance') == printed_row['instance']
                       and (row.get('source_entry') == printed_row['printed_source_entry']
                            or (not row.get('source_entry') and row.get('label') == printed_row['label']))]
            ready = matching[0] if matching else None
            candidate = dict(printed_row, original_source_entry=source['entry'],
                             excluded_reasons=reasons, job=ready,
                             job_path=str(Path(point['jobs']) / ready['file']) if ready else None,
                             job_preparation_status='ready' if ready else 'refused-or-unavailable',
                             job_preparation_reasons=skipped if skipped else ([] if ready else [{'reason': 'no Job produced for this exact printed assertion; inspect generator stderr/index'}]))
            (excluded if reasons else candidates).append(candidate)
        # Select before inspecting Job readiness. A refused deepest assert stays
        # selected and cannot be silently replaced by a shallower ready Job.
        candidates.sort(key=lambda row: (-row['relative_depth'], row['instance'], row['label'], row['printed_source_entry'] or ''))
        placements.append({'source': source, 'selected': candidates[0] if candidates else None,
                           'selection_basis': 'full actual printed assertion FIRST; real parent depth descending then instance/label/source identity ascending; Job readiness never changes selected depth',
                           'selected_placement_kind': ('root-fallback' if candidates and candidates[0]['relative_depth'] == 0 else 'below-root' if candidates else 'unavailable'),
                           'source_landing_counts': dict(Counter('%s/%s' % (row['result'], 'assume-here' if row.get('assume_here') else 'assert-or-not-emitted') for row in transports if row['property'] == source['entry'])),
                           'skipped_jobs_for_source': [row for row in index.get('skipped', []) if derived.get((row.get('source_entry'), row.get('instance')), row.get('source_entry')) == source['entry']],
                           'all_candidates': candidates, 'excluded_printed_assertions': excluded,
                           'unavailable_reason': None if candidates else 'no full source-matched printed assertion; original P retained'})
    # Route/grade/role records coexist. Exact duplicates may be deduplicated,
    # but never overwrite distinct native/restored paths by source+instance.
    unique = {json.dumps(row, sort_keys=True): row for row in transports}
    observed = {row['property'] for row in transports}
    reach = load(log / 'reach.json') if (log / 'reach.json').exists() else None
    opportunities = [row for row in coverage_opportunities(routes, list(printed.values()))
                     if row['source_entry'] in expected]
    write(destination / 'coverage-opportunities.json', opportunities)
    summary = {'source_counts': sources['counts'], 'original_P_denominator': len(placements),
               'source_missing_in_transport': sorted(set(expected) - observed),
               'extra_transport_entries': sorted(observed - set(expected)),
               'raw_route_histogram': {'distinct_transport_records': len(unique),
                                       'all_graph_route_records': len(routes),
                                       'graph_grades': dict(Counter(row['result'] for row in routes)),
                                       'transport_grades': dict(Counter(row['result'] for row in unique.values())),
                                       'transport_kind_role_grade': dict(Counter('%s/%s/%s' % (expected.get(row['property'], {}).get('kind', 'derived-or-internal'), 'assume-here' if row.get('assume_here') else 'assert-or-not-emitted', row['result']) for row in unique.values())),
                                       'stop_reasons': dict(Counter(row.get('stop_reason', '') for row in routes)),
                                       'scope': 'raw paths may coexist; never sum as independent coverage opportunities'},
               'coverage_comparison': {'unique_source_instance_actual_role': len(opportunities),
                                       'restatement_grades': dict(Counter(row['available_restatement'] for row in opportunities)),
                                       'source_kind_role_grade': dict(Counter('%s/%s/%s' % (expected.get(row['source_entry'], {}).get('kind', 'derived-or-internal'), row['role'], row['available_restatement']) for row in opportunities)),
                                       'opportunities_artifact': str(destination / 'coverage-opportunities.json'),
                                       'scope': 'ports-only/full observed original-source placement coverage; untouched rows remain in reach inventory; original P/A denominator independent'},
               'graph_nodes': len(nodes), 'job_ready': len(index['jobs']),
               'job_skipped_or_refused_count': len(index.get('skipped', [])),
               'job_skipped_or_refused_by_kind': dict(Counter(row.get('kind', 'unspecified') for row in index.get('skipped', []))),
               'job_skipped_or_refused': index.get('skipped', []),
               'actual_complete_restored_field_role_counts': dict(Counter(row['keyword'] for row in printed.values() if row['route_evidence']['validated_full_field'])),
               'actual_printed_role_counts': dict(Counter('%s/%s' % (expected.get(row['source_entry'], {}).get('kind', 'derived-or-internal'), row['keyword']) for row in printed.values())),
               'printed_source_identity_counts': dict(Counter(row['source_identity_status'] for row in printed.values())),
               'coverage_excluded_printed_entries': [row for row in printed.values() if row['coverage_exclusion_reason']],
               'selected_placement_counts': dict(Counter(row['selected_placement_kind'] for row in placements)),
               'selected_depth_role_job_counts': dict(Counter('%s/%s/%s' % (row['selected']['relative_depth'], row['selected']['keyword'], row['selected']['job_preparation_status']) for row in placements if row['selected'])),
               'P_with_full_printed_assert': sum(bool(row['selected']) for row in placements),
               'P_without_full_printed_assert': sum(not row['selected'] for row in placements),
               'selected_assert_job_ready': sum(bool(row['selected'] and row['selected']['job']) for row in placements),
               'selected_assert_job_refused_or_unavailable': sum(bool(row['selected'] and not row['selected']['job']) for row in placements),
               'source_qualified_conclusions': None, 'qualification_note': 'E1 inventory only; no proof/fold qualification rules introduced',
               'symeval_summary': load(log / 'symeval_summary.json') if (log / 'symeval_summary.json').exists() else None,
               'relation_records': len(relations), 'reach_inventory': reach,
               'source_missing_in_reach': sorted(set(expected) - {row['entry'] for row in (reach or {}).get('entries', [])}),
               'effective_config': str(log / 'effective_config.json')}
    write(destination / 'placements.json', placements)
    write(destination / 'inventory.json', summary)
    write(destination / 'inventory-artifacts.json', {str(path): sha(path) for path in
          [log / 'graph.json', log / 'transport.json', log / 'effective_config.json', Path(point['jobs']) / 'index.json', destination / 'placements.json']})
    return summary

