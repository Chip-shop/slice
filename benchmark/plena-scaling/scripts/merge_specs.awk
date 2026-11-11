# Strict merger for this kit's six wrappers, not a general SV parser.
# Assertion/named-property bodies pass through verbatim. Common same-named
# assumptions must be byte-identical; a changed wrapper or duplicate fails.
function fail(s) { print "merge_specs: " FILENAME ": " s > "/dev/stderr"; failed=1; exit 2 }
function finish_assume() {
    if(aname in assumptions) { if(assumptions[aname]!=atext) fail("conflicting assumption " aname) }
    else { assumptions[aname]=atext; na++; printf "%s",atext }
    capture=0;atext=""
}
capture { atext=atext $0 "\n"; if($0 ~ /;[[:space:]]*$/) finish_assume(); next }
FNR==1 { header=""; body=0; inmodule=0; closed=0 }
/^module / {
    if(inmodule) fail("more than one module")
    inmodule=1; line=$0; sub(/^module [A-Za-z0-9_]+/,"module plena_scaling_spec",line)
    header=line "\n"; next
}
!inmodule { next }
!body {
    header=header $0 "\n"
    if(index($0,".debug_row(debug_row));")) {
        key=header;gsub(/[[:space:]]/,"",key)
        if(!base) { base=key; print header }
        else if(base!=key) fail("wrapper ports/bindings differ")
        body=1; print "// Source: " FILENAME
    }
    next
}
/^endmodule/ { closed=1; next }
closed { if($0 !~ /^[[:space:]]*$/ && $0 !~ /^[[:space:]]*\/\//) fail("text after endmodule"); next }
/^[[:space:]]*[A-Za-z0-9_]+: assume property/ {
    name=$0;sub(/^[[:space:]]*/,"",name);sub(/:.*/,"",name)
    aname=name;atext=$0 "\n";capture=1
    if($0 ~ /;[[:space:]]*$/) finish_assume()
    next
}
/^[[:space:]]*[A-Za-z0-9_]+: assert property/ {
    name=$0;sub(/^[[:space:]]*/,"",name);sub(/:.*/,"",name)
    if(name in assertions) fail("duplicate assertion " name)
    assertions[name]=1; np++
}
{ print }
END {
    if(failed) exit 2
    if(capture || !closed || !body || np!=123 || na!=9) fail("expected 123 assertions and 9 unique assumptions")
    print "endmodule"
}
