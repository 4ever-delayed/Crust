"""Differential replay on synthetic inputs. No credentials, RPC or wallet."""
import itertools
import json
from pathlib import Path

from compiler import interp
from compiler.codegen_py import generate_python
from compiler.parser import parse_source
from compiler.typecheck import check_module

source = Path(__file__).with_name("private_perps.crust").read_text()
parsed = parse_source(source)
namespace = {}
exec(generate_python(parsed, check_module(parsed)), namespace)
module = interp.load_module(source)
name = "private_open_allowed"
count = accepted = 0
for (c,n,b), (s,x), (ee,e), flags in itertools.product(
    [(10,101,1000), (11,101,1000), (11,0,1000), (11,101,0),
     (11,101,10001), (2**64-1,2**64-1,10000)],
    [(50,50), (51,50)], [(2,2),(2,1)], itertools.product([False,True], repeat=5)):
    args = (c,n,b,s,x,ee,e,*flags)
    expected = all(flags) and s <= x and e == ee and n > 0 and 0 < b <= 10000 and c >= (n*b+9999)//10000
    if (interp.call(module,name,*args), namespace[name](*args)) != (expected,expected):
        raise AssertionError("policy mismatch")
    count += 1
    accepted += expected
print(json.dumps({"scope":"synthetic policy only","matched":count,"accept":accepted,"refuse":count-accepted,"live_execution":False}))
