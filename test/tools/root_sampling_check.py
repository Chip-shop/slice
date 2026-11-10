#!/usr/bin/env python3
"""Wrapper-only sampling clocks around the retained public decoder corpus.

Only source/product correspondence is checked; no model checker runs and no
controlled mutation is a benchmark result. The decoder's logic is unchanged.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', required=True, type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    build = args.build.resolve()
    out = args.out or Path(tempfile.mkdtemp(prefix='root-sampling-', dir=root / 'experiment'))
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    design = root / 'test/corpora/generation-field/public_modules.sv'
    source = out / 'source.sv'
    original_source = '''// Test wrapper; unchanged historical demo_decode from public_modules.sv.
module wrapper_sampling(input sample_clk, input [31:0] isa, output [63:0] instr_simd);
  demo_decode u_dut(.isa(isa), .instr_simd(instr_simd));
  p_low: assert property (@(posedge sample_clk) instr_simd[3:0] == isa[3:0]);
  p_delay: assert property (@(posedge sample_clk) isa[3:0] == 4'h0 |=> instr_simd[3:0] != 4'h1);
endmodule
'''
    source.write_text(original_source)
    config = root / 'test/corpora/array-observation/unit.toml'
    with (out / 'transport.txt').open('w') as log:
        subprocess.run([str(build / 'veval'), 'transport', str(source), str(design),
                        '--top', 'wrapper_sampling', '--config', str(config),
                        '--out', str(out / 'products'), '--log', str(out / 'log')],
                       cwd=root, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=30)
    product = out / 'products/demo_decode_spec.sv'
    original_product = product.read_text()
    job = out / 'job.json'
    job.write_text(json.dumps({
        'target': {'top': 'demo_decode_spec', 'instance': 'wrapper_sampling.u_dut'},
        'inputs': [{'path': str(design), 'role': 'design'}],
        'provenance': {'effective_config': {'path': str(out / 'log/effective_config.json')}}}))
    checks = []

    def check(name, src=original_source, dst=original_product, label='p_low', expected=False):
        directory = out / name
        directory.mkdir()
        source.write_text(src)
        target = directory / 'product.sv'
        target.write_text(dst)
        with (directory / 'check.txt').open('w') as log:
            done = subprocess.run([str(build / 'test_root_readback'), '--single', str(job),
                                   str(target), label, 'yes' if expected else 'no',
                                   str(directory / 'read')], cwd=root,
                                  stdout=log, stderr=subprocess.STDOUT, timeout=40)
        assert done.returncode == 0, (name, (directory / 'check.txt').read_text())
        checks.append(name)

    check('renamed-free-sampling-input', expected=True)
    check('same-delay', label='p_delay', expected=True)
    check('changed-edge', dst=original_product.replace('posedge clk', 'negedge clk'))
    check('tied-source-clock', src=original_source.replace('input sample_clk, ', '')
          .replace('  demo_decode', "  wire sample_clk = 1'b0;\n  demo_decode"))
    check('tied-product-clock', dst=original_product.replace('    input logic clk,\n', '')
          .replace('  demo_decode', "  wire clk = 1'b0;\n  demo_decode"))
    check('clock-used-as-data', src=original_source.replace('.isa(isa)', '.isa({isa[31:1], sample_clk})'))
    check('source-has-state', src=original_source.replace('  demo_decode',
          '  reg retained; always @(posedge sample_clk) retained <= isa[0];\n  demo_decode'))
    changed, count = re.subn(r'(p_low:\s*assert property[^;]+?)instr_simd\[3:0\]',
                            r'\1instr_simd[4:1]', original_product)
    assert count == 1
    check('changed-target-bits', dst=changed)
    changed, count = re.subn(r'(p_delay:\s*assert property[^;]+?)always \[1:1\]',
                            r'\1always [2:2]', original_product)
    assert count == 1
    check('changed-delay', dst=changed, label='p_delay')
    source.write_text(original_source)
    # The real Coral decoder contains an initialized ROM. Its frontend state
    # persists unchanged; it must not be confused with a clocked register.
    design = root / 'test/corpora/root-sampling/coral_decode_rom.v'
    source = out / 'rom-source.sv'
    rom_source = '''module wrapper_sampling(input sample_clk, input [2:0] emul_vd_nf,
    output [4:0] _00123_);
  coral_decode_rom u_dut(.emul_vd_nf(emul_vd_nf), ._00123_(_00123_));
  p_low: assert property (@(posedge sample_clk) _00123_ != 5'h00);
endmodule
'''
    source.write_text(rom_source)
    with (out / 'rom-transport.txt').open('w') as log:
        subprocess.run([str(build / 'veval'), 'transport', str(source), str(design),
                        '--top', 'wrapper_sampling', '--config', str(config),
                        '--out', str(out / 'rom-products'), '--log', str(out / 'rom-log')],
                       cwd=root, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=30)
    rom_product = (out / 'rom-products/coral_decode_rom_spec.sv').read_text()
    job = out / 'rom-job.json'
    job.write_text(json.dumps({
        'target': {'top': 'coral_decode_rom_spec', 'instance': 'wrapper_sampling.u_dut'},
        'inputs': [{'path': str(design), 'role': 'design'}],
        'provenance': {'effective_config': {'path': str(out / 'rom-log/effective_config.json')}}}))
    check('immutable-rom', src=rom_source, dst=rom_product, expected=True)
    check('rom-plus-changing-register', src=rom_source.replace('  coral_decode_rom',
          '  reg retained; always @(posedge sample_clk) retained <= emul_vd_nf[0];\n  coral_decode_rom'),
          dst=rom_product)
    source.write_text(rom_source)
    (out / 'checks.txt').write_text('\n'.join(checks) + '\n')
    print(f'PASS: {len(checks)} wrapper sampling checks; no solver; {out}')


if __name__ == '__main__':
    main()
