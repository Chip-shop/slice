"""Developer-only full readback for sourced scalar observation regressions."""
import json
import os
from pathlib import Path
import subprocess
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from observation_binding import instrument, verify_readback


def development_readback(attempt):
    engine = Path(attempt) / 'engine'
    audit = json.loads((engine / 'cell.json').read_text())['observations']
    lane = engine / 'development-readback'
    lane.mkdir()
    before, expected, after = (lane / name for name in ('before.json', 'expected.json', 'after.json'))
    script = (engine / 'observation.ys').read_text().replace(
        'plugin -i ', 'write_json %s\nplugin -i ' % before).replace(
        'write_verilog -noattr %s' % (engine / 'observation-design.v'), 'write_json %s' % after)
    path = lane / 'check.ys'
    path.write_text(script)
    yosys = Path(os.environ.get('OSS_CAD_BIN', str(Path.home()/'.local/oss-cad-suite/bin'))) / 'yosys'
    with (lane / 'yosys.log').open('w') as log:
        subprocess.run([yosys, '-Q', '-T', '-s', path], stdout=log, stderr=subprocess.STDOUT,
                       timeout=30, check=True)
    original = json.loads(before.read_text())
    calculated, routing = instrument(original, audit['module'], audit['mapping'])
    expected.write_text(json.dumps(calculated))
    maps = verify_readback(calculated, json.loads(after.read_text()))
    # These are explicit test-only products, not a runtime preservation claim.
    return dict(audit, before=str(before), routed=str(expected), after=str(after),
                mapping=routing['mapping'], additions=routing['additions'],
                json_bit_bijections_by_module=maps)
