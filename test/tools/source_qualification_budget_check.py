#!/usr/bin/env python3
"""Budget/call-boundary controls only: mocked clock/frontend, no RTL proof."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import source_sigma as sigma
import consflow_lift as lift

checks = []
def check(value, name):
    checks.append({'name': name, 'pass': bool(value)})
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
class Clock:
    value = 100.0
    def __call__(self):
        return self.value
    def spend(self, seconds):
        self.value += seconds
clock = Clock()

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    (root / 'build').mkdir()
    # Placeholder bytes are never executed; only real byte identity is used.
    (root / 'build/veval').write_bytes(b'mocked-frontend-not-executable')
    design = root / 'design.v'
    design.write_text('module design; endmodule\n')
    frontend = {'top': 'design', 'file_order': [str(design)],
                'input_identities': [{'path': str(design), 'sha256': digest(design)}]}
    calls = []
    def reader(command, **kwargs):
        calls.append(kwargs['timeout'])
        clock.spend(0.25)
        return SimpleNamespace(returncode=0, stdout='{"edges": []}', stderr='')
    with patch.object(sigma, 'ROOT', root), patch.object(sigma.time, 'monotonic', clock), patch.object(sigma.subprocess, 'run', reader):
        sigma._CACHE.clear()
        value, audit = sigma.read(frontend, True)
        check(value is not None and calls[-1] == 20 and audit['budget_source'] == 'legacy-default', 'omission keeps finite20 legacy-default')
        old_wall = audit['wall_s']
        value, hit = sigma.read(frontend, True, timeout_s=3)
        check(value is not None and hit['cache_hit'] and hit['wall_s'] == 0 and hit['production_wall_s'] == old_wall and len(calls) == 1, 'cache hit charges current verification only and references original production cost')
        check(hit['phase_cap_s'] is None and hit['address_space_bytes'] is None and hit['production_address_space_bytes'] == 8 * 1024**3, 'hit does not claim a new subprocess cap or memory measurement')
        for invalid in [0, -1, float('nan'), float('inf'), True, 'bad']:
            before = len(calls)
            value, audit = sigma.read(frontend, True, timeout_s=invalid)
            check(value is None and len(calls) == before, 'invalid read cap refuses before cache: %r' % invalid)
        value, audit = sigma.read(frontend, True, deadline=clock.value)
        check(value is None and 'exhausted' in audit['reason'], 'expired deadline refuses even with a valid cache')
        design.write_text('module changed; endmodule\n')
        value, audit = sigma.read(frontend, True)
        check(value is None and 'input bytes' in audit['reason'] and len(calls) == 1, 'cache content identity remains fail-closed')
        design.write_text('module design; endmodule\n')
        omitted = sigma.QualificationBudget()
        with omitted.stage('legacy-many-reads') as stage:
            clock.spend(25)
            value, audit = sigma.read(frontend, True)
        check(value is not None and stage.reason is None and omitted.remaining_s is None and audit['budget_source'] == 'legacy-default', 'omitted stage adds no total cap to old per-read20 behavior')
        sigma._CACHE.clear()
        budget = sigma.QualificationBudget(1, 10)
        with budget.stage('first'):
            clock.spend(0.1)
            value, audit = sigma.read(frontend, True)
        check(value is not None and abs(calls[-1] - 0.9) < 1e-9, 'actual subprocess timeout is min(read cap, stage remaining)')
        check(abs(budget.remaining_s - 0.65) < 1e-9, 'stage charges identity/frontend qualification wall')
        clock.spend(5)  # Represents a solver between consecutive stages.
        with budget.stage('second') as stage:
            check(abs(stage.deadline - clock.value - 0.65) < 1e-9, 'next stage gets prior remaining only; solver gap excluded')
            clock.spend(0.2)
            value, audit = sigma.read(frontend, True)
        check(value is not None and len(calls) == 2 and abs(budget.remaining_s - 0.45) < 1e-9, 'same content hit consumes same invocation remaining without resetting')
        sigma._CACHE.clear()
        def timeout(command, **kwargs):
            calls.append(kwargs['timeout'])
            clock.spend(kwargs['timeout'])
            raise subprocess.TimeoutExpired(command, kwargs['timeout'])
        with patch.object(sigma.subprocess, 'run', timeout):
            budget = sigma.QualificationBudget(0.5)
            with budget.stage('timeout') as stage:
                value, audit = sigma.read(frontend, True)
            check(value is None and audit['argv'] and audit['binary_sha256'] and audit['inputs'] and stage.reason and budget.remaining_s == 0, 'timeout preserves input/native/read audit and exhausts stage')
        for invalid in [0, -1, float('nan'), float('inf')]:
            budget = sigma.QualificationBudget(invalid)
            with budget.stage('invalid') as stage:
                value, audit = sigma.read(frontend, True)
            check(value is None and stage.reason, 'invalid invocation budget refuses: %r' % invalid)

# Actual public fold wrapper: an expired stage cannot keep a helper's proof.
# CONTROLLED ledger fixture: use a saved landing's actual member shape.
# A verified source necessarily has evidence; an empty landing list cannot
# exercise promotion revocation and must instead retain not-generated.
shape = json.loads((ROOT/'test/corpora/qualification-support-evaluation/actual-support-shape.json').read_text())['cases'][0]
r = shape['result']
landing = {'instance':r['target']['instance'], 'attempt':r['identity']['attempt_id'],
           'job_id':r['identity']['job_id'], 'outcome':r['outcome'], 'verdict':r['verdict'],
           'method':r['evidence']['method_token'], 'result_ref':shape['ref']['path'],
           'd2':{'eligible':True, 'reasons':[]}, 'history':{}, 'root_context':None}
ledger = {'proof_nodes': [{'d2': {'eligible': True, 'reasons': []}}],
          'properties': [{'arms': [{'source': {'status': 'verified', 'landings': [landing]}}]}],
          'attempts': [{'verdict': 'proved'}]}
with patch.object(sigma.time, 'monotonic', clock), patch.object(lift, '_build', lambda *a: copy.deepcopy(ledger)):
    folded = lift.build({}, [], None, [], qualification=0)
    check(not folded['proof_nodes'][0]['d2']['eligible'] and folded['properties'][0]['arms'][0]['source']['status'] == 'unknown' and folded['attempts'][0]['verdict'] == 'proved', 'public fold refuses invalid qualification while preserving raw Result truth')

# Actual replay-chain call order, with mocked Results/evaluator. No solver runs.
node = SimpleNamespace(entry='source.p', instance='leaf', attempt_id='leaf0', job_id='j0', path='r0', result={})
class Source:
    arm_id = 'arm'
    def answer(self, entry, ancestor):
        clock.spend(5)
        return 'executed', {'result': {'timing': {'elapsed_s': 5}}, 'result_ref': ancestor, 'job_id': ancestor, 'note': 'mocked solver result'}
static = SimpleNamespace(ancestors=lambda i: ['middle', 'root'], design_under_study=lambda: 'root')
def proof(arm, result, path):
    return SimpleNamespace(outcome='completed', verdict='refuted', attempt_id=path, proof_id=path, job_id=path)
def evaluate(*args):
    clock.spend(0.25)
    return lift.Judgement(True, 'unconditional')
with patch.object(sigma.time, 'monotonic', clock), patch.object(lift, 'ProofNode', proof), patch.object(lift, 'Index', lambda *a: None), patch.object(lift, 'evaluate', evaluate), patch.object(lift, 'audited_refutation', lambda n: (True, 'mocked')):
    budget = sigma.QualificationBudget(1)
    record = lift.replay_chain(node, static, Source(), [], qualification=budget)
    check(record['stop_reason'] == 'root-reached' and record['cost_s'] == 10 and abs(budget.remaining_s - 0.5) < 1e-9, 'public replay uses two shared qualification stages; ten solver seconds excluded')
    def context(*args):
        clock.spend(0.6)
        return {'confirmed': True, 'reasons': []}
    with patch.object(lift, 'root_context', context):
        report = lift.qualified_root_context(node, static, [], budget)
    check(not report['confirmed'] and budget.remaining_s == 0, 'tail root-context stage cannot grant after shared remaining expires')

# Real Runner ownership/save/resume and run_arm call wiring, with mocked
# preparation and solver calls only. These are mechanism tests, not RTL runs.
with tempfile.TemporaryDirectory() as directory, patch.object(sigma.time, 'monotonic', clock):
    root = Path(directory)
    manifest = {'run_id': 'budget-probe', 'inputs': {'design': []},
                'stages': {'guarantees': False, 'replay': True}}
    arm = {'arm_id': 'workflow', 'role': 'workflow'}
    log = root/'log';log.mkdir()
    static = SimpleNamespace(design_under_study=lambda: 'root', nodes={'leaf': {'depth': 1}})
    index = {'jobs': [{'source_entry':'top.p%d' % i,'instance':'leaf','label':'p%d' % i,
                       'job_id':'job%d' % i,'file':'job%d.json' % i} for i in (1,2)], 'skipped': []}
    ready = {'log':str(log),'out':str(root/'products'),'measurement_scope':'ready-products',
             'transport_s':None,'transport_reason':'mocked preparation','ready_utc':'probe',
             'ready_monotonic':clock.value}
    produced=[]
    def rebuild(*a):
        clock.spend(0.25)
        value=copy.deepcopy(ledger);value['proof_nodes']=[];value['properties']=[];value['attempts']=[{'arm_id':'workflow','attempt_id':'raw','verdict':'proved'}]
        produced.append(value)
        return value
    replay_seen=[]
    def replay(runner,*a):
        replay_seen.append(runner.qualification)
        clock.spend(5) # mocked solver gap, not a qualification stage
        with runner.qualification.stage('run.replay-probe'):
            clock.spend(0.25)
    def solve(runner,item):
        clock.spend(5)
        return None
    budget=sigma.QualificationBudget(0.8)
    with patch.object(lift,'prepare_inputs',lambda *a:ready), patch.object(lift,'static_map',lambda *a:static), patch.object(lift,'generate_jobs',lambda *a:index), patch.object(lift,'read_proof_nodes',lambda *a:[]), patch.object(lift,'queue_order',lambda rows,*a:rows), patch.object(lift.Runner,'run_item',solve), patch.object(lift,'_build',rebuild), patch.object(lift,'symeval_records',lambda *a:[]), patch.object(lift,'run_replay_stage',replay):
        done=lift.run_arm(manifest,arm,str(root/'ledger.json'),str(root/'work'),qualification=budget)
    check(done.qualification is budget and replay_seen==[budget] and len(budget.stages)==4 and budget.remaining_s==0,
          'actual run_arm incremental/final rebuild and replay share one registered object; solver gaps excluded')
    audit=json.loads(Path(budget.audit_path).read_text())
    check(audit['remaining_s']==0 and len(audit['stages'])==4 and sum(x['wall_s'] for x in audit['stages'])==1,
          'actual Runner persists shared invocation remainder/stages alongside ledger')
    check(all(x['attempts'][0]['verdict']=='proved' for x in produced),
          'run budget exhaustion does not mutate raw mocked Result verdicts')
    resumed=sigma.QualificationBudget(0.8);resumed.resume(budget.audit_path,True)
    with resumed.stage('after-resume') as stage:
        value,audit=sigma.from_job({})
    check(value is None and stage.reason and len(stage.reads)==1 and resumed.remaining_s==0,
          'explicit resumed exhausted invocation cannot reset allowance; early refusal is audited')
    changed=sigma.QualificationBudget(1);changed.resume(budget.audit_path,True)
    check(changed.remaining_s==0 and 'registration differs' in changed.reason,
          'changed resume registration refuses instead of increasing allowance')
    missing=sigma.QualificationBudget(1);missing.resume(root/'absent.json',True)
    check(missing.remaining_s==0 and 'lacks audit' in missing.reason,
          'explicit resumed ledger without budget audit refuses')
    incomplete=root/'incomplete.json';open_budget=sigma.QualificationBudget(1)
    open_budget.audit_path=str(incomplete)
    with open_budget.stage('open'):
        saved=json.loads(incomplete.read_text())
    incomplete.write_text(json.dumps(saved))
    recovered=sigma.QualificationBudget(1);recovered.resume(incomplete,True)
    check(recovered.remaining_s==0 and 'unfinished' in recovered.reason,
          'persisted open qualification stage cannot be promoted on resume')
    failed=sigma.QualificationBudget(2)
    with failed.stage('invalid-binding') as stage:
        value,audit=sigma.from_job({})
    check(value is None and len(stage.reads)==1 and stage.reads[0]['phase']=='pre-read-binding' and 'config' in stage.reads[0]['reason'],
          'missing config is audited as attempted pre-read binding')
    invalid=sigma.QualificationBudget(0)
    with invalid.stage('invalid-total') as stage:
        value,audit=sigma.read({})
    check(value is None and len(stage.reads)==1 and stage.reads[0]['reason'],
          'invalid direct-read total is audited before cache/subprocess')

print(json.dumps({'scope': 'mocked call/clock/frontend budget controls, no real sigma/RTL/backend proof',
                  'checks': checks, 'passed': sum(c['pass'] for c in checks), 'total': len(checks)}, indent=2))
sys.exit(0 if all(c['pass'] for c in checks) else 1)
