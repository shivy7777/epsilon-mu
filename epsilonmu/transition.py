"""Symbolic one-step transitions for straight-line scalar integration blocks."""
import ast
import operator
from dataclasses import dataclass
from math import isfinite

import sympy as sp


@dataclass(frozen=True)
class RestoringCheck:
    position: str
    velocity: str
    timestep: str
    block_line: int
    end_line: int
    coefficient: str | None
    restoring: bool | None
    reason: str


class Unsupported(ValueError):
    pass


def bounded(expr):
    """Cap expansion work before asking SymPy to simplify a composed transition."""
    def size(term):
        if term.is_Rational:
            if max(int(term.p).bit_length(),int(term.q).bit_length())>2048:
                raise Unsupported('numeric coefficient exceeds the analysis limit')
            return 1
        if term.is_Atom:
            return 1
        if term.is_Pow:
            base,exponent=term.args
            if not exponent.is_Integer or abs(exponent)>32:
                raise Unsupported('polynomial degree exceeds the analysis limit')
            n=size(base)**abs(int(exponent))
        elif term.is_Add:
            n=sum(size(child) for child in term.args)
        else:
            n=1
            for child in term.args:
                n*=size(child)
                if n>256:
                    break
        if n>256:
            raise Unsupported('expression expansion exceeds the analysis limit')
        return n
    size(expr)
    return expr


OPERATIONS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
              ast.Div: operator.truediv, ast.Pow: operator.pow}


def range_is_unshadowed(tree):
    """Reject explicit range bindings before assuming built-in iteration semantics."""
    return not any((isinstance(n, ast.Name) and n.id == 'range' and isinstance(n.ctx, ast.Store))
                   or (isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == 'range')
                   or (isinstance(n, ast.arg) and n.arg == 'range')
                   or (isinstance(n, ast.alias) and (n.asname or n.name) in ('range', '*'))
                   or (isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name == 'range')
                   or (isinstance(n, ast.MatchMapping) and n.rest == 'range')
                   for n in ast.walk(tree))


def checked_number(value):
    if type(value) is int and value.bit_length() <= 2048:
        return value
    if type(value) is float and isfinite(value):
        return value
    raise Unsupported('nonfinite or out-of-budget Python scalar')


def scalar(node, values, concrete=False):
    """Fold native numbers before lifting a mixed expression into symbolic algebra."""
    if isinstance(node, ast.Name):
        if node.id in values:
            return values[node.id]
        if concrete:
            raise Unsupported(f'unknown numeric input {node.id} at line {node.lineno}')
        return sp.Symbol(node.id, real=True)
    if isinstance(node, ast.Constant):
        return checked_number(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = scalar(node.operand, values, concrete)
        return -value if isinstance(node.op, ast.USub) else +value
    if isinstance(node, ast.BinOp) and type(node.op) in OPERATIONS:
        a = scalar(node.left, values, concrete)
        b = scalar(node.right, values, concrete)
        if isinstance(node.op, ast.Pow) and not (type(b) is int and 0 <= b <= 4):
            raise Unsupported('unsupported exponent')
        if isinstance(node.op, ast.Div) and (type(b) not in (int, float) or b == 0):
            raise Unsupported('unsupported divisor')
        operation = OPERATIONS[type(node.op)]
        if type(a) in (int, float) and type(b) in (int, float):
            try:
                return checked_number(operation(a, b))
            except ArithmeticError as error:
                raise Unsupported('Python numeric operation is undefined or overflows') from error
        # Rational(float) represents the already-rounded binary value exactly.
        a = sp.Rational(a) if type(a) in (int, float) else a
        b = sp.Rational(b) if type(b) in (int, float) else b
        return bounded(operation(a, b))
    raise Unsupported(f'unsupported scalar expression at line {node.lineno}')


def bindings(target, rhs):
    if isinstance(target, ast.Name):
        return [(target.id, rhs)]
    if (isinstance(target, (ast.Tuple, ast.List)) and isinstance(rhs, (ast.Tuple, ast.List))
            and len(target.elts)==len(rhs.elts) and all(isinstance(n,ast.Name) for n in target.elts)):
        return [(n.id, value) for n,value in zip(target.elts,rhs.elts)]
    raise Unsupported(f'ambiguous assignment target at line {target.lineno}')


def conditional_writes(stmt):
    """Forget branch-local scalar writes; do not choose or execute either branch."""
    safe = (ast.If,ast.Compare,ast.cmpop,ast.Name,ast.expr_context,ast.Constant,
            ast.BoolOp,ast.boolop,ast.UnaryOp,ast.unaryop,ast.BinOp,ast.operator,
            ast.Assign,ast.AugAssign,ast.Pass)
    if any(not isinstance(node,safe) for node in ast.walk(stmt)):
        raise Unsupported(f'conditional has unsupported effects at line {stmt.lineno}')
    return {node.id for node in ast.walk(stmt) if isinstance(node,ast.Name)
            and isinstance(node.ctx,ast.Store)}


def stable_module_literals(tree, parent):
    """Recognize immutable global literals in a closed module of scalar routines."""
    if parent not in tree.body:
        return {}
    functions = {stmt.name for stmt in tree.body if isinstance(stmt, ast.FunctionDef)}
    constants = {}
    seen_call = False
    safe_nodes = (ast.FunctionDef, ast.arguments, ast.Assign, ast.AugAssign, ast.For,
                  ast.Name, ast.expr_context, ast.Constant, ast.Tuple, ast.BinOp,
                  ast.UnaryOp, ast.operator, ast.unaryop, ast.Call, ast.Expr, ast.Pass)
    for stmt in tree.body:
        if isinstance(stmt, ast.FunctionDef):
            if stmt.args.args or stmt.decorator_list or stmt.returns or any(
                    not isinstance(node, safe_nodes) or isinstance(node, ast.Call) and
                    not (isinstance(node.func, ast.Name) and node.func.id == 'range')
                    for node in ast.walk(stmt)):
                return {}
        elif isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and not seen_call:
            target = stmt.targets[0]
            if not (isinstance(target, ast.Name) and isinstance(stmt.value, ast.Constant)
                    and type(stmt.value.value) in (int, float) and target.id not in functions):
                return {}
            constants[target.id] = checked_number(stmt.value.value)
        elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
            continue
        elif (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)
              and isinstance(stmt.value.func, ast.Name) and stmt.value.func.id in functions
              and not stmt.value.args and not stmt.value.keywords):
            seen_call = True
        else:
            return {}
    local_names = {node.id for node in ast.walk(parent)
                   if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
    return {name: value for name, value in constants.items() if name not in local_names}


def initial_context(tree, block):
    if isinstance(block,ast.FunctionDef):
        return {},set()
    parent = next((p for p in ast.walk(tree) if isinstance(p,(ast.Module,ast.FunctionDef))
                   and block in p.body),None)
    if parent is None:
        raise Unsupported('nested control flow does not establish a complete integration step')
    values = stable_module_literals(tree, parent) if isinstance(parent, ast.FunctionDef) else {}
    logs = set()
    for stmt in parent.body[:parent.body.index(block)]:
        if isinstance(stmt, ast.Assign) and len(stmt.targets)==1:
            try:
                pairs=bindings(stmt.targets[0],stmt.value)
                old=values.copy()
                for name,rhs in pairs:
                    values.pop(name,None)
                    logs.discard(name)
                    if isinstance(rhs,ast.List) and not rhs.elts:
                        logs.add(name)
                    else:
                        val=scalar(rhs,old)
                        if type(val) in (int, float):
                            values[name]=val
            except Unsupported:
                # An opaque initializer may call user code or mutate earlier bindings.
                values.clear()
                logs.clear()
        elif not isinstance(stmt,ast.Pass) and not (
                isinstance(stmt,ast.Expr) and isinstance(stmt.value,ast.Constant)):
            values.clear()
            logs.clear()
    return values, logs


def apply_step(statements, values, logs, position, velocity, step, concrete):
    for stmt in statements:
        if isinstance(stmt,ast.If):
            changed=conditional_writes(stmt)
            if changed & {position,velocity,step}:
                raise Unsupported(f'conditional state update at line {stmt.lineno}')
            if concrete:
                test = stmt.test
                comparisons = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt,
                               ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}
                if not (isinstance(test, ast.Compare) and len(test.ops) == 1
                        and type(test.ops[0]) in comparisons):
                    raise Unsupported('unsupported conditional comparison in numeric replay')
                left = scalar(test.left, values, True)
                right = scalar(test.comparators[0], values, True)
                branch = stmt.body if comparisons[type(test.ops[0])](left, right) else stmt.orelse
                apply_step(branch, values, logs, position, velocity, step, concrete=True)
            else:
                values.update({name: sp.Dummy(name, real=True) for name in changed})
        elif isinstance(stmt,(ast.Assign,ast.AnnAssign)):
            if isinstance(stmt,ast.AnnAssign) and not isinstance(stmt.annotation,(ast.Name,ast.Constant)):
                raise Unsupported(f'annotation with unknown effects at line {stmt.lineno}')
            if stmt.value is None:
                raise Unsupported(f'annotation without scalar assignment at line {stmt.lineno}')
            if isinstance(stmt,ast.Assign) and len(stmt.targets)!=1:
                raise Unsupported(f'chained assignment at line {stmt.lineno}')
            target=stmt.targets[0] if isinstance(stmt,ast.Assign) else stmt.target
            pairs=bindings(target,stmt.value)
            # All tuple RHSs see one snapshot, as in Python parallel assignment.
            updates={name:scalar(rhs,values,concrete) for name,rhs in pairs}
            values.update(updates)
        elif isinstance(stmt,ast.AugAssign) and isinstance(stmt.target,ast.Name):
            expr=ast.copy_location(ast.BinOp(stmt.target,stmt.op,stmt.value),stmt)
            values[stmt.target.id]=scalar(expr,values,concrete)
        elif isinstance(stmt,ast.Expr) and isinstance(stmt.value,ast.Call):
            call=stmt.value
            if not (isinstance(call.func,ast.Attribute) and isinstance(call.func.value,ast.Name)
                    and call.func.value.id in logs and call.func.attr in ('append','extend')
                    and len(call.args)==1 and not call.keywords):
                raise Unsupported(f'call with unknown effects at line {stmt.lineno}')
            arg=call.args[0]
            for item in arg.elts if isinstance(arg,(ast.Tuple,ast.List)) else (arg,):
                scalar(item,values,concrete)
        elif not isinstance(stmt,ast.Pass):
            raise Unsupported(f'unsupported {type(stmt).__name__} at line {stmt.lineno}')



def numeric_direction(block, initial, logs, position, velocity, step, restoring):
    """Certify direction over the entire bounded loop for its known initial state."""
    if not isinstance(block, ast.For):
        raise Unsupported('numeric direction requires a bounded range with known initial values')
    args = [scalar(arg, initial, concrete=True) for arg in block.iter.args]
    if not 1 <= len(args) <= 3 or any(type(arg) is not int for arg in args):
        raise Unsupported('range bounds must be known Python integers')
    try:
        iterations = range(*args)
        count = len(iterations)
    except (ValueError, OverflowError) as error:
        raise Unsupported('invalid or oversized range') from error
    if not count or count * sum(1 for _ in ast.walk(block)) > 250000:
        raise Unsupported('empty loop or numeric replay budget exceeded')
    values = initial.copy()
    if any(name not in values for name in (position, velocity, step)):
        raise Unsupported('numeric entry state or timestep is unknown')
    informative = False
    for index in iterations:
        values[block.target.id] = index
        q, old, h = (values[name] for name in (position, velocity, step))
        apply_step(block.body, values, logs, position, velocity, step, concrete=True)
        new = values[velocity]
        if q == 0:
            if new != old:
                raise Unsupported('velocity changes at zero displacement')
            continue
        if new == old or h == 0:
            raise Unsupported('executed update has no resolvable direction')
        # Compare signs directly: subtracting or multiplying to test sign could overflow.
        inward = ((new < old) ^ (q < 0) ^ (h < 0))
        if inward != restoring:
            raise Unsupported('rounded transition disagrees with the algebraic direction')
        informative = True
    if not informative:
        raise Unsupported('no nonzero displacement in this loop')
    return count


def analyze_transition(tree, block, position, velocity, step):
    q,u,h=(sp.Symbol(n,real=True) for n in (position,velocity,step))
    try:
        values, logs=initial_context(tree,block)
        initial = values.copy()
        writes={n.id for stmt in block.body for n in ast.walk(stmt)
                if isinstance(n,ast.Name) and isinstance(n.ctx,(ast.Store,ast.Del))}
        if step in writes or values.get(step)==0:
            raise Unsupported('timestep is zero or reassigned during the step')
        if isinstance(block,ast.For):
            if not isinstance(block.target,ast.Name) or block.target.id in (position,velocity,step):
                raise Unsupported('loop index overlaps or obscures the state')
            writes.add(block.target.id)
            if not range_is_unshadowed(tree):
                raise Unsupported('the built-in range iterator is not established')
            if not (isinstance(block.iter,ast.Call) and isinstance(block.iter.func,ast.Name)
                    and block.iter.func.id=='range' and not block.iter.keywords
                    and all(isinstance(a,(ast.Constant,ast.Name)) for a in block.iter.args)):
                raise Unsupported('loop iterator is outside the supported range form')
        if isinstance(block,ast.While) and not all(isinstance(n,(ast.Compare,ast.cmpop,
                ast.BoolOp,ast.boolop,ast.Name,ast.Load,ast.Constant))
                for n in ast.walk(block.test)):
            raise Unsupported('loop guard may mutate state')
        # Initial scalar state is symbolic, even when initialized to a literal.
        values={k:v for k,v in values.items() if k not in writes|{position,velocity,step}}
        logs-=writes
        apply_step(block.body, values, logs, position, velocity, step, concrete=False)
        final_q,final_u=values.get(position,q),values.get(velocity,u)
        dq=final_q-q
        if all(sp.cancel(dq-h*rate)!=0 for rate in (u,final_u)):
            raise Unsupported('net displacement does not match a supported velocity update')
        acceleration=sp.cancel((final_u-u)/h)
        coefficient=sp.cancel(acceleration/q)
        if coefficient.free_symbols & {q,u,h}:
            raise Unsupported('net velocity increment is not a constant linear displacement term')
        if coefficient.has(sp.Dummy) or (coefficient.is_negative is not True
                                        and coefficient.is_positive is not True):
            raise Unsupported('net displacement coefficient has unresolved sign')
        restoring = bool(coefficient.is_negative)
        count = numeric_direction(block, initial, logs, position, velocity, step, restoring)
        return RestoringCheck(position,velocity,step,block.lineno,block.end_lineno,str(coefficient),
                              restoring, f'Python scalar replay checked {count} iterations.')
    except Unsupported as err:
        return RestoringCheck(position,velocity,step,block.lineno,block.end_lineno,None,None,str(err))
