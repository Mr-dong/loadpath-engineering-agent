"""Dimension-aware arithmetic and restricted claim re-derivation."""
import ast
import json
import math
import sys
from dataclasses import dataclass

# Length, mass, time, temperature, current.
ZERO = (0, 0, 0, 0, 0)
L = (1, 0, 0, 0, 0)
M = (0, 1, 0, 0, 0)
T = (0, 0, 1, 0, 0)
FORCE = (1, 1, -2, 0, 0)
PRESSURE = (-1, 1, -2, 0, 0)
POWER = (2, 1, -3, 0, 0)
UNITS = {
    "one": (1, ZERO), "m": (1, L), "mm": (.001, L), "cm": (.01, L),
    "ft": (.3048, L), "inch": (.0254, L), "kg": (1, M), "s": (1, T),
    "min": (60, T), "h": (3600, T), "K": (1, (0,0,0,1,0)),
    "A": (1, (0,0,0,0,1)), "N": (1, FORCE), "kN": (1000, FORCE),
    "lbf": (4.4482216152605, FORCE), "Pa": (1, PRESSURE),
    "kPa": (1000, PRESSURE), "MPa": (1e6, PRESSURE),
    "psi": (6894.757293168, PRESSURE), "ksi": (6894757.293168, PRESSURE),
    "W": (1, POWER), "kW": (1000, POWER), "MW": (1e6, POWER),
    "V": (1, (2,1,-3,0,-1)), "kV": (1000, (2,1,-3,0,-1)),
    "litre": (.001, (3,0,0,0,0)),
}

@dataclass(frozen=True)
class Quantity:
    value: float
    dim: tuple = ZERO

    def combine(self, other, op):
        if op in ("add", "sub"):
            if self.dim != other.dim:
                raise ValueError("Addition requires matching dimensions")
            return Quantity(self.value + (other.value if op == "add" else -other.value), self.dim)
        if op == "mul":
            return Quantity(self.value * other.value, tuple(a+b for a,b in zip(self.dim, other.dim)))
        if op == "div":
            return Quantity(self.value / other.value, tuple(a-b for a,b in zip(self.dim, other.dim)))
        if op == "pow":
            if other.dim != ZERO or abs(other.value) > 6 or other.value != int(other.value):
                raise ValueError("Power must be a small dimensionless integer")
            return Quantity(self.value ** int(other.value), tuple(a*int(other.value) for a in self.dim))
        raise ValueError("Unsupported operation")

OPS = {ast.Add: "add", ast.Sub: "sub", ast.Mult: "mul", ast.Div: "div", ast.Pow: "pow"}

def evaluate(expression, names=None):
    """Evaluate arithmetic only. Names must be supplied quantities."""
    if len(expression) > 1000:
        raise ValueError("Expression too long")
    root = ast.parse(expression, mode="eval")
    if len(list(ast.walk(root))) > 100:
        raise ValueError("Expression too complex")
    names = names or {}
    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            q = Quantity(float(node.value))
        elif isinstance(node, ast.Name) and node.id in names:
            q = names[node.id]
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            x = visit(node.operand)
            q = Quantity(x.value * (-1 if isinstance(node.op, ast.USub) else 1), x.dim)
        elif isinstance(node, ast.BinOp) and type(node.op) in OPS:
            q = visit(node.left).combine(visit(node.right), OPS[type(node.op)])
        else:
            raise ValueError("Unsupported expression or unknown name")
        if not math.isfinite(q.value):
            raise ValueError("Non-finite result")
        return q
    return visit(root.body)

def unit(name):
    # Compound units use expressions such as kN/m**2 or N*m.
    return evaluate(name, {k: Quantity(v, d) for k,(v,d) in UNITS.items()})

def measured(value, units):
    u = unit(units)
    return Quantity(float(value)*u.value, u.dim)

def audit_claim(claim):
    """Check declared arithmetic and dimensions; source is an unverified citation."""
    try:
        if not claim.get("source"):
            raise ValueError("Missing source reference")
        inputs = {k: measured(v["value"], v["unit"]) for k,v in claim["inputs"].items()}
        actual = evaluate(claim["expression"], inputs)
        expected = measured(claim["value"], claim["unit"])
        if actual.dim != expected.dim:
            raise ValueError("Result dimensions differ from declared unit")
        relative = max(0.0, float(claim.get("relative_tolerance", 1e-6)))
        absolute = max(0.0, float(claim.get("absolute_tolerance", 0))) * unit(claim["unit"]).value
        ok = math.isclose(actual.value, expected.value, rel_tol=relative, abs_tol=absolute)
        return {"id": claim.get("id"), "ok": ok,
                "computed": actual.value/unit(claim["unit"]).value,
                "declared": claim["value"], "unit": claim["unit"], "source": claim["source"]}
    except (ValueError, KeyError, TypeError, SyntaxError, ZeroDivisionError, OverflowError) as e:
        return {"id": claim.get("id"), "ok": False, "error": str(e)}

if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        claims = json.load(f)
    results = [audit_claim(c) for c in claims]
    print(json.dumps(results, indent=2))
    sys.exit(0 if all(r["ok"] for r in results) else 1)
