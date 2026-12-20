"""Interpreter, Python and limited model tests; NOT independent VM execution."""
import struct
import unittest
from pathlib import Path
from compiler import interp
from compiler.codegen_py import generate_python
from compiler.errors import CompileError
from compiler.parser import parse_source
from compiler.typecheck import check_module
from compiler.sbpf_token import compile_token, ROLES
from native.token_vectors import cases, oracle
from test_native_anton import model_run

SOURCE = (Path(__file__).parent/"native/examples/token_transfer.crust").read_text()


def frame(v, count=0):
    return struct.pack("<QQ7Q",count,56,*v)


class TokenNativeTests(unittest.TestCase):
    def test_differential(self):
        start,end = SOURCE.index("(")+1, SOURCE.index(")")
        reversed_src = SOURCE[:start]+", ".join(f"{r}: u64" for r in reversed(ROLES))+SOURCE[end:]
        for source, reverse in ((SOURCE,False),(reversed_src,True)):
            module = interp.load_module(source)
            ast = parse_source(source)
            env = {}
            exec(compile(generate_python(ast,check_module(ast)),"<generated>","exec"),env)
            image = compile_token(source)
            self.assertEqual(compile_token(source),image)
            for v in cases():
                args = tuple(reversed(v)) if reverse else v
                expected = oracle(v)
                self.assertEqual(interp.call(module,"token_transfer",*args),expected)
                self.assertEqual(env["token_transfer"](*args),expected)
                self.assertEqual(model_run(image,frame(args)),0 if expected else 1)
        self.assertNotEqual(compile_token(SOURCE),compile_token(reversed_src))

    def test_refuses_changed_rules(self):
        for bad in (SOURCE.replace("amount != 0","amount == 0"),
                    SOURCE.replace("next_nonce - 1","next_nonce - 2"),
                    SOURCE.replace("amount <= balance","amount < balance"),
                    SOURCE+"\nfn extra() -> bool { true }"):
            with self.assertRaises(CompileError):
                compile_token(bad)

    def test_wrong_headers_and_truncation(self):
        image = compile_token(SOURCE)
        v = next(cases())
        good = frame(v)
        self.assertEqual(model_run(image,good),0)
        self.assertEqual(model_run(image,frame(v,1)),1)
        for n in (0,8,55,57,64):
            self.assertEqual(model_run(image,struct.pack("<QQ",0,n)+bytes(n)),1)
        for n in range(len(good)):
            self.assertNotEqual(model_run(image,good[:n]),0)

    def test_source_trivia_preserved(self):
        self.assertEqual(compile_token(SOURCE),compile_token("// trivia\n"+SOURCE))


if __name__=="__main__":
    unittest.main()
