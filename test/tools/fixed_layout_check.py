#!/usr/bin/env python3
"""T16 sourced fixed-layout production, raw-bit correspondence and consumers.

Original concat_refused/partial hardware and properties stay byte-identical.
Derived corpora name the Coral/PLENA sources and test-only changes explicitly.
Candidate targets below are controlled checker negatives only, never inputs
to the production generator. No benchmark/full-design campaigns are run.
"""
import argparse
import copy
import hashlib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'scripts'), str(ROOT/'test/tools')]
import consflow_local_contracts as dev
import consflow_lift as lift
import consflow_product as product
import local_contracts as relations
import sby_engine
from adapter_common import Report


def target(work, entry, instance):
    for path in (work/'out').glob('*_spec.sv'):
        head, entries = product.parse_product(path)
        if head['instance'] == instance:
            for row in entries:
                if row.get('source_entry') == entry:
                    return dict(row, _ports=relations.port_types(path))
    raise RuntimeError('missing actual product entry '+entry+' @ '+instance)


def typed_check(source, top, entry, instance, body, directory):
    """Re-elaborate actual source and printed SVA; no supplied rebase map.

    The legacy Python sentence parser does not accept width/signing casts.
    The native probe uses original combinational definitions, excludes state
    constraints, checks nonempty context and compares both typed predicates.
    """
    directory.mkdir(parents=True, exist_ok=True)
    body_file = directory/'body.txt'; body_file.write_text(body)
    dev.run([ROOT/'build/field_query_probe', source, '--top', top, '--entry', entry,
             '--instance', instance, '--body-file', body_file, '--all-relations',
             '--out', directory], directory, 'typed-query')
    return json.loads((directory/'check.json').read_text())


def suite(work):
    work = Path(work).resolve(); work.mkdir(parents=True, exist_ok=True)
    started = time.monotonic(); report = Report(); check = report.check
    artifacts = {}; evidence = {'production': {}, 'negatives': {}, 'consumers': {}}
    for top in ('concat_refused_unit', 'partial_unit', 'fixed_layout_missing', 'fixed_layout_probes', 'signed_layout_unit', 'reason_unit', 'cast_layout_unit', 'width_layout_unit', 'print_cast_unit'):
        source = ROOT/'test/tools'/ (top+'.sv'); unit = work/top
        # These are fixed-layout mechanism tests, including input-only facts;
        # the experiment's single-path placement policy is tested separately.
        out, log, cert, sigma = dev.generate(str(source), [], top, unit, placement='split', tier2_notes=True)
        artifacts[top] = (source, unit, out, log, cert, sigma)
        rows = json.loads((unit/'correspondence.json').read_text())
        for row in rows:
            if (top == 'print_cast_unit' or (top == 'signed_layout_unit' and row['source_entry'].endswith('.p_cast'))):
                actual = target(unit, row['source_entry'], row['instance'])
                checked = typed_check(source, top, row['source_entry'], row['instance'], actual['body'],
                                      unit/'typed-check'/row['source_entry'].rsplit('.',1)[-1])
                row['native_typed_query'] = checked
                row['status'] = 'checked' if checked['status'] == 'equivalent' else checked['status']
        if top=='reason_unit':
            rows=[row for row in rows if row['source_entry']=='reason_unit.p_outside' and row['instance']=='reason_unit.u_agg']
            check(len(rows)==1, 'reason_unit incidental fixed-layout improvement has a real independent record')
        evidence['production'][top] = {'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(), 'correspondence': rows}
        check(all(row['status'] == 'checked' for row in rows), top+': all actually emitted sentences independently checked')

    expected = [
        ('concat_refused_unit', 'p_inst_top', 'u_slicemem', 'd[8:5]', True),
        ('concat_refused_unit', 'p_evstart_mid', 'u_slicemem', 'd[4:2]', True),
        ('concat_refused_unit', 'p_csr', 'u_pad', 'd[3:0]', True),
        ('concat_refused_unit', 'p_exp_low', 'u_signext', 'd[11:8]', True),
        ('concat_refused_unit', 'p_evl_in_bundle', 'u_signext', 'd[3:0]', True),
        ('partial_unit', 'p_exp', 'u_exp', 'exp_a[3:0]', True),
        ('reason_unit','p_outside','u_agg','a[3:2]',True),
        ('partial_unit', 'p_lane_high', 'u_lane2', 'elem[7:4]', False),
        ('partial_unit', 'p_lane_low', 'u_lane2', 'elem[3:0]', False),
        ('fixed_layout_missing', 'p_both', 'u_slicemem', "d[8:5] != 4'b1111 && d[1:0] != 2'b11", True),
        ('fixed_layout_missing', 'p_repeat', 'u_signext', 'd[14]', True),
    ]
    for top, label, instance, text, new in expected:
        actual = target(artifacts[top][1], top+'.'+label, top+'.'+instance)
        check(text in actual['body'] and actual['keyword'] == 'assume',
              ('new' if new else 'preserved')+' '+label+': exact manual bit answer; original input property assume-only')

    source, unit, out, log, cert, sigma = artifacts['fixed_layout_probes']
    for instance in ('u_cross', 'u_cross.u_inner'):
        actual = target(unit, 'fixed_layout_probes.p_cross', 'fixed_layout_probes.'+instance)
        check("{ d[9:8], d[4:3] } != 4'b0101" in actual['body'], 'cross-run select before/after whole edge: '+instance)
        guard = target(unit, 'fixed_layout_probes.p_guard', 'fixed_layout_probes.'+instance)
        check('disable iff (d[5])' in guard['body'], 'real source guard carried without dropping: '+instance)

    # T17 preserves source concurrent sampling outside the head abort.
    # An explicit inner G is a different lifetime; never erase it to obtain
    # a checked correspondence from an author who did not write that G.
    guard = target(unit, 'fixed_layout_probes.p_guard', 'fixed_layout_probes.u_cross')
    inner = copy.deepcopy(guard)
    inner['body'] = inner['body'].replace('disable iff (d[5]) (', 'disable iff (d[5]) (always ', 1)
    changed = relations.check(cert, source, 'fixed_layout_probes.p_guard',
                              'fixed_layout_probes.u_cross', inner, sigma)
    evidence['explicit_inner_G_refusal'] = changed
    check(changed['status'] != 'checked' and inner['body'] != guard['body'],
          'source implicit sampling never licenses an explicit inner G across abort')

    msource, munit, _, mlog, mcert, msigma = artifacts['fixed_layout_missing']
    ledger = json.loads((mlog/'transport.json').read_text())['transports']
    missing = next(r for r in ledger if r['property'] == 'fixed_layout_missing.p_missing' and r['instance'] == 'fixed_layout_missing.u_slicemem')
    check(missing['result'] == 'blocked' and any(d['reason'] == 'WIDTH-TYPE/read-outside' for d in missing['dropped']), 'actual missing source bits still blocked, not filled or dropped')
    check('p_missing:' not in (munit/'out/sink9_spec.sv').read_text(), 'missing-bit source statement not emitted as a local guarantee')
    repeated = target(munit, 'fixed_layout_missing.p_repeat', 'fixed_layout_missing.u_signext')
    samecopy = copy.deepcopy(repeated); samecopy['body'] = samecopy['body'].replace('d[14]', 'd[15]')
    other = relations.check(mcert, msource, 'fixed_layout_missing.p_repeat', 'fixed_layout_missing.u_signext', samecopy, msigma)
    check(other['status'] == 'checked', 'second legitimate duplicate copy also independently accepted; no bijection assumed')
    evidence['duplicate_alternative'] = other

    # Controlled mutations are checked against the raw source relation, not
    # the generated rebase map. No mutated product enters ordinary generation.
    cases = [
        ('reverse-order', 'fixed_layout_probes', 'p_cross', 'u_cross', "always {d[3],d[4],d[8],d[9]} != 4'b0101"),
        ('offset-plus-one', 'concat_refused_unit', 'p_evstart_mid', 'u_slicemem', "always d[5:3] != 3'b111"),
        ('zero-fill-missing', 'fixed_layout_missing', 'p_missing', 'u_slicemem', "always 3'b000 != 3'b000"),
        ('wrong-duplicate-bit', 'fixed_layout_missing', 'p_repeat', 'u_signext', "always d[13] != 1'b0"),
        ('dropped-guard', 'fixed_layout_probes', 'p_guard', 'u_cross', "always {d[9:8],d[4:3]} != 4'b0101"),
    ]
    for name, top, label, instance, body in cases:
        source, unit, _, _, cert, sigma = artifacts[top]
        base_label = 'p_inst_top' if label == 'p_missing' else label
        mutated = target(unit, top+'.'+base_label, top+'.'+instance)
        mutated['body'] = body
        row = relations.check(cert, source, top+'.'+label, top+'.'+instance, mutated, sigma)
        evidence['negatives'][name] = row
        check(row['status'] != 'checked', 'independent checker rejects '+name+' ('+row['status']+')')
        if name != 'dropped-guard':
            check(row['status'] == 'refuted' and row.get('equivalence_query', {}).get('counterexample') is not None,
                  name+': independently evaluated concrete counterexample')

    typed_ledger = json.loads((artifacts['signed_layout_unit'][3]/'transport.json').read_text())['transports']
    typed_refusal = next(row for row in typed_ledger if row['property']=='signed_layout_unit.p_signed' and row['instance']=='signed_layout_unit.u_exp')
    check(typed_refusal['result']=='blocked' and any(f.get('witness_kind')=='unsupported-signing' for f in typed_refusal['signals']), 'normal production refuses signed whole relational read with accurate unsupported-signing reason')
    evidence['typed_production_refusal'] = typed_refusal

    cast_rows = json.loads((artifacts['cast_layout_unit'][3]/'transport.json').read_text())['transports']
    cast_refused = next(row for row in cast_rows if row['property']=='cast_layout_unit.p_inst_top' and row['instance']=='cast_layout_unit.u_slicemem')
    check(cast_refused['result']=='blocked' and any(f.get('primary_reason_code')=='WIDTH-TYPE' and f.get('witness_kind')=='unsupported-layout-cast' for f in cast_refused['signals']),
          'same-width sign-changing nested member cast is refused with accurate typed reason')
    cast_sentences = ''.join(p.read_text() for p in artifacts['cast_layout_unit'][2].glob('*_spec.sv'))
    check('p_inst_top:' not in cast_sentences and 'p_evstart_mid:' not in cast_sentences,
          'unsupported member cast authorizes no weakened local property')
    width_rows = json.loads((artifacts['width_layout_unit'][3]/'transport.json').read_text())['transports']
    width_refused = next(row for row in width_rows if row['property']=='width_layout_unit.p_inst_top' and row['instance']=='width_layout_unit.u_slicemem')
    width_sentences = ''.join(p.read_text() for p in artifacts['width_layout_unit'][2].glob('*_spec.sv'))
    check(width_refused['result']=='blocked' and any(f.get('primary_reason_code')=='WIDTH-TYPE' for f in width_refused['signals']) and 'p_inst_top:' not in width_sentences,
          'width-changing member/port context cast remains accurately refused and unprinted')
    evidence['width_cast_refusal'] = width_refused
    cast_property = next(row for row in typed_ledger if row['property']=='signed_layout_unit.p_cast' and row['instance']=='signed_layout_unit.u_exp')
    check(cast_property['result']=='full' and cast_property['round_trip'],
          'source signed select cast retains the exact typed monitor relation')
    signed_sentences = ''.join(p.read_text() for p in artifacts['signed_layout_unit'][2].glob('*_spec.sv'))
    signed_notes = ''.join(p.read_text() for p in artifacts['signed_layout_unit'][2].rglob('*notes.md'))
    actual_cast = target(artifacts['signed_layout_unit'][1], 'signed_layout_unit.p_cast', 'signed_layout_unit.u_exp')
    check('p_cast:' in signed_sentences and "signed'(exp_a[3:0])" in actual_cast['body'],
          'source signed select is emitted through an explicit signing cast')
    source, unit, _, _, cert, sigma = artifacts['signed_layout_unit']
    checked_cast = typed_check(source, 'signed_layout_unit', 'signed_layout_unit.p_cast', 'signed_layout_unit.u_exp', actual_cast['body'], unit/'cast-correct')
    check(checked_cast['status'] == 'equivalent', 'printed signing cast independently matches the raw source relation')
    changed_cast = copy.deepcopy(actual_cast)
    changed_cast['body'] = changed_cast['body'].replace("signed'(exp_a[3:0])", 'exp_a[3:0]')
    rejected_cast = typed_check(source, 'signed_layout_unit', 'signed_layout_unit.p_cast', 'signed_layout_unit.u_exp', changed_cast['body'], unit/'cast-wrong')
    check(changed_cast['body'] != actual_cast['body'] and rejected_cast['status'] == 'refuted',
          'removing the signing conversion changes the predicate and is rejected')
    evidence['member_cast_refusal'] = cast_refused
    evidence['source_cast_printed'] = cast_property
    evidence['source_cast_checked'] = checked_cast
    evidence['source_cast_removed'] = rejected_cast
    for label in ('p_resize', 'p_sign_extend', 'p_bool_resize'):
        actual = target(artifacts['print_cast_unit'][1], 'print_cast_unit.'+label, 'print_cast_unit.u_lane')
        source, unit, _, _, cert, sigma = artifacts['print_cast_unit']
        checked = typed_check(source, 'print_cast_unit', 'print_cast_unit.'+label, 'print_cast_unit.u_lane', actual['body'], unit/(label+'-correct'))
        check(checked['status'] == 'equivalent', label+': actual printed width/sign/Boolean conversion matches original typed predicate')
        evidence[label] = checked

    # An explicit type discriminator, not an == case where bit values agree.
    # Source signed 7-bit high=1 is negative; an unsigned interpretation is
    # nonnegative. This controls checker semantics, not a new architecture p.
    r = relations.Relations(artifacts['partial_unit'][4])
    srcenv = r.env('partial_unit'); dstenv = r.env('partial_unit.u_exp')
    a = ('always', relations.Expr("signed_exp_a < 7'sd0", srcenv).parse())
    good = ('always', relations.Expr("$signed(exp_a[6:0]) < 7'sd0", dstenv).parse())
    bad = ('always', relations.Expr("exp_a[6:0] < 7'sd0", dstenv).parse())
    check(relations.expression_equivalence(a, good)['status'] == 'checked', 'raw bit relation with explicit signing preserves relational semantics')
    typed = relations.expression_equivalence(a, bad); evidence['negatives']['wrong-signed-interpretation'] = typed
    check(typed['status'] == 'refuted' and typed['counterexample'] is not None, 'high-bit-one relational compare discriminates incorrect unsigned interpretation')

    # The new signed product must pass the actual SBY helper/frontend,
    # not merely a regex or the independent checker's own port parser.
    signed_product = artifacts['partial_unit'][2]/'exp_add_spec.sv'
    parsed = sby_engine.parse_product(signed_product)
    wrapper = sby_engine.build_wrapper(parsed, [])
    check(parsed['ports'].get('exp_a')==8 and 'input logic signed [7:0] exp_a' in wrapper['text'],
          'SBY helper reads the actual signed generated interface and preserves its prelude')
    signed_work = work/'signed-frontend'; signed_work.mkdir(parents=True,exist_ok=True)
    signed_design = re.sub(r'\w+\s*:\s*(?:assert|assume)\s+property\s*\(.*?\);','', artifacts['partial_unit'][0].read_text(), flags=re.S)
    (signed_work/'design.v').write_text(signed_design)
    (signed_work/'wrapper.v').write_text(wrapper['text'])
    from engines.config import look_up, default_oss_bin
    command = 'read_verilog -formal -sv '+json.dumps(str(signed_work/'design.v'))+' '+json.dumps(str(signed_work/'wrapper.v'))+'; prep -top exp_add_spec; write_json '+json.dumps(str(signed_work/'compiled.json'))
    dev.run([look_up('yosys',default_oss_bin()),'-Q','-p',command],signed_work,'yosys')
    compiled_signed = json.loads((signed_work/'compiled.json').read_text())['modules']['exp_add_spec']
    check(len(compiled_signed['ports']['exp_a']['bits'])==8 and compiled_signed['ports']['exp_a'].get('signed')==1,
          'actual Yosys frontend compiles the generated helper wrapper with signed 8-bit exp_a')
    check(any(c['type']=='$assume' or (c['type']=='$check' and c['parameters'].get('FLAVOR')=='assume') for c in compiled_signed['cells'].values()),
          'original p_exp is actually compiled as an assume in the signed interface product')
    evidence['signed_frontend']={'product':str(signed_product),'compiled':str(signed_work/'compiled.json'),'port':compiled_signed['ports']['exp_a'],'assume_only':True}

    # Same normal product is independently consumed by two actual backends.
    source, unit, out, log, cert, sigma = artifacts['fixed_layout_probes']
    design = work/'fixed_layout_design.v'
    text = re.sub(r'\w+\s*:\s*(?:assert|assume)\s+property\s*\(.*?\);', '', source.read_text(), flags=re.S)
    design.write_text('// EXTRACTED RTL from test/tools/fixed_layout_probes.sv; only SVA statements removed.\n'+text)
    state = dev.static(log)
    for engine in ('sby', 'ebmc'):
        consumer = work/('consumer-'+engine)
        argv = [sys.executable, ROOT/'scripts/consflow_jobs.py', '--out', out, '--log', log,
                '--jobs', consumer/'jobs', '--engine', engine, '--timeout', '180',
                '--ladder', '[["prove_d5","prove",5,null]]', '--design', design,
                '--whole-design', state.design_under_study(), '--whole-design-policy', 'keep']
        if engine == 'ebmc':
            argv += ['--method','bmc']
            argv[argv.index('--ladder')+1] = '[["bmc_d5","bmc",5,null]]'
        dev.run(argv, consumer, 'jobs')
        index = json.loads((consumer/'jobs/index.json').read_text())
        node = dev.attempt(dev.selected(index, consumer, 'fixed_layout_probes.p_observed', 'fixed_layout_probes.u_cross'), consumer)
        manifest, _ = lift.verified_product(node)
        compiled = Path(manifest['path']).read_text()
        check(node.verdict == ('proved' if engine == 'sby' else 'bounded-clean'), engine+': actual test-only observation assertion consumed by its declared method')
        check({p['label'] for p in node.premises} == {'p_both','p_cross','p_guard'}, engine+': all three original input constraints actually consumed as assumptions')
        check("{ d[9:8], d[4:3] }" in manifest['targets'][node.label]['sentence'] and 'disable iff (d[5])' in compiled,
              engine+': actual immutable product keeps target bits and guarded context')
        evidence['consumers'][engine] = {'result_ref':node.path, 'verdict':node.verdict, 'premises':node.premises,
                'target':manifest['targets'][node.label], 'role':'p_observed test-only assertion; p_both/p_cross/p_guard input properties assume-only'}
        if engine == 'sby':
            cover = dev.trigger_cover(node, [str(design)], work/'trigger-cover', "({d[9:8],d[4:3]} != 4'b0000)", auxiliary_role='fixed-layout-test-observation-trigger')
            check(cover['outcome'] == 'witness-found' and bool(cover['witnesses']), 'actual generated assumptions admit a real nonempty observation trigger')
            evidence['trigger_cover'] = cover

    evidence.update(passed=report.passes, failed=report.failures, wall_s=time.monotonic()-started)
    dev.save(work/'acceptance.json', evidence)
    return report.finish()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--work', required=True)
    args = parser.parse_args()
    raise SystemExit(suite(args.work))
