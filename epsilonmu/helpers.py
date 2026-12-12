"""Analysis-only expansion of closed, direct scalar helpers; never execute source."""

import ast
from copy import deepcopy

from .transition import Unsupported, bindings


def helper_parameters(function):
    """Establish a straight-line, effect-free scalar function and definite locals."""
    args = function.args
    if (
        function.decorator_list
        or function.returns
        or args.posonlyargs
        or args.kwonlyargs
        or args.vararg
        or args.kwarg
        or args.defaults
        or getattr(function, "type_params", ())
        or any(arg.annotation for arg in args.args)
        or not 1 <= len(args.args) <= 8
        or len(function.body) > 32
    ):
        raise Unsupported("helper signature is outside the scalar subset")
    parameters = [arg.arg for arg in args.args]
    returned = function.body[-1]
    if (
        not isinstance(returned, ast.Return)
        or not isinstance(returned.value, ast.Tuple)
        or len(returned.value.elts) != 2
        or not all(isinstance(n, ast.Name) for n in returned.value.elts)
    ):
        raise Unsupported("helper needs one final pair of returned state parameters")
    outputs = [n.id for n in returned.value.elts]
    if len(set(outputs)) != 2 or not set(outputs) <= set(parameters):
        raise Unsupported("returned state parameters are ambiguous")
    defined, written = set(parameters), set()
    for stmt in function.body[:-1]:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
            target, value = stmt.targets[0], stmt.value
        elif isinstance(stmt, ast.AugAssign) and isinstance(stmt.target, ast.Name):
            target = stmt.target
            value = ast.copy_location(ast.BinOp(target, stmt.op, stmt.value), stmt)
        else:
            raise Unsupported("helper contains unsupported control flow or effects")
        targets = target.elts if isinstance(target, ast.Tuple) else [target]
        if not all(isinstance(n, ast.Name) for n in targets):
            raise Unsupported("helper mutates an unsupported target")
        if len({n.id for n in targets}) != len(targets):
            raise Unsupported("helper assignment repeats a target")
        if not scalar_syntax(value, defined):
            raise Unsupported(
                "helper reads an undefined local or unsupported expression"
            )
        written.update(n.id for n in targets)
        defined.update(written)
    if (written & set(parameters)) - set(outputs):
        raise Unsupported("helper modifies a parameter that is not returned")
    return parameters, outputs


def scalar_syntax(node, names=None):
    """Syntax only; numeric limits and Python arithmetic remain the replay's job."""
    if isinstance(node, ast.Name):
        return names is None or node.id in names
    if isinstance(node, ast.Constant):
        return type(node.value) in (int, float)
    if isinstance(node, ast.Tuple):
        return all(scalar_syntax(n, names) for n in node.elts)
    if isinstance(node, ast.UnaryOp):
        return isinstance(node.op, (ast.UAdd, ast.USub)) and scalar_syntax(
            node.operand, names
        )
    if isinstance(node, ast.BinOp):
        return (
            isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow))
            and scalar_syntax(node.left, names)
            and scalar_syntax(node.right, names)
        )
    return False


def expand_helpers(tree):
    """Return a separate role/replay view, retaining original loop/call locations.

    Only modules with one top-level for loop and closed scalar initializers are
    admitted. The original AST/source remains the execution and identity input.
    """
    loops = [
        n for n in ast.walk(tree) if isinstance(n, (ast.For, ast.While, ast.AsyncFor))
    ]
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    calls = [
        n
        for loop in loops
        for n in ast.walk(loop)
        if isinstance(n, ast.Assign)
        and isinstance(n.value, ast.Call)
        and (
            any(isinstance(target, ast.Tuple) for target in n.targets)
            or isinstance(n.value.func, ast.Name)
            and n.value.func.id in functions
        )
    ]
    if not calls:
        return tree
    if (
        len(loops) != 1
        or loops[0] not in tree.body
        or not isinstance(loops[0], ast.For)
        or loops[0].orelse
    ):
        raise Unsupported("helper calls require one top-level range loop")
    loop = loops[0]
    if len(functions) != sum(
        isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree)
    ):
        raise Unsupported("helper definitions are not unique module bindings")
    signatures = {name: helper_parameters(fn) for name, fn in functions.items()}
    # A closed module excludes opaque initialization, imports and hidden rebinding.
    for node in tree.body:
        if (
            isinstance(node, ast.FunctionDef)
            or node is loop
            or isinstance(node, ast.Pass)
        ):
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and (
                scalar_syntax(node.value)
                or isinstance(node.value, ast.List)
                and not node.value.elts
            )
        ):
            bindings(node.targets[0], node.value)
            continue
        raise Unsupported("helper callable requires a closed scalar module")
    if any(
        (
            isinstance(n, ast.Name)
            and isinstance(n.ctx, (ast.Store, ast.Del))
            and n.id in functions
        )
        or (isinstance(n, ast.arg) and n.arg in functions)
        for n in ast.walk(tree)
    ):
        raise Unsupported("helper callable is rebound")
    result = deepcopy(tree)
    expanded_loop = result.body[tree.body.index(loop)]
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    serial = 0
    body = []
    for stmt in loop.body:
        if not (isinstance(stmt, ast.Assign) and isinstance(stmt.value, ast.Call)):
            if isinstance(stmt, ast.Assign):
                if len(stmt.targets) != 1 or not scalar_syntax(stmt.value):
                    raise Unsupported(
                        "helper loop assignment is outside the scalar subset"
                    )
                bindings(stmt.targets[0], stmt.value)
            elif isinstance(stmt, ast.AugAssign):
                if not isinstance(stmt.target, ast.Name) or not scalar_syntax(
                    ast.BinOp(stmt.target, stmt.op, stmt.value)
                ):
                    raise Unsupported("helper loop mutates an unsupported target")
            if any(isinstance(n, ast.Call) for n in ast.walk(stmt)):
                # Retain only the existing effect-free history sink contract.
                call = stmt.value if isinstance(stmt, ast.Expr) else None
                if not (
                    isinstance(call, ast.Call)
                    and isinstance(call.func, ast.Attribute)
                    and isinstance(call.func.value, ast.Name)
                    and call.func.attr in ("append", "extend")
                    and len(call.args) == 1
                    and not call.keywords
                    and scalar_syntax(call.args[0])
                ):
                    raise Unsupported("unresolved call inside helper loop")
            if not isinstance(stmt, (ast.Assign, ast.AugAssign, ast.Expr, ast.Pass)):
                raise Unsupported("unsupported nested execution in helper loop")
            body.append(deepcopy(stmt))
            continue
        call = stmt.value
        if (
            not isinstance(call.func, ast.Name)
            or call.func.id not in functions
            or functions[call.func.id].lineno >= loop.lineno
            or call.keywords
            or len(stmt.targets) != 1
            or not isinstance(stmt.targets[0], ast.Tuple)
            or not all(isinstance(n, ast.Name) for n in call.args)
        ):
            raise Unsupported("helper call or return binding is unresolved")
        parameters, outputs = signatures[call.func.id]
        actual = [n.id for n in call.args]
        if len(actual) != len(parameters) or len(set(actual)) != len(actual):
            raise Unsupported("helper argument mapping aliases state")
        mapping = dict(zip(parameters, actual))
        target = stmt.targets[0]
        if [n.id if isinstance(n, ast.Name) else None for n in target.elts] != [
            mapping[n] for n in outputs
        ]:
            raise Unsupported("helper outputs do not map back to their input state")
        function = functions[call.func.id]
        statements = deepcopy(function.body[:-1])
        if not statements:
            raise Unsupported("helper has no state update")
        for n in ast.walk(function):
            if isinstance(n, ast.Name) and n.id not in mapping:
                while True:
                    serial += 1
                    fresh = f"_epsilonmu_local_{serial}"
                    if fresh not in names:
                        break
                names.add(fresh)
                mapping[n.id] = fresh
        for statement in statements:
            for n in ast.walk(statement):
                if isinstance(n, ast.Name):
                    n.id = mapping[n.id]
                if hasattr(n, "lineno"):
                    ast.copy_location(n, stmt)
        # A helper frame advances the real tracer serial even without loop specs.
        statements[0]._helper_call = len(statements)
        statements[0]._helper_outputs = tuple(mapping[name] for name in outputs)
        body.extend(statements)
    expanded_loop.body = body
    for node in result.body:
        if isinstance(node, ast.FunctionDef):
            node.body = [ast.copy_location(ast.Pass(), node)]
            node._resolved_helper = True
    return result
