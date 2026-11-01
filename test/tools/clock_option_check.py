#!/usr/bin/env python3
"""Explicit sampling port, using the real NVDLA CSC configuration bank.

The DUT is extracted verbatim from the pinned nv_full chip netlist. The
counterexample is expected before running: an unconstrained write to BANK
can make data_bank nonzero. No benchmark specification is modified.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--study', required=True, type=Path)
    args = parser.parse_args()
    study = args.study.resolve()
    root = Path(__file__).resolve().parents[2]
    assert study.is_relative_to(root / 'experiment')
    build, out = study / 'build', study / 'probes/clock-option'
    out.mkdir(parents=True, exist_ok=True)
    design = out / 'design.v'
    chip = (study / 'inputs/design.v').read_text()
    start = chip.index('module NV_NVDLA_CSC_dual_reg(')
    end = chip.index('endmodule', start) + len('endmodule')
    design.write_text(chip[start:end] + '\n')
    source = out / 'spec.sv'
    source.write_text('''// SHAPE PROVENANCE: nvdla/hw 8e06b1b9 nv_full, NV_NVDLA_CSC_dual_reg.
// Module body in design.v is extracted verbatim from the complete chip netlist.
module clock_option_spec(input core_clock, rstn, wr_en, input [11:0] offset,
                         input [31:0] data);
  wire [3:0] bank;
  NV_NVDLA_CSC_dual_reg u_dut(.nvdla_core_clk(core_clock), .nvdla_core_rstn(rstn),
      .reg_wr_en(wr_en), .reg_offset(offset), .reg_wr_data(data), .op_en(1'b0), .data_bank(bank));
  p_nonzero_write: assert property (@(posedge core_clock)
      always [1:1] (bank == 4'b0));
endmodule
''')
    env = dict(os.environ, CONSFLOW_BUILD_DIR=str(build))
    oss = str(Path.home() / '.local/oss-cad-suite/bin')
    env['PATH'] = oss + ':' + env['PATH']

    def transport(clock, name, expected):
        directory = out / name
        command = [str(build / 'veval'), 'transport', str(source), str(design),
                   '--top', 'clock_option_spec', '--clock', clock, '--multiclock',
                   '--out', str(directory / 'products'), '--log', str(directory / 'log')]
        done = subprocess.run(command, env=env, capture_output=True, text=True, timeout=45)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / 'stderr.txt').write_text(done.stderr)
        assert (done.returncode == 0) == expected, (command, done.stderr)
        if not expected:
            assert '--clock' in done.stderr and 'one-bit input' in done.stderr, done.stderr
        return directory

    good = transport('nvdla_core_clk', 'valid', True)
    products = list((good / 'products').glob('*.sv'))
    assert len(products) == 1, products
    product = products[0]
    rendered = product.read_text()
    assert '@(posedge nvdla_core_clk)' in rendered
    assert 'input logic clk' not in rendered
    assert '.nvdla_core_clk(nvdla_core_clk)' in rendered
    assert '"port":"nvdla_core_clk","basis":"whole-binding"' in rendered, rendered
    assert "wire op_en = 1'b0;" in rendered and ".op_en(1'b0)" in rendered, rendered
    settings = json.loads((good / 'log/effective_config.json').read_text())
    assert settings['effective']['clock_port'] == 'nvdla_core_clk'
    for clock in ('missing_clock', 'reg_wr_data', 'data_bank', 'op_en_trigger'):
        transport(clock, clock, False)
    print('clock option: valid clock and four invalid ports checked')

    # The same real gate/reset semantics tests are also run under a non-clk
    # name. Check both the fast encoding and the native fallback separately.
    request = dict(product=str(product), label='p_nonzero_write',
                   module='NV_NVDLA_CSC_dual_reg', instance='clock_option_spec.u_dut',
                   design_files=[str(design)], include_paths=[], defines=[],
                   systemverilog=True, oss_cad_bin=oss, engines='smtbmc boolector',
                   multiclock=True, wall_limit_s=30, address_space_bytes=2**31,
                   stages=[['bmc', 'bmc', 12, 30]])
    cell = out / 'solve'
    cell.mkdir(exist_ok=True)
    request['work_dir'] = str(cell)
    path = cell / 'request.json'
    path.write_text(json.dumps(request))
    done = subprocess.run([str(build / 'consflow_sby'), 'cell', '--request', str(path)],
                          env=env, capture_output=True, text=True, timeout=45)
    result = json.loads((cell / 'cell.json').read_text())
    assert done.returncode == 0 and result['sby_verdict'] == 'refuted', (done.stderr, result)
    wrapper = (cell / 'top.v').read_text()
    assert 'posedge clk' not in wrapper
    assert 'posedge nvdla_core_clk' in wrapper
    print('clock option: real bank write counterexample reproduced on selected clock')

    native = out / 'native'
    native.mkdir(exist_ok=True)
    interface = native / 'input.sv'
    interface.write_text('''// Interface of the same real CSC data_bank observation.
module monitor_input(input nvdla_core_clk, input [3:0] data_bank);
  p: assert property (@(posedge nvdla_core_clk) always $rose(data_bank[0]));
endmodule
''')
    done = subprocess.run([str(build / 'consflow_sva_monitor'), str(interface),
                          '--top', 'monitor_input', '--clock', 'nvdla_core_clk',
                          '--prefix', 'test_monitor', '--out', str(native)],
                         env=env, capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    monitor = (native / 'monitor.v').read_text()
    assert 'posedge nvdla_core_clk' in monitor and 'posedge clk' not in monitor
    print('clock option: native SVA history and automaton use selected clock')


if __name__ == '__main__':
    main()
