#!/usr/bin/env python3
"""Small parser/hierarchy tests; no solver or synthesis job is launched."""
import hashlib, json, tempfile, unittest
from pathlib import Path
from count_gates import summarize
from extract_subtree import extract
from run_checks import rewrite_request,references

class ToolsTest(unittest.TestCase):
    def test_reference_discovery_requires_unique_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for n in (8,128):
                d=p/f'run{n}';d.mkdir()
                (d/'request.json').write_text(json.dumps({'label':'m_mm__read_orientation','product':'/original/local_spec.sv',
                    'design_files':[f'/bundle/work/size{n}/netlist/design.v']}))
            self.assertEqual(set(references(tmp,[8,128])),{8,128})
            d=p/'duplicate';d.mkdir();(d/'request.json').write_bytes((p/'run8/request.json').read_bytes())
            with self.assertRaises(ValueError):references(tmp,[8,128])

    def test_reference_engine_spec_and_premises_are_unchanged(self):
        original={'design_files':['/old/full/design.v'],'work_dir':'/old/output',
                  'product':'/original/local_spec.sv','engines':'smtbmc boolector',
                  'stages':[['prove_d5','prove',5,None]],'wall_limit_s':12345,
                  'job':{'premises':[{'kind':'derived','text':'initial reset'}]},'defines':['EXACT=1']}
        before=json.loads(json.dumps(original))
        modified,changed=rewrite_request(original,'/new/subtree.v','/new/check')
        self.assertEqual(changed,{'design_files','work_dir'})
        self.assertEqual(original,before)
        self.assertEqual({k:v for k,v in modified.items() if k not in changed},
                         {k:v for k,v in before.items() if k not in changed})

    def test_instance_weighted_state_and_residual(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            stat={'modules':{'\\root':{'num_cells_by_type':{'leaf':2,'$dff':1,'$_AND_':1}},
                             '\\leaf':{'num_cells_by_type':{'$adff':1,'$mem_v2':1,'$_AND_':3,'$_NOT_':2,'$mul':1}}},
                  'design':{'num_cells_by_type':{'$dff':1,'$adff':2,'$mem_v2':2,'$_AND_':7,'$_NOT_':4,'$mul':2}}}
            (p/'stat.json').write_text(json.dumps(stat))
            (p/'state').write_text('module \\root\n cell $dff \\ff\n parameter \\WIDTH 5\n end\nend\n'
                                   'module \\leaf\n cell $adff \\ff\n parameter \\WIDTH 13\n end\n'
                                   ' cell $mem_v2 \\ram\n parameter \\WIDTH 8\n parameter \\SIZE 16\n end\nend\n')
            r=summarize(p/'stat.json',p/'state','root')
            self.assertEqual((r['AND'],r['NOT'],r['flipflop_bits'],r['memory_bits']),(7,4,31,256))
            self.assertEqual(r['residual_cells'],{'$mul':2})

    def test_only_transitive_subtree_is_copied(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);src=p/'chip.v'
            src.write_text('module leaf(a);\n input a;\nendmodule\n\nmodule unused(a);\n input a;\nendmodule\n'
                           'module \\root$special (a);\n input a;\n  leaf u_leaf (\n    .a(a)\n  );\nendmodule\n')
            r=extract(src,'root$special',p/'sub.v')
            self.assertEqual(r['modules'],['root$special','leaf'])
            self.assertNotIn('unused',(p/'sub.v').read_text())
            self.assertEqual(r['output_lines'],len((p/'sub.v').read_text().splitlines()))

    def test_block_boundaries_comments_and_shared_children(self):
        # Controlled parser variants of the generated module/instance shape above.
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);src=p/'chip.v'
            leaf=b'module leaf(a);\r\n input a;\r\nendmodule\r\n'
            middle=b'module middle(a);\n  leaf u (\n    .a(a)\n  );\nendmodule\n'
            root=b'module \\root$special (a);\n  middle u_middle (\n    .a(a)\n  );\n  leaf u_leaf (\n    .a(a)\n  );\nendmodule'
            # A long ignored comment crosses multiple input blocks; the module
            # header also crosses a block. No final newline is required.
            prefix=b'/*\nmodule fake(a);\nendmodule\n'+b'x'*(2*1024*1024)+b'\n*/\n'
            padding=(1024*1024-3-len(prefix)%(1024*1024))%(1024*1024)
            prefix+=b'//'+b' '*(padding-3)+b'\n'
            raw=prefix+leaf+middle+root
            src.write_bytes(raw)
            r=extract(src,'root$special',p/'sub.v')
            expected=root+b'\n'+middle+b'\n'+leaf+b'\n'
            self.assertEqual((p/'sub.v').read_bytes(),expected)
            self.assertEqual(r['modules'],['root$special','middle','leaf'])
            self.assertEqual(r['source_sha256'],hashlib.sha256(raw).hexdigest())
            self.assertEqual(r['sha256'],hashlib.sha256(expected).hexdigest())
            self.assertEqual(r['output_lines'],len(expected.splitlines()))
            self.assertEqual(r['source_mtime_ns'],src.stat().st_mtime_ns)
            self.assertEqual(src.read_bytes(),raw)

    def test_invalid_hierarchy_does_not_publish_output(self):
        cases={
            'missing top':'module leaf(a);\nendmodule\n',
            'duplicate module':'module root(a);\nendmodule\nmodule root(a);\nendmodule\n',
            'recursive module':'module root(a);\n  root u (\n    .a(a)\n  );\nendmodule\n',
            'unterminated module':'module root(a);\n',
            'preprocessed generated netlist':'`ifdef SOMETHING\nmodule root(a);\nendmodule\n`endif\n',
        }
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);src=p/'chip.v';out=p/'sub.v'
            for error,body in cases.items():
                with self.subTest(error=error):
                    src.write_text(body)
                    with self.assertRaisesRegex(ValueError,error):extract(src,'root',out)
                    self.assertFalse(out.exists())
            with self.assertRaisesRegex(ValueError,'source and output must differ'):extract(src,'root',src)

if __name__=='__main__':unittest.main()
