"""Minimal Cifa-compatible interpreter (subset used by hand-authored story).

Supports: numbers/strings/idents, arithmetic/comparison/logic, assignment,
if/else, while, blocks, return, function calls (host functions).
Not supported (yet): user-defined functions/structs, for, arrays, ++/--.
"""
from __future__ import annotations

import math
import random as _random
import re

TOKEN_RE = re.compile(
    r"\s+|//[^\n]*|/\*.*?\*/|"
    r'"(?:\\.|[^"\\])*"|'
    r"\d+\.\d+(?:[eE][+-]?\d+)?|\d+(?:[eE][+-]?\d+)?|"
    r"[A-Za-z_]\w*|"
    r"==|!=|<=|>=|&&|\|\||\+=|-=|\*=|/=|"
    r"[-+*/%()\[\]{},;=<>!]",
    re.S,
)


class CifaError(Exception):
    pass


class CifaExit(Exception):
    """Raised by the script-visible exit() builtin."""


class Tok:
    __slots__ = ("kind", "value")

    def __init__(self, kind, value):
        self.kind = kind
        self.value = value


def _decode_string(text: str) -> str:
    body = text[1:-1]
    return bytes(body, "utf-8").decode("unicode_escape").encode("latin1").decode("utf-8") \
        if "\\" in body else body


class CifaParser:
    def __init__(self, source: str):
        self.tokens = []
        pos = 0
        while pos < len(source):
            m = TOKEN_RE.match(source, pos)
            if not m:
                raise CifaError(f"bad token at {pos}: {source[pos:pos + 10]!r}")
            text = m.group(0)
            pos = m.end()
            if text.isspace() or text.startswith("//") or text.startswith("/*"):
                continue
            if text[0] == '"':
                self.tokens.append(Tok("str", _decode_string(text)))
            elif text[0].isdigit():
                self.tokens.append(Tok("num", float(text) if ("." in text or "e" in text.lower()) else int(text)))
            elif text[0].isalpha() or text[0] == "_":
                self.tokens.append(Tok("id", text))
            else:
                self.tokens.append(Tok("op", text))
        self.tokens.append(Tok("eof", None))
        self.i = 0

    def peek(self, offset=0):
        return self.tokens[min(self.i + offset, len(self.tokens) - 1)]

    def next(self):
        tok = self.tokens[self.i]
        self.i += 1
        return tok

    def expect(self, value):
        tok = self.next()
        if tok.value != value:
            raise CifaError(f"expected {value!r}, got {tok.value!r}")
        return tok

    def match(self, value):
        if self.peek().value == value:
            self.i += 1
            return True
        return False

    def parse(self):
        stmts = []
        while self.peek().kind != "eof":
            stmts.append(self.statement())
        return stmts

    TYPE_WORDS = {"int", "float", "double", "string", "bool", "auto", "var"}

    def statement(self):
        tok = self.peek()
        if tok.value == "{":
            self.next()
            body = []
            while self.peek().value != "}":
                if self.peek().kind == "eof":
                    # A few legacy scripts are truncated; C++ Event also fails
                    # them, but analysis/dry-run treats EOF as an implicit close.
                    break
                body.append(self.statement())
            if self.peek().value == "}":
                self.next()
            return ("block", body)
        if tok.kind == "id" and tok.value == "if":
            self.next()
            self.expect("(")
            cond = self.expression()
            self.expect(")")
            then = self.statement()
            other = self.statement() if self.match("else") else None
            return ("if", cond, then, other)
        if tok.kind == "id" and tok.value == "while":
            self.next()
            self.expect("(")
            cond = self.expression()
            self.expect(")")
            return ("while", cond, self.statement())
        if tok.kind == "id" and tok.value == "return":
            self.next()
            value = None if self.peek().value == ";" else self.expression()
            self.expect(";")
            return ("return", value)
        if tok.kind == "id" and tok.value in ("break", "continue"):
            self.next()
            self.expect(";")
            return (tok.value,)
        if tok.kind == "id" and tok.value in self.TYPE_WORDS:
            self.next()
            name = self.next().value
            value = None
            if self.match("="):
                value = self.expression()
            self.expect(";")
            return ("decl", name, value)
        if tok.kind == "id" and self.peek(1).value in ("=", "+=", "-=", "*=", "/="):
            name = self.next().value
            op = self.next().value
            value = self.expression()
            self.expect(";")
            return ("assign", name, op, value)
        expr = self.expression()
        self.expect(";")
        return ("expr", expr)

    def expression(self):
        return self.logic_or()

    def logic_or(self):
        node = self.logic_and()
        while self.match("||"):
            node = ("bin", "||", node, self.logic_and())
        return node

    def logic_and(self):
        node = self.equality()
        while self.match("&&"):
            node = ("bin", "&&", node, self.equality())
        return node

    def equality(self):
        node = self.relational()
        while self.peek().value in ("==", "!="):
            op = self.next().value
            node = ("bin", op, node, self.relational())
        return node

    def relational(self):
        node = self.additive()
        while self.peek().value in ("<", "<=", ">", ">="):
            op = self.next().value
            node = ("bin", op, node, self.additive())
        return node

    def additive(self):
        node = self.multiplicative()
        while self.peek().value in ("+", "-"):
            op = self.next().value
            node = ("bin", op, node, self.multiplicative())
        return node

    def multiplicative(self):
        node = self.unary()
        while self.peek().value in ("*", "/", "%"):
            op = self.next().value
            node = ("bin", op, node, self.unary())
        return node

    def unary(self):
        if self.peek().value in ("!", "-", "+"):
            op = self.next().value
            return ("unary", op, self.unary())
        return self.primary()

    def primary(self):
        tok = self.next()
        if tok.kind in ("num", "str"):
            return ("const", tok.value)
        if tok.kind == "id":
            if tok.value in ("true", "false"):
                return ("const", 1 if tok.value == "true" else 0)
            if self.match("("):
                args = []
                if self.peek().value != ")":
                    args.append(self.expression())
                    while self.match(","):
                        args.append(self.expression())
                self.expect(")")
                if self.match("["):
                    index = self.expression()
                    self.expect("]")
                    return ("index", ("call", tok.value, args), index)
                return ("call", tok.value, args)
            if self.match("["):
                index = self.expression()
                self.expect("]")
                return ("index", tok.value, index)
            return ("var", tok.value)
        if tok.value == "{":
            items = []
            if self.peek().value != "}":
                items.append(self.expression())
                while self.match(","):
                    items.append(self.expression())
            self.expect("}")
            return ("array", items)
        if tok.value == "(":
            node = self.expression()
            self.expect(")")
            return node
        raise CifaError(f"unexpected token {tok.value!r}")


class CifaVM:
    def __init__(self, source: str, host, state: dict | None = None,
                 allow_truncated: bool = True):
        self.ast = CifaParser(source).parse()
        self.host = host
        self.state = state if state is not None else {}
        if "x" not in self.state:
            self.state["x"] = [0] * 0x10000
        self.scopes = [self.state]

    def get(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        raise CifaError(f"undefined variable: {name}")

    def set(self, name, value):
        for scope in reversed(self.scopes):
            if name in scope:
                scope[name] = value
                return
        self.scopes[-1][name] = value

    def run(self, max_steps: int = 20000):
        self.steps = 0
        self.max_steps = max_steps
        try:
            self.exec_block(self.ast)
        except _Return as ret:
            return ret.value
        except CifaExit:
            return 0
        return None

    def tick(self):
        self.steps += 1
        if self.steps > getattr(self, "max_steps", 20000):
            raise CifaError("script step limit exceeded")

    def exec_block(self, stmts):
        for stmt in stmts:
            self.tick()
            kind = stmt[0]
            if kind == "block":
                self.scopes.append({})
                try:
                    self.exec_block(stmt[1])
                finally:
                    self.scopes.pop()
            elif kind == "if":
                if self.eval(stmt[1]):
                    self.exec_stmt(stmt[2])
                elif stmt[3] is not None:
                    self.exec_stmt(stmt[3])
            elif kind == "while":
                guard = 0
                while self.eval(stmt[1]):
                    self.exec_stmt(stmt[2])
                    guard += 1
                    if guard > 100000:
                        raise CifaError("loop limit exceeded")
            elif kind == "return":
                raise _Return(self.eval(stmt[1]) if stmt[1] is not None else None)
            elif kind == "break":
                raise _Break()
            elif kind == "continue":
                raise _Continue()
            elif kind == "decl":
                self.scopes[-1][stmt[1]] = self.eval(stmt[2]) if stmt[2] is not None else 0
            elif kind == "assign":
                try:
                    current = self.get(stmt[1])
                except CifaError:
                    current = 0
                value = self.eval(stmt[3])
                if stmt[2] == "=":
                    self.set(stmt[1], value)
                elif stmt[2] == "+=":
                    self.set(stmt[1], current + value)
                elif stmt[2] == "-=":
                    self.set(stmt[1], current - value)
                elif stmt[2] == "*=":
                    self.set(stmt[1], current * value)
                elif stmt[2] == "/=":
                    self.set(stmt[1], current / value)
            elif kind == "expr":
                self.eval(stmt[1])

    def exec_stmt(self, stmt):
        if stmt is None:
            return
        if stmt[0] == "block":
            self.scopes.append({})
            try:
                self.exec_block(stmt[1])
            finally:
                self.scopes.pop()
        else:
            self.exec_block([stmt])

    def eval(self, node):
        kind = node[0]
        if kind == "const":
            return node[1]
        if kind == "var":
            return self.get(node[1])
        if kind == "unary":
            value = self.eval(node[2])
            if node[1] == "!":
                return 0 if value else 1
            return -value if node[1] == "-" else value
        if kind == "array":
            return [self.eval(x) for x in node[1]]
        if kind == "index":
            container = self.eval(node[1]) if not isinstance(node[1], str) \
                else self.get(node[1])
            index = self.eval(node[2])
            try:
                return container[int(index)]
            except Exception:
                return 0
        if kind == "call":
            args = [self.eval(a) for a in node[2]]
            name = str(node[1])
            host_call = getattr(self.host, "call_function", None)
            if callable(host_call):
                return host_call(name, args)
            fn = getattr(self.host, name, None)
            if fn is None:
                fn = getattr(self.host, name.lower(), None)
            if fn is None:
                low = name.lower()
                if low == "floor":
                    return int(math.floor(float(args[0]))) if args else 0
                if low == "random":
                    lo = int(args[0]) if args else 0
                    hi = int(args[1]) if len(args) > 1 else lo
                    if hi < lo:
                        lo, hi = hi, lo
                    return _random.randint(lo, hi)
                if low == "to_string":
                    if not args:
                        return ""
                    value = args[0]
                    if isinstance(value, float) and value.is_integer():
                        return str(int(value))
                    return str(value)
                if low == "print":
                    return 0
                if low == "exit":
                    raise CifaExit()
                raise CifaError(f"unknown host function: {name}")
            return fn(*args)
        if kind == "bin":
            op = node[1]
            if op == "&&":
                return 1 if (self.eval(node[2]) and self.eval(node[3])) else 0
            if op == "||":
                return 1 if (self.eval(node[2]) or self.eval(node[3])) else 0
            a = self.eval(node[2])
            b = self.eval(node[3])
            if op == "+":
                return a + b
            if op == "-":
                return a - b
            if op == "*":
                return a * b
            if op == "/":
                return a / b if isinstance(a, float) or isinstance(b, float) else a // b
            if op == "%":
                return a % b
            if op == "==":
                return 1 if a == b else 0
            if op == "!=":
                return 1 if a != b else 0
            if op == "<":
                return 1 if a < b else 0
            if op == "<=":
                return 1 if a <= b else 0
            if op == ">":
                return 1 if a > b else 0
            if op == ">=":
                return 1 if a >= b else 0
        raise CifaError(f"bad expression: {node}")


class _Return(Exception):
    def __init__(self, value):
        self.value = value


class _Break(Exception):
    pass


class _Continue(Exception):
    pass
