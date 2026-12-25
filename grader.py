"""Bounded exercise interpreter. No eval, exec, imports or general attribute lookup."""

import ast
import json
import operator as op
import sqlite3
import sys

from missions import CUSTOMERS, DATA, TASKS

OPS = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.Div: op.truediv,
    ast.FloorDiv: op.floordiv,
    ast.Mod: op.mod,
    ast.Eq: op.eq,
    ast.NotEq: op.ne,
    ast.Lt: op.lt,
    ast.Gt: op.gt,
    ast.LtE: op.le,
    ast.GtE: op.ge,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
    ast.Is: op.is_,
    ast.IsNot: op.is_not,
}
FUNCS = {
    f.__name__: f
    for f in [
        len,
        range,
        sum,
        min,
        max,
        abs,
        round,
        sorted,
        list,
        set,
        dict,
        tuple,
        int,
        float,
        str,
        bool,
        enumerate,
        zip,
        reversed,
        any,
        all,
    ]
}
METHODS = {
    list: "append pop sort reverse count index",
    dict: "items keys values get pop setdefault",
    set: "add discard",
    str: "lower upper strip startswith endswith",
}


class Returned(Exception):
    pass


class Runner:
    def __init__(self, code, task, args):
        self.steps = 0
        self.memory = 0
        tree = ast.parse(code)
        if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
            raise ValueError(
                "Submit one function with the original name and parameters."
            )
        fun = tree.body[0]
        name = ast.parse(task["starter"]).body[0].name
        if (
            fun.name != name
            or len(fun.args.args) != len(args)
            or fun.decorator_list
            or fun.args.defaults
        ):
            raise ValueError("Keep the original function signature for " + name + ".")
        self.env = {p.arg: v for p, v in zip(fun.args.args, args)}
        self.value = None
        try:
            self.block(fun.body)
        except Returned as result:
            self.value = result.args[0]

    def step(self):
        self.steps += 1
        if self.steps > 15000:
            raise ValueError("Step limit exceeded. Check the size of your loop.")

    def store(self, target, value):
        if isinstance(target, ast.Name):
            self.env[target.id] = value
        elif isinstance(target, (ast.Tuple, ast.List)):
            for k, v in zip(target.elts, value, strict=True):
                self.store(k, v)
        elif isinstance(target, ast.Subscript):
            self.expr(target.value)[self.expr(target.slice)] = value
        else:
            raise TypeError("Unsupported assignment target")

    def block(self, lines):
        for line in lines:
            self.step()
            match line:
                case ast.Return(value=v):
                    raise Returned(self.expr(v))
                case ast.Assign(targets=ts, value=x):
                    value = self.expr(x)
                    for t in ts:
                        self.store(t, value)
                case ast.AugAssign(target=t, op=o, value=x):
                    self.store(t, self.binary(o, self.expr(t), self.expr(x)))
                case ast.If(test=t, body=b, orelse=e):
                    self.block(b if self.expr(t) else e)
                case ast.For(target=t, iter=i, body=b, orelse=[]):
                    for item in self.expr(i):
                        self.step()
                        self.store(t, item)
                        self.block(b)
                case ast.Expr(value=v):
                    self.expr(v)
                case ast.Pass():
                    pass
                case _:
                    raise ValueError(
                        f"Line {line.lineno}: {type(line).__name__} is outside the practice subset."
                    )

    def binary(self, o, a, b):
        if type(o) not in OPS or (
            isinstance(o, ast.Mod) and isinstance(a, (str, bytes))
        ):
            raise ValueError("Unsupported operator")
        if isinstance(o, ast.Mult) and any(
            isinstance(x, (list, str, tuple)) for x in (a, b)
        ):
            raise ValueError("Sequence repetition is unavailable")
        return OPS[type(o)](a, b)

    def expr(self, n):
        self.step()
        value = self.evaluate(n)
        if type(value) is int and value.bit_length() > 128:
            raise ValueError("Integer too large")
        if isinstance(value, (str, list, tuple, dict, set, range)):
            if len(value) > 512:
                raise ValueError("Value too long")
            self.memory += len(value)
            if self.memory > 50000:
                raise ValueError("Exercise memory budget exceeded")
        return value

    def evaluate(self, n):
        e = self.expr
        match n:
            case None:
                return None
            case ast.Constant(value=v) if type(v) in (
                int,
                float,
                str,
                bool,
                type(None),
            ):
                return v
            case ast.Name(id=k):
                if k not in self.env:
                    raise ValueError(f"Unknown variable: {k}")
                return self.env[k]
            case ast.List(elts=a):
                return list(map(e, a))
            case ast.Tuple(elts=a):
                return tuple(map(e, a))
            case ast.Set(elts=a):
                return set(map(e, a))
            case ast.Dict(keys=k, values=v):
                return {e(a): e(b) for a, b in zip(k, v)}
            case ast.BinOp(left=l, op=o, right=r):
                return self.binary(o, e(l), e(r))
            case ast.UnaryOp(op=o, operand=x):
                return {ast.USub: op.neg, ast.UAdd: op.pos, ast.Not: op.not_}[type(o)](
                    e(x)
                )
            case ast.Compare(left=l, ops=ops, comparators=cs):
                a = e(l)
                for o, c in zip(ops, cs):
                    b = e(c)
                    if not self.binary(o, a, b):
                        return False
                    a = b
                return True
            case ast.BoolOp(op=o, values=vs):
                for x in vs:
                    v = e(x)
                    if bool(v) == isinstance(o, ast.Or):
                        break
                return v
            case ast.IfExp(test=t, body=b, orelse=f):
                return e(b) if e(t) else e(f)
            case ast.Subscript(value=v, slice=s):
                return e(v)[e(s)]
            case ast.Slice(lower=l, upper=u, step=s):
                return slice(e(l), e(u), e(s))
            case ast.Call(func=f, args=args, keywords=[]):
                if isinstance(f, ast.Name) and f.id in FUNCS:
                    fn = FUNCS[f.id]
                elif isinstance(f, ast.Attribute):
                    obj = e(f.value)
                    if f.attr not in METHODS.get(type(obj), "").split():
                        raise ValueError("Unsupported method: " + f.attr)
                    fn = getattr(obj, f.attr)
                else:
                    raise ValueError("Only listed practice functions are available")
                return fn(*(e(x) for x in args))
            case ast.ListComp() | ast.SetComp() | ast.GeneratorExp():
                if len(n.generators) != 1:
                    raise ValueError("Use one loop per comprehension")
                g = n.generators[0]
                old = self.env.copy()
                out = []
                for item in e(g.iter):
                    self.step()
                    self.store(g.target, item)
                    if all(e(c) for c in g.ifs):
                        out.append(e(n.elt))
                self.env = old
                return set(out) if isinstance(n, ast.SetComp) else out
        raise ValueError(f"Unsupported expression: {type(n).__name__}")


def query(i, sql):
    with sqlite3.connect(":memory:") as db:
        db.executescript(
            "CREATE TABLE orders(id INTEGER PRIMARY KEY,customer TEXT,amount INTEGER,status TEXT); CREATE TABLE customers(name TEXT,city TEXT);"
        )
        db.executemany("INSERT INTO customers VALUES(?,?)", CUSTOMERS)
        db.executemany(
            "INSERT INTO orders(customer,amount,status) VALUES(?,?,?)", DATA[i]
        )
        db.commit()
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 4096)
        db.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 20)
        db.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 16)
        db.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 60)

        def authorize(action, a, b, *rest):
            if action == sqlite3.SQLITE_SELECT:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_READ and a in ("orders", "customers"):
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_FUNCTION and b in [
                "sum",
                "total",
                "avg",
                "count",
                "max",
                "min",
                "rank",
                "dense_rank",
                "row_number",
                "coalesce",
                "ifnull",
                "round",
                "lower",
                "upper",
                "length",
            ]:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY

        db.set_authorizer(authorize)
        db.set_progress_handler(lambda: 1, 100000)
        return db.execute(sql).fetchmany(21)


def grade(key, code, submit):
    t = TASKS[key]
    rows = []
    for i, (args, want) in enumerate(t["cases"][: 5 if submit else 2]):
        row = {
            "name": f"Hidden check {i - 1}" if i >= 2 else f"Sample {i + 1}",
            "ok": False,
        }
        if i < 2:
            row["input"] = repr(args) if t["lang"] == "Python" else repr(DATA[i])
        try:
            if t["lang"] == "Python":
                got = Runner(code, t, args).value
            else:
                want = query(args, want)
                got = query(args, code)
            row["ok"] = got == want and (
                type(want) == type(got)
                or type(want) in (float, int)
                and type(got) in (float, int)
            )
            if i < 2:
                row.update(expected=repr(want), actual=repr(got)[:500])
        except (
            ArithmeticError,
            LookupError,
            TypeError,
            ValueError,
            SyntaxError,
            RuntimeError,
            sqlite3.Error,
            AttributeError,
        ) as err:
            if i < 2:
                row["error"] = str(err)[:250] or type(err).__name__
        rows.append(row)
    return rows


if __name__ == "__main__":
    if sys.platform.startswith("linux"):
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (128 * 1024**2,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    print(json.dumps(grade(*json.load(sys.stdin))))
