"""Native Crust experimental input/output-fee swap and LP arithmetic slice."""
from .ast_nodes import FnDecl
from .errors import CompileError
from .parser import parse_source
from .typecheck import check_module
from .sbpf_finance_wide import (
    Asm, IX, OUT, ADD, ADDI, DIV, EXIT, JA, JEQI, JGE, JGT, JGTI, JNE, JNEI,
    LDX, MOD, MOV, MOVI, MUL, ST, STX, SUB, _shape, elf, emit_muldiv, prelude,
)

PROFILE = '''
fn fee_policy(rate: u64, compound: u64) -> bool {
    rate >= 500000 && rate <= 890000000 && compound <= 10000
}
fn protocol_rate(rate: u64) -> u64 {
    let half: u64 = if rate / 2 > 2500000 { 2500000 } else { rate / 2 };
    if rate > 10000000 { half + (rate - 10000000) / 10 } else { half }
}
fn fee(amount: u64, rate: u64) -> u64 { muldiv_up(amount, rate, 1000000000) }
fn reinvest(lp: u64, compound: u64) -> u64 { muldiv(lp, compound, 10000) }
fn quote(y: u64, amount: u64, x: u64) -> u64 { muldiv(y, amount, x + amount) }
fn lp_shares(value: u64, total: u64, reserve: u64) -> u64 { muldiv(value, total, reserve) }
fn pump_cash(budget: u64) -> u64 { budget - budget / 20 }
fn variable_fee(va: u64, vfc: u64) -> u64 { muldiv_up(va * va, vfc, 100000000000) }
fn lp_cost(shares: u64, reserve: u64, total: u64) -> u64 { muldiv_up(shares, reserve, total) }
'''

def compile_swap(source):
    ast = parse_source(source)
    check_module(parse_source("fn muldiv(a: u64,b: u64,d: u64) -> u64 { 0 }\n"
                              "fn muldiv_up(a: u64,b: u64,d: u64) -> u64 { 0 }\n" + source))
    if not all(isinstance(f, FnDecl) for f in ast.items) or _shape(ast) != _shape(parse_source(PROFILE)):
        raise CompileError("requires the exact native swap/LP profile")
    return _image()


def _image():
    a = Asm()
    op, j, mark = a.op, a.jmp, a.label
    prelude(a, "reject")
    def check(c, d, s=0, i=0):
        j(c, d, s, "reject", i)
    def branch(c, d, name, i=0):
        j(c, d, 0, name, i)
    def go(name):
        j(JA, 0, 0, name)
    def inp(r, n):
        op(LDX, r, 1, IX + 16 + 8*n)
    def save(slot,r):
        op(STX, 10, r, slot)
    def get(r,slot):
        op(LDX, r, 10, slot)
    def imm(r,v):
        op(MOVI,r,i=v)
    def out(off,r):
        op(STX,1,r,OUT+off)
    def add(r,s):
        op(ADD,r,s)
        check(JGT,s,r)
    def md(dst, load, up=False):
        # Inputs in r6/r7/r8. For ceil, recover the remainder test using
        # equality of low product words. 0 <= remainder < d < 2^64.
        load()
        if up:
            op(MOV,2,6);op(MUL,2,7);save(-120,2);save(-128,8)
        emit_muldiv(a,"reject",slot=-136)
        if up:
            get(2,-128);op(MUL,2,6);get(3,-120)
            eq=a.fresh("ceil.exact")
            j(JNE,2,3,eq+".round");go(eq)
            mark(eq+".round")
            op(ADDI,6,i=1);check(JEQI,6)
            mark(eq)
        save(dst,6)
    def bounded_factor(dst, load, up=False):
        # Here d <= 1e9 and b <= d. Write a = q*d+r; then q*b and
        # r*b both fit in u64, and the exact quotient never exceeds a.
        load()
        op(MOV,2,6);op(DIV,2,8);op(MUL,2,7)
        op(MOD,6,8);op(MUL,6,7)
        if up:
            op(ADD,6,8);op(ADDI,6,i=-1)
        op(DIV,6,8);op(ADD,6,2)
        save(dst,6)
    def finish(slots):
        for i,slot in enumerate(slots):
            if slot is None: op(ST,1,o=OUT+8+i*8,i=0)
            else: get(2,slot);out(8+i*8,2)
        op(ST,1,o=OUT,i=1);imm(0,0);op(EXIT)
    op(LDX,2,1,IX+8)
    branch(JEQI,2,"add_lp",5);branch(JEQI,2,"remove_lp",6)
    branch(JEQI,2,"pump",7);branch(JEQI,2,"schedule",8)
    branch(JEQI,2,"swap",3);check(JNEI,2,i=4)
    mark("swap")
    save(-8,2)
    inp(2,5);check(JGTI,2,i=890000000);check(0xa5,2,i=500000)
    inp(3,6);check(JGTI,3,i=10000)
    inp(2,0);inp(3,2);add(2,3);check(JEQI,2);save(-16,2)
    inp(2,1);inp(3,3);add(2,3);check(JEQI,2);save(-24,2)
    inp(6,4);save(-32,6)
    get(2,-8);branch(JEQI,2,"fees",3)
    def quote(slot):
        def load():
            get(6,-24);get(7,slot);get(8,-16);add(8,7)
        return load
    md(-32,quote(-32))
    inp(2,1);check(JGE,6,2)
    mark("fees")
    inp(3,5)
    op(MOV,2,3);op(0x77,2,i=1)
    branch(JGTI,2,"clamp",2500000);go("rate")
    mark("clamp");imm(2,2500000)
    mark("rate")
    branch(JGTI,3,"surcharge",10000000);go("rate_done")
    mark("surcharge")
    imm(4,10000000);op(SUB,3,4);imm(4,10);op(DIV,3,4);op(ADD,2,3)
    mark("rate_done");save(-40,2)
    def charge(rate_slot):
        def load():
            get(6,-32)
            if rate_slot: get(7,rate_slot)
            else: inp(7,5)
            imm(8,1000000000)
        return load
    bounded_factor(-48,charge(None),True)
    get(2,-32);check(JGE,6,2);op(SUB,2,6);save(-56,2)
    bounded_factor(-64,charge(-40),True)
    get(2,-48);check(JGT,6,2);op(SUB,2,6);save(-72,2)
    def compound():
        get(6,-72);inp(7,6);imm(8,10000)
    bounded_factor(-80,compound)
    get(2,-72);op(SUB,2,6);save(-88,2)
    get(2,-8);branch(JEQI,2,"input_fee",3)
    inp(2,0);inp(3,4);add(2,3);save(-96,2)
    inp(2,1);get(3,-32);op(SUB,2,3);get(3,-80);add(2,3);save(-104,2)
    finish((-56,-96,-104,-88,-64))
    mark("input_fee")
    md(-112,quote(-56))
    check(JEQI,6);inp(2,1);check(JGE,6,2);op(SUB,2,6);save(-104,2)
    inp(2,0);get(3,-56);add(2,3);get(3,-80);add(2,3);save(-96,2)
    finish((-112,-96,-104,-88,-64))

    def from_input(x,y,z):
        def load(): inp(6,x);inp(7,y);inp(8,z)
        return load
    mark("add_lp")
    inp(2,4);check(JEQI,2)
    inp(2,2);branch(JNEI,2,"left_share")
    inp(2,3);check(JEQI,2)
    imm(6,-1);save(-16,6);go("right_share")
    mark("left_share");md(-16,from_input(0,4,2))
    mark("right_share")
    inp(2,3);branch(JEQI,2,"cost")
    md(-24,from_input(1,4,3))
    get(2,-16);j(JGE,6,2,"cost");save(-16,6)
    mark("cost")
    get(2,-16);check(JEQI,2);inp(3,5);check(JGT,3,2)
    for side in (0,1):
        def cost():
            get(6,-16);inp(7,2+side);inp(8,4)
        md(-32-8*side,cost,True)
        inp(2,side);check(JGT,6,2)
    finish((-16,-32,-40,None,None))
    mark("remove_lp")
    inp(2,0);check(JEQI,2);inp(3,3);check(JGT,2,3)
    for side in (0,1):
        md(-32-8*side,from_input(0,1+side,3))
        inp(2,4+side);check(JGT,2,6)
    finish((-32,-40,None,None,None))
    def const(r,n):
        # Compose large constants from small positive chunks.
        parts=[]
        while n:
            parts.append(n & 65535); n >>= 16
        imm(r,0)
        for part in reversed(parts):
            op(0x67,r,i=16)
            if part: op(ADDI,r,i=part)

    def inverse_fees(value, dest):
        get(2,value);op(MOV,3,2)
        for rate in (195,30):
            get(4,value);imm(5,rate);op(MUL,4,5);op(ADDI,4,i=9999)
            imm(5,10000);op(DIV,4,5);op(ADD,3,4)
        save(dest,3)

    mark("pump")
    inp(2,0);check(0xa5,2,i=10000000);inp(3,1);check(0xa5,3,i=10000000)
    const(4,91492610144);check(JGT,3,4)
    j(JGE,3,2,"budget");op(MOV,2,3)
    mark("budget");save(-8,2)
    imm(4,20);op(MOV,3,2);op(DIV,3,4);op(SUB,2,3);save(-16,2)
    imm(3,10000);op(MUL,2,3);imm(3,10225);op(DIV,2,3);save(-24,2)
    for n in range(2):
        inverse_fees(-24,-32)
        get(2,-16);j(JGE,2,3,f"fit.{n}")
        get(3,-24);op(ADDI,3,i=-1);save(-24,3)
        mark(f"fit.{n}")
    def buy():
        get(6,-24);const(7,1073000000000000);const(8,30000000000);op(ADD,8,6)
    buy()
    # strict division = floor((product - 1)/d). Product is nonzero.
    op(MOV,2,6);op(MUL,2,7);save(-120,2);save(-128,8)
    emit_muldiv(a,"reject",slot=-136)
    get(2,-128);op(MUL,2,6);get(3,-120);j(JNE,2,3,"strict_done")
    op(ADDI,6,i=-1)
    mark("strict_done");const(2,793100000000000)
    j(JGE,2,6,"inventory");op(MOV,6,2)
    mark("inventory");save(-40,6)
    def actual():
        const(6,30000000000);get(7,-40);const(8,1073000000000000);op(SUB,8,7)
    md(-48,actual)
    op(ADDI,6,i=1);save(-48,6)
    inverse_fees(-48,-56)
    get(2,-16);check(JGT,3,2);op(SUB,2,3);check(JGTI,2,i=2)
    op(MOV,2,3);imm(4,19);op(DIV,2,4);op(ADD,2,3)
    get(4,-8);j(JGE,4,2,"used");op(MOV,2,4)
    mark("used");save(-64,2)
    op(MOV,4,2);imm(5,20);op(DIV,4,5);save(-72,4)
    op(SUB,2,4);check(JNE,2,3)
    inp(2,0);get(3,-64);op(SUB,2,3);save(-80,2)
    finish((-40,-64,-72,-56,-80))

    mark("schedule")
    inp(2,0);check(JGTI,2,i=2);save(-8,2)
    inp(3,1);check(0xa5,3,i=500000);check(JGTI,3,i=890000000);save(-16,3)
    inp(2,2);check(JGTI,2,i=65535);save(-24,2)
    inp(4,7);check(JGTI,4,i=16777215);inp(5,8);check(JGTI,5,i=16777215)
    get(2,-8);branch(JEQI,2,"sched_var")
    inp(4,4);branch(JEQI,2,"linear_check",1);check(JGTI,4,i=10000);go("time")
    mark("linear_check");get(5,-24);branch(JEQI,5,"time")
    get(3,-16);op(DIV,3,5);check(JGT,4,3)
    mark("time")
    inp(2,3);branch(JEQI,2,"sched_var")
    inp(3,5);inp(4,6);j(JGT,3,4,"time_ready")
    op(SUB,4,3);op(DIV,4,2);get(2,-24);j(JGE,4,2,"time_ready")
    save(-24,4)
    mark("time_ready")
    get(2,-8);branch(JEQI,2,"linear",1)
    # Fixed-point exponentiation by squaring; floor at each multiply.
    const(2,10**18);save(-32,2)
    imm(2,10000);inp(3,4);op(SUB,2,3);const(3,10**14);op(MUL,2,3);save(-40,2)
    mark("power_loop")
    get(2,-24);branch(JEQI,2,"power_done")
    op(0x57,2,i=1);branch(JEQI,2,"power_square")
    def power(slot):
        def load(): get(6,slot);get(7,-40);const(8,10**18)
        return load
    md(-32,power(-32))
    mark("power_square")
    get(2,-24);op(0x77,2,i=1);save(-24,2);branch(JEQI,2,"power_done")
    md(-40,power(-40));go("power_loop")
    mark("power_done")
    def base_rate():
        get(6,-16);get(7,-32);const(8,10**18)
    md(-16,base_rate);go("sched_var")
    mark("linear")
    get(2,-24);inp(3,4);op(MUL,2,3);get(3,-16);op(SUB,3,2);save(-16,3)
    mark("sched_var")
    def var():
        inp(6,7);op(MUL,6,6);inp(7,8);const(8,10**11)
    md(-48,var,True)
    get(2,-16);op(ADD,6,2);imm(2,890000000);j(JGE,2,6,"total");op(MOV,6,2)
    mark("total");save(-56,6)
    op(MOV,2,6);op(0x77,2,i=1);imm(3,2500000);j(JGE,3,2,"share");op(MOV,2,3)
    mark("share");imm(3,10000000);j(JGE,3,6,"share_done")
    op(SUB,6,3);imm(3,10);op(DIV,6,3);op(ADD,2,6)
    mark("share_done");save(-64,2)
    finish((-16,-48,-56,-64,None))

    mark("reject");imm(0,1);op(EXIT)
    return elf(a.code())
