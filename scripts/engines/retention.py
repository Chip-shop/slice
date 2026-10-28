"""Discard solver scratch after verdict checks, retaining bounded diagnostics.

Full waveforms are an opt-in debugging output. Replay rechecks the property at
ancestors; it does not replay waveform values. Audit receipts remain in cell.json.
"""
import os
from pathlib import Path
import shutil

AUDITED = 'audited-not-retained'
TAIL_BYTES = 8192


def debug_enabled():
    return os.environ.get('CONSFLOW_RETAIN_DEBUG') == '1'


def compact(result, result_path):
    """Only a finalized, reaped attempt can release its own scratch files."""
    if result['timing']['cleanup'].get('status') not in (
            'reaped', 'not-needed: every process exited on its own'):
        return dict(bytes_released=0, files=0, errors=['process cleanup incomplete'])
    root = Path(result_path).parent
    engine = root / 'engine'
    removed = 0
    count = 0
    errors = []

    def discard(path):
        nonlocal removed, count
        try:
            if path.is_file() and not path.is_symlink():
                removed += path.stat().st_size
                path.unlink()
                count += 1
        except OSError as exc:
            errors.append(str(exc))

    # Compiler intermediates are never inputs to qualification or replay.
    for work in engine.glob('*.work'):
        for folder in (work / 'model', work / 'src'):
            if folder.is_dir() and not folder.is_symlink():
                try:
                    size = sum(p.stat().st_size for p in folder.rglob('*') if p.is_file())
                    shutil.rmtree(folder)
                    removed += size
                except OSError as exc:
                    errors.append(str(exc))
    discard(engine / 'observation-design.v')
    discard(engine / 'observation-design.il')
    discard(root / 'trace.json')
    for path in engine.rglob('*'):
        if not path.is_file() or path.is_symlink():
            continue
        if path.suffix in ('.vcd', '.yw', '.smtc') or path.name.endswith('_tb.v'):
            discard(path)
        elif path.suffix in ('.stdout', '.stderr', '.log') or path.name == 'logfile.txt':
            try:
                size = path.stat().st_size
                if size > TAIL_BYTES:
                    with path.open('rb') as stream:
                        stream.seek(-TAIL_BYTES, 2)
                        tail = stream.read()
                    header = b'[ConsFlow compact retention: final 8192 bytes of original log]\n'
                    path.write_bytes(header + tail)
                    removed += size - len(header) - len(tail)
                    count += 1
            except OSError as exc:
                errors.append(str(exc))
    # A retained marker records the audit, not a fictional saved waveform.
    trace = result['trace']
    audited = (result['outcome'] == 'completed' and result['verdict'] == 'refuted'
               and result['evidence']['status_token'] != 'refuted-unaudited'
               and (trace.get('normalized') or trace.get('status') == AUDITED))
    trace.update(raw=[], normalized=None, liftable=None,
                 status=AUDITED if audited else 'not-retained',
                 reason=('Backend counterexample checks passed; waveform not retained. '
                         'Ancestor replay rechecks the property.' if audited else
                         trace.get('reason') or 'Compact retention: no saved waveform. Verdict is unchanged.'))
    return dict(bytes_released=removed, files=count, errors=errors)
