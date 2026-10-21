# A strict, versioned task format. Emit NUL-delimited keys/values for the C++
# driver; never interpret task values as shell commands or jq expressions.
def require($ok; $why): if $ok then . else error($why) end;
def text: type == "string" and length > 0 and (test("[\u0000-\u001f\u007f]") | not);
def integer($lo; $hi): type == "number" and floor == . and . >= $lo and . <= $hi;
require(type == "object"; "task must be an object")
| require((keys - ["schema","design","spec","top","property","instance","mode","depth","solver","limits","include_dirs","defines"]) == []; "unknown task field")
| require(.schema == "veval-task/1"; "schema must be veval-task/1")
| require(.design | type == "array" and length > 0 and length <= 256 and all(.[]; text); "design must contain 1..256 file paths")
| require(.spec | text; "spec must be a file path")
| require(.property | text and test("^[A-Za-z_][A-Za-z0-9_]*$"); "property must be an exact assertion label")
| require((has("top") | not) or (.top | text); "top must be a module name")
| require((has("instance") | not) or (.instance | text); "instance must be an instance path")
| require((has("mode") | not) or (.mode == "bmc" or .mode == "prove"); "mode must be bmc or prove")
| require((has("solver") | not) or (.solver == "z3" or .solver == "cvc5"); "solver must be z3 or cvc5")
| require((has("depth") | not) or (.depth | integer(1;1000000)); "depth must be a positive integer <= 1000000")
| require((has("include_dirs") | not) or (.include_dirs | type == "array" and all(.[]; text)); "include_dirs must contain paths")
| require((has("defines") | not) or (.defines | type == "array" and all(.[]; text and test("^[A-Za-z_][A-Za-z0-9_]*(=.*)?$"))); "defines must contain NAME or NAME=VALUE")
| require((has("limits") | not) or (.limits | type == "object"); "limits must be an object")
| .limits = (.limits // {})
| require((.limits | keys - ["time_s","memory_bytes"]) == []; "unknown limits field")
| require((.limits | has("time_s") | not) or (.limits.time_s | integer(1;1190)); "time_s must be 1..1190 (5 seconds reserved for cleanup)")
| require((.limits | has("memory_bytes") | not) or (.limits.memory_bytes | integer(67108864;64000000000)); "memory_bytes must be 67108864..64000000000")
| {spec,property,top:(.top // ""),instance:(.instance // ""),mode:(.mode // "bmc"),
   depth:(.depth // 20),solver:(.solver // "z3"),time_s:(.limits.time_s // 1190),
   memory_bytes:(.limits.memory_bytes // 64000000000),design,
   include_dirs:(.include_dirs // []),defines:(.defines // [])}
| to_entries[] | .key as $key | .value
| if type == "array" then .[] else . end
| $key, "\u0000", tostring, "\u0000"
