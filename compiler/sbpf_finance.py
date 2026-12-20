"""Native sBPF finance subset: Vault Coverage (10) and Block Fit (14)."""
import struct
from . import ast_nodes as A
from .parser import parse_source
from .typecheck import check_module
from .errors import CompileError

def _coverage_indices(f):
    if not isinstance(f,A.FnDecl) or len(f.params)!=4 or f.ret_type!='u64' or f.body.stmts or any(t!='u64' for _,t in f.params):
        raise CompileError('expected a four-argument u64 deduction function')
    names=[a for a,_ in f.params]
    node=f.body.tail
    order=[]
    while isinstance(node,A.BinOp) and node.op=='-' and isinstance(node.right,A.Ident):
        order.append(node.right.name)
        node=node.left
    if not isinstance(node,A.Ident) or len(order)!=3 or set([node.name,*order])!=set(names):
        raise CompileError('expected a left-associated checked subtraction of four distinct arguments')
    return [names.index(n) for n in [node.name,*reversed(order)]]
BLOCK_FIT = """
fn block_fit(block: u64, allocated: u64, hottest: u64, units: u64, space: u64) -> bool {
    block + units <= 50000000 && allocated + space <= 50000000 && hottest + units <= 20000000
}
"""

def _shape(node):
    if isinstance(node,A.Node):
        return type(node).__name__, tuple((k,_shape(v)) for k,v in vars(node).items()
                                          if k not in ("line","col","typ"))
    if isinstance(node,(tuple,list)):
        return tuple(map(_shape,node))
    return node


def compile_finance(source):
    module=parse_source(source)
    check_module(module)
    declarations={f.name:f for f in module.items if isinstance(f,A.FnDecl)}
    if len(declarations)!=len(module.items) or set(declarations) not in ({"available"},{"available","block_fit"}):
        raise CompileError("sbpf-finance supports available and optionally the Block Fit profile")
    indices=_coverage_indices(declarations["available"])
    block_fit="block_fit" in declarations
    if block_fit and _shape(declarations["block_fit"]) != _shape(parse_source(BLOCK_FIT).items[0]):
        raise CompileError("sbpf-finance requires the exact Block Fit source profile")
    return _image(indices,block_fit)


def _image(indices,block_fit):
    rows=[]; bad=[]
    def op(c,d=0,s=0,o=0,i=0):
        rows.append((c,d,s,o,i))
    def chk(c,d,s=0,i=0):
        bad.append(len(rows)); op(c,d,s,i=i)
    def ld(d,o):
        op(0x79,d,1,o)
    # One fixed 48-byte writable, program-owned output account.
    ld(2,0); chk(0x55,2,i=1)
    op(0x71,2,1,10); chk(0x55,2,i=1)
    ld(2,88); chk(0x55,2,i=48)
    ix=10392
    ld(2,ix); chk(0x55,2,i=80)
    for j in range(0,32,8):
        ld(2,48+j); ld(3,ix+88+j); chk(0x5d,2,3)
    ld(2,ix+8)
    dispatch=len(rows)
    if block_fit: op(0x55,2,i=10)
    else: chk(0x55,2,i=10)
    for result,start in [(4,ix+16),(5,ix+48)]:
        ld(result,start+8*indices[0])
        for slot in indices[1:]:
            ld(2,start+8*slot); chk(0xad,result,2); op(0x1f,result,2)
    for j,v in enumerate([1,None,None,0,0,0]):
        if v is None: op(0x7b,1,3+j,96+8*j)
        else: op(0x7a,1,0,96+8*j,v)
    op(0xb7); op(0x95)
    if block_fit:
        rows[dispatch]=(0x55,2,0,len(rows)-dispatch-1,10)
        chk(0x55,2,i=14)
        # Pin operand bounds before evaluating sums. Both sum operands are
        # bounded, so the three unsigned additions cannot overflow.
        op(0xb7,2,i=-1)
        op(0x77,2,i=32)
        for reg,slot,upper in ((4,0,50000000),(5,1,50000000),(6,2,20000000),
                               (7,3,4294967295),(8,4,4294967295)):
            ld(reg,ix+16+8*slot)
            if upper==4294967295:
                chk(0x2d,reg,2)
            else:
                chk(0x25,reg,i=upper)
        for reg,delta in ((4,7),(5,8),(6,7)):
            op(0x0f,reg,delta)
        op(0xb7,9,i=0)
        for reg,limit,skip in ((4,50000000,3),(5,50000000,2),(6,20000000,1)):
            op(0x25,reg,o=skip,i=limit)
        op(0xb7,9,i=1)
        op(0x7a,1,o=96,i=1)
        for reg,off in ((9,104),(4,112),(5,120),(6,128)):
            op(0x7b,1,reg,off)
        op(0x7a,1,o=136,i=0)
        op(0xb7); op(0x95)
    end=len(rows); op(0xb7,i=1); op(0x95)
    for k in bad:
        c,d,s,_,i=rows[k];rows[k]=(c,d,s,end-k-1,i)
    code=b''.join(struct.pack('<BBhi',c,d|s<<4,o,i) for c,d,s,o,i in rows)
    base=1<<32
    return (struct.pack('<16sHHIQQQIHHHHHH',b'\x7fELF\x02\x01\x01',3,247,1,base,64,0,3,64,56,1,0,0,0)
            +struct.pack('<IIQQQQQQ',1,1,120,base,base,len(code),len(code),8)+code)
