"""Host-side execution schedule proof for a small, effect-free Python subset.

This never executes source or uses child counters to infer coverage. Unsupported
syntax, dynamic control flow, and resource limits all abandon the proof. Successful
process termination is also required by the caller: expressions may raise.
"""
import ast
from collections import Counter
from .helpers import expand_helpers
from .transition import Unsupported


def expected_coverage(tree, specs):
    try:
        tree = expand_helpers(tree)
    except Unsupported:
        return None
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    reserved = set(functions) | {'range', 'print'}
    scopes = {}
    for scope, header, *_ in specs:
        scopes.setdefault(header, []).append(scope)
    rows, headers = Counter(), Counter()
    serial, budget = 1, 10000

    def pure(node):
        if isinstance(node, ast.Constant):
            return type(node.value) in (int, float, str, bool, type(None))
        if isinstance(node, ast.Name):
            return node.id not in reserved
        if isinstance(node, (ast.Tuple, ast.List)):
            return all(pure(n) for n in node.elts)
        if isinstance(node, ast.UnaryOp):
            return isinstance(node.op, (ast.UAdd, ast.USub)) and pure(node.operand)
        if isinstance(node, ast.BinOp):
            return isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div,
                                        ast.Pow, ast.FloorDiv, ast.Mod)) and pure(node.left) and pure(node.right)
        return False

    def target(node):
        if isinstance(node, ast.Name):
            return node.id not in reserved
        return isinstance(node, (ast.Tuple, ast.List)) and all(target(n) for n in node.elts)

    def literal_int(node):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = literal_int(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        raise ValueError

    def walk(body, invocation, active=()):
        nonlocal serial, budget
        for node in body:
            if getattr(node, '_helper_call', False):
                serial += 1
            budget -= 1
            if budget < 0:
                raise ValueError
            if isinstance(node, ast.FunctionDef) and invocation == 1:
                if getattr(node, '_resolved_helper', False):
                    continue
                args = node.args
                if (node.decorator_list or node.returns or args.posonlyargs or args.args or
                        args.kwonlyargs or args.vararg or args.kwarg or args.defaults or
                        getattr(node, 'type_params', ()) or node.name in {'range', 'print'}):
                    raise ValueError
            elif isinstance(node, ast.Assign) and all(target(t) for t in node.targets) and pure(node.value):
                pass
            elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and target(node.target) and pure(node.value):
                pass
            elif isinstance(node, ast.Expr) and pure(node.value):
                pass
            elif isinstance(node, ast.Pass):
                pass
            elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                call = node.value
                if not isinstance(call.func, ast.Name) or call.keywords:
                    raise ValueError
                name = call.func.id
                if name == 'print' and all(pure(a) for a in call.args):
                    continue
                if name not in functions or call.args or name in active:
                    raise ValueError
                serial += 1
                walk(functions[name].body, serial, (*active, name))
            elif isinstance(node, ast.If) and isinstance(node.test, ast.Constant) and type(node.test.value) is bool:
                walk(node.body if node.test.value else node.orelse, invocation, active)
            elif isinstance(node, ast.For) and target(node.target):
                call = node.iter
                if (not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name) or
                        call.func.id != 'range' or call.keywords or not 1 <= len(call.args) <= 3):
                    raise ValueError
                count = len(range(*(literal_int(a) for a in call.args)))
                if count > budget:
                    raise ValueError
                for scope in scopes.get(node.lineno, ()):
                    headers[scope] += count + 1
                    if count:
                        rows[scope, invocation] += count
                for _ in range(count):
                    walk(node.body, invocation, active)
                walk(node.orelse, invocation, active)
            else:
                raise ValueError

    try:
        # Reject hidden effects even in unvisited code. Definitions are unique and
        # module-level; no imports, rebinding, annotations, or indirect calls.
        if len(functions) != sum(isinstance(n, ast.FunctionDef) for n in ast.walk(tree)):
            return None
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom, ast.ClassDef, ast.AsyncFunctionDef,
                                 ast.Global, ast.Nonlocal, ast.NamedExpr, ast.AnnAssign)):
                return None
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) and node.id in reserved:
                return None
        walk(tree.body, 1)
    except (ValueError, TypeError, OverflowError, RecursionError):
        return None
    return dict(rows=dict(rows), headers={spec[0]: headers[spec[0]] for spec in specs})


def coverage_matches(expected, trace):
    """Compare observations with a separately derived schedule, never themselves."""
    return (expected is not None and trace is not None and
            {(r['scope'], r['invocation']): r['entered'] for r in trace['rows']} == expected['rows'] and
            {s: c['headers'] for s, c in trace['coverage'].items()} == expected['headers'])
