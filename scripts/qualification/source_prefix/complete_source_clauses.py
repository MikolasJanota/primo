"""Experimental QF_LRA original-source Alethe completion (see the coverage report)."""

from collections import defaultdict
from fractions import Fraction
from itertools import pairwise

from alethe_definitions import proof_definitions, tokenize
from native_proof_source import ProofSource
from source_order_clauses import name, parse, serialize


class Unsupported(ValueError):
    """The experiment does not encode this input."""


def number(value):
    return f"{value.numerator}.0" if value.denominator == 1 else str(value)


class NumberedClauses:
    """DIMACS input with one Alethe label per clause and one term per variable."""

    def __init__(self, refs, clauses, labels):
        self.refs = refs
        self.clauses = clauses
        self.labels = labels

    def lit(self, i):
        return self.refs[i] if i > 0 else f"(not {self.refs[-i]})"

    def dimacs(self, excluded=frozenset()):
        return (
            f"p cnf {len(self.refs) - 1} {len(self.clauses) - 1 - len(excluded)}\n"
            + "".join(
                " ".join(map(str, clause)) + " 0\n"
                for i, clause in enumerate(self.clauses[1:], 1)
                if i not in excluded
            )
        )

    def resolution_slice(self, trace):
        """Trace named premises back from the first empty LRAT clause."""
        steps = {}
        empty = None
        for line in trace.splitlines():
            tokens = line.split()
            if tokens[1] == "d":
                continue
            i, *body = map(int, tokens)
            k = body.index(0)
            clause, parents = body[:k], body[k + 1 : -1]
            if not parents or any(h <= 0 or h >= i for h in parents):
                raise Unsupported("non-RUP LRAT record")
            steps[i] = (clause, parents)
            if not clause:
                empty = i
                break
        if empty is None:
            raise Unsupported("missing LRAT empty clause")
        used = set()
        todo = [empty]
        while todo:
            i = todo.pop()
            if i in used:
                continue
            used.add(i)
            if i in steps:
                clause, parents = steps[i]
                # LRAT unit propagation starts with the complements of the goal.
                # A leading unit already assumed there does no work. Replaying it
                # in reverse would resolve away a literal needed in the conclusion.
                start = 0
                while clause and start < len(parents) - 1:
                    parent = parents[start]
                    unit = (
                        self.clauses[parent]
                        if parent < len(self.clauses)
                        else steps.get(parent, ((), ()))[0]
                    )
                    if len(unit) != 1 or -unit[0] not in clause:
                        break
                    start += 1
                if start:
                    parents = parents[start:]
                    steps[i] = clause, parents
                todo.extend(parents)
            elif not 0 < i < len(self.clauses):
                raise Unsupported("unknown LRAT dependency")
        return steps, used

    def resolution_steps(self, trace, explicit_contraction=False, prefix="r"):
        steps, used = self.resolution_slice(trace)
        lines = self.write_resolution(steps, used, explicit_contraction, prefix)
        return {i for i in used if i < len(self.clauses)}, lines

    def write_resolution(self, steps, used, explicit_contraction, prefix):
        lines = []
        for i, (clause, parents) in steps.items():
            if i in used:
                hints = " ".join(
                    self.labels[j] if j < len(self.labels) else f"{prefix}{j}"
                    for j in reversed(parents)
                )
                rule = "resolution"
                if explicit_contraction and len(parents) == 1:
                    parent = parents[0]
                    before = (
                        self.clauses[parent]
                        if parent < len(self.clauses)
                        else steps[parent][0]
                    )
                    unique = list(dict.fromkeys(before))
                    if set(unique) == set(clause) and len(unique) == len(clause):
                        # Contraction preserves the order of the surviving literals.
                        # Later LRAT hints address this clause by id and membership.
                        if len(before) > len(unique):
                            rule, clause = "contraction", unique
                        else:
                            rule = "reordering"
                literals = " ".join(self.lit(x) for x in clause)
                lines.append(
                    f"(step {prefix}{i} (cl {literals}) :rule {rule} :premises ({hints}))\n"
                )
        return lines


class SourceClauses(NumberedClauses):
    def __init__(
        self,
        source,
        definitions,
        *,
        publication=False,
        normalize_negations=False,
        normalize_ite_discharge=False,
    ):
        self.publication = publication
        self.normalize_negations = normalize_negations
        self.normalize_ite_discharge = normalize_ite_discharge
        self.prefix = "primo!e2e!"
        if isinstance(source, ProofSource):
            self.symbols = dict(source.symbols)
            self.assertions = source.assertions
            names = source.names
        else:
            forms = parse(source)
            self.symbols = {
                name(form[1]): form[3] if form[0] == "define-fun" else form[-1]
                for form in forms
                if form[0] in ("declare-fun", "declare-const", "define-fun")
            }
            self.assertions = [form[1] for form in forms if form[0] == "assert"]
            names = set(tokenize(source))
        self.symbols.update({"true": "Bool", "false": "Bool"})
        if isinstance(definitions, str):
            definitions = parse(definitions)
        definition_names = [symbol for _, symbol, _ in definitions]
        while any(self.prefix in key for key in names) or any(
            self.prefix in key for key in definition_names
        ):
            self.prefix += "_"
        self.header = proof_definitions(source, definitions)
        self.macros = []
        self.nodes = [("", (), "")]
        super().__init__([""], [()], [""])
        self.variables = [0]
        self.ids = {}
        self.aux = {}
        for _, symbol, term in definitions:
            self.aux[symbol] = self.term(term, {})
        self.lines = [""]
        self.assumptions = set()
        self.native = set()
        self.deferred_native = {}

    def term(self, node, env):
        if isinstance(node, str):
            if node in env:
                return env[node]
            if node in self.aux:
                return self.aux[node]
            sort = None if node[:1].isdigit() else self.symbols.get(name(node))
            if sort is None:
                try:
                    value = Fraction(node)
                except (ValueError, ZeroDivisionError) as err:
                    raise Unsupported(f"unknown symbol {node}") from err
                node, sort = number(value), "Real"
            return self.intern(node, (), sort)
        op, *args = node
        if op == "let":
            bindings, body = args
            local = {key: self.term(value, env) for key, value in bindings}
            return self.term(body, env | local)
        if op == "!":
            return self.term(args[0], env)
        children = tuple(self.term(child, env) for child in args)
        if op in ("+", "-", "*", "/"):
            sort = "Real"
        elif op == "ite":
            sort = self.nodes[children[1]][2]
        elif op in (
            "<",
            "<=",
            ">",
            ">=",
            "=",
            "distinct",
            "and",
            "or",
            "not",
            "=>",
            "xor",
        ):
            sort = "Bool"
        else:
            raise Unsupported(f"operator {op}")
        return self.intern(op, children, sort)

    def intern(self, op, args, sort):
        key = (op, args, sort)
        if key in self.ids:
            return self.ids[key]
        i = len(self.nodes)
        if i > 100000:
            raise Unsupported("term limit")
        self.ids[key] = i
        self.nodes.append(key)
        ref = op
        if args:
            ref = f"{self.prefix}t{i}"
            expr = " ".join(self.refs[x] for x in args)
            self.macros.append(f"(define-fun {ref} () {sort} ({op} {expr}))\n")
        self.refs.append(ref)
        self.variables.append(-self.variables[args[0]] if op == "not" and args else i)
        return i

    def add(self, lits, rule, *, args="", line=None, label=None, prelude=""):
        n = len(self.clauses)
        label = label or f"{self.prefix}s{n}"
        if line is None:
            clause = " ".join(self.lit(x) for x in lits)
            line = f"(step {label} (cl {clause}) :rule {rule}{args})\n"
        if self.normalize_negations and rule:
            # DIMACS folds leading negations. Alethe reordering and contraction
            # compare literal syntax. Expose each double-negation removal first.
            printed = [self.lit(x) for x in lits]
            for k, literal in enumerate(lits):
                node = abs(literal)
                depth = int(literal < 0)
                while self.nodes[node][0] == "not":
                    node = self.nodes[node][1][0]
                    depth += 1
                while depth >= 2:
                    depth -= 2
                    term = "(not " * depth + self.lit(node) + ")" * depth
                    tag = f"{label}.nn{k}.{depth}"
                    line += (
                        f"(step {tag} (cl (not {printed[k]}) {term}) :rule not_not)\n"
                    )
                    printed[k] = term
                    next_label = tag + ".r"
                    line += f"(step {next_label} (cl {' '.join(printed)}) :rule resolution :premises ({label} {tag}))\n"
                    label = next_label
        self.lines.append(prelude + line)
        self.labels.append(label)
        self.clauses.append(
            tuple(self.variables[abs(x)] * (1 if x > 0 else -1) for x in lits)
        )
        return n

    def native_line(self, index, raw, step, lits):
        # RUP uses syntactic literals. Bridge each raw comparison to its
        # abbreviation before resolving with the original arithmetic lemma.
        lines = [raw.rstrip("\r\n") + "\n"]
        parents = [step[1]]
        for k, (original, literal) in enumerate(zip(step[2][1:], lits, strict=True)):
            opposite = original[1] if original[0] == "not" else ["not", original]
            label = f"{self.prefix}n{index}.{k}"
            lines.append(
                f"(step {label} (cl {serialize(opposite)} {self.lit(literal)}) :rule la_generic :args (1.0 1.0))\n"
            )
            parents.append(label)
        clause = " ".join(self.lit(x) for x in lits)
        lines.append(
            f"(step {self.prefix}s{index} (cl {clause}) :rule resolution :premises ({' '.join(parents)}))\n"
        )
        return "".join(lines)

    def build(self, sidecar, *, native_groups=None):
        for assertion in self.assertions:
            i = self.term(assertion, {})
            label = f"{self.prefix}a{len(self.assumptions)}"
            self.assumptions.add(
                self.add(
                    [i], "", label=label, line=f"(assume {label} {self.refs[i]})\n"
                )
            )
        if native_groups is None:
            native_groups = (
                (raw, parse(raw)[0])
                for raw in sidecar.splitlines(keepends=True)
                if ":rule la_generic " in raw
            )
        for raw, step in native_groups:
            lits = [self.term(t, {}) for t in step[2][1:]]
            index = len(self.clauses)
            if raw is None:
                # LRAT needs only signed literals. Expand the native proof and
                # its syntactic bridges once the closing trace uses this input.
                self.deferred_native[index] = (step, lits)
                line = ""
            else:
                line = self.native_line(index, raw, step, lits)
            self.native.add(self.add(lits, "resolution", line=line))
        for i, (op, args, sort) in enumerate(self.nodes):
            if op == "ite" and sort == "Real":
                self.real_ite(i, args)
            if sort != "Bool":
                continue
            if op in ("true", "false"):
                self.add([i if op == "true" else -i], op)
            elif op in ("or", "and"):
                sign = 1 if op == "and" else -1
                indexed, full = (
                    ("and_pos", "and_neg") if sign == 1 else ("or_neg", "or_pos")
                )
                for k, child in enumerate(args):
                    self.add([-sign * i, sign * child], indexed, args=f" :args ({k})")
                self.add([sign * i, *(-sign * x for x in args)], full)
            elif op == "ite":
                a, b, c = args
                for rule, cl in (
                    ("ite_pos1", [-i, a, c]),
                    ("ite_pos2", [-i, -a, b]),
                    ("ite_neg1", [i, a, -c]),
                    ("ite_neg2", [i, -a, -b]),
                ):
                    self.add(cl, rule)
            elif op == "=>" and len(args) == 2:
                a, b = args
                for rule, cl in (
                    ("implies_pos", [-i, -a, b]),
                    ("implies_neg1", [i, a]),
                    ("implies_neg2", [i, -b]),
                ):
                    self.add(cl, rule)
            elif op in ("=", "xor") and len(args) == 2:
                a, b = args
                if self.publication and op == "=" and a == b:
                    self.add([i], "refl")
                elif self.nodes[a][2] == "Real":
                    self.real_equality(i, a, b)
                else:
                    for k, (p, q, r) in enumerate(
                        ((-i, a, -b), (-i, -a, b), (i, -a, -b), (i, a, b))
                        if op == "="
                        else ((-i, a, b), (-i, -a, -b), (i, a, -b), (i, -a, b))
                    ):
                        self.add(
                            [p, q, r],
                            ("equiv" if op == "=" else "xor")
                            + ("_pos" if k < 2 else "_neg")
                            + str(k % 2 + 1),
                        )
        self.order_bridges()

    def real_ite(self, i, args):
        g, t, e = args
        for sign, branch in ((1, t), (-1, e)):
            eq = self.intern("=", (i, branch), "Bool")
            tag = f"{self.prefix}ite{len(self.clauses)}"
            cond = self.lit(sign * g)
            const = "true" if sign == 1 else "false"
            constant_lit = "true" if sign == 1 else "(not false)"
            equ = f"(= {self.lit(g)} {const})"
            value = f"(ite {const} {self.lit(t)} {self.lit(e)})"
            gate_rule = "equiv_neg1" if sign == 1 else "equiv_neg2"
            other = "(not true)" if sign == 1 else "false"
            lines = [
                f"(anchor :step {tag})",
                f"(assume {tag}.a {cond})",
                f"(step {tag}.c (cl {constant_lit}) :rule {const})",
                f"(step {tag}.g (cl {equ} {self.lit(-sign * g)} {other}) :rule {gate_rule})",
                f"(step {tag}.b (cl {equ}) :rule resolution :premises ({tag}.g {tag}.a {tag}.c))",
                f"(step {tag}.h (cl (= {self.lit(i)} {value})) :rule cong :premises ({tag}.b))",
                f"(step {tag}.v (cl (= {value} {self.lit(branch)})) :rule ite_simplify)",
                f"(step {tag}.r (cl {self.lit(eq)}) :rule trans :premises ({tag}.h {tag}.v))",
                f"(step {tag} (cl (not {cond}) {self.lit(eq)}) :rule subproof :discharge ({tag}.a))",
            ]
            clause = [-sign * g, eq]
            if self.normalize_ite_discharge:
                # subproof negates the actual assumption, including its leading not.
                condition = g if sign == 1 else self.intern("not", (g,), "Bool")
                clause[0] = -condition
            self.add(
                clause,
                "subproof" if self.normalize_ite_discharge else "",
                label=tag,
                line="\n".join(lines) + "\n",
            )

    def real_equality(self, i, a, b):
        lo = self.intern("<=", (a, b), "Bool")
        hi = self.intern("<=", (b, a), "Bool")
        self.add([-i, lo], "la_generic", args=" :args ((- 1.0) 1.0)")
        self.add([-i, hi], "la_generic", args=" :args (1.0 1.0)")
        lits = [i, -lo, -hi]
        disj = f"{self.prefix}eq{i}"
        terms = " ".join(self.lit(x) for x in lits)
        prelude = f"(step {disj} (cl (or {terms})) :rule la_disequality)\n"
        self.add(lits, "or", args=f" :premises ({disj})", prelude=prelude)

    def order_bridges(self):
        # Polynomial coordinates are interned Real term IDs; 0 is the constant.
        poly = {}
        groups = defaultdict(list)
        for i, (op, args, sort) in enumerate(self.nodes):
            if sort == "Real":
                if not args:
                    try:
                        poly[i] = {0: Fraction(op)}
                        continue
                    except ValueError:
                        pass
                factors = None
                if op in ("+", "-") and args:
                    factors = [
                        1 if op == "+" or k == 0 and len(args) > 1 else -1
                        for k in range(len(args))
                    ]
                elif op == "*" and len(args) == 2:
                    for k, a in enumerate(args):
                        if not (poly[a].keys() - {0}):
                            factors = [0, 0]
                            factors[1 - k] = poly[a].get(0, 0)
                            break
                elif (
                    op == "/"
                    and len(args) == 2
                    and not (poly[args[1]].keys() - {0})
                    and poly[args[1]].get(0)
                ):
                    factors = [1 / poly[args[1]][0], 0]
                if factors is None:
                    poly[i] = {i: 1}
                else:
                    p = defaultdict(Fraction)
                    for a, f in zip(args, factors, strict=True):
                        for v, c in poly[a].items():
                            p[v] += f * c
                    poly[i] = {v: c for v, c in p.items() if c}
            elif op in ("<", "<=", ">", ">="):
                a, b = args if op in (">", ">=") else reversed(args)
                p = poly[a].copy()
                for v, c in poly[b].items():
                    p[v] = p.get(v, 0) - c
                bound = -p.pop(0, 0)
                vector = sorted((v, c) for v, c in p.items() if c)
                strict = op in ("<", ">")
                if not vector:
                    holds = 0 > bound if strict else 0 >= bound
                    self.add([i if holds else -i], "la_generic", args=" :args (1.0)")
                    continue
                scale = Fraction(abs(vector[0][1]))
                for sign in (1, -1):
                    key = tuple((v, sign * c / scale) for v, c in vector)
                    groups[key].append(
                        (
                            sign * bound / scale,
                            strict if sign == 1 else not strict,
                            sign * i,
                            1 / scale,
                        )
                    )
        for rows in groups.values():
            rows.sort()
            for weak, strong in pairwise(rows):
                self.implies_order(strong, weak)
                if strong[:2] == weak[:2]:
                    self.implies_order(weak, strong)

    def implies_order(self, a, b):
        self.add(
            [-a[2], b[2]], "la_generic", args=f" :args ({number(a[3])} {number(b[3])})"
        )

    def omit_native(self):
        """Keep all term definitions and non-native clauses, renumbering DIMACS inputs."""
        retained = [i for i in range(len(self.clauses)) if i not in self.native]
        self.assumptions = {j for j, i in enumerate(retained) if i in self.assumptions}
        self.clauses = [self.clauses[i] for i in retained]
        self.lines = [self.lines[i] for i in retained]
        self.labels = [self.labels[i] for i in retained]
        self.native.clear()
        self.deferred_native.clear()

    def write_proof(self, lines):
        header = self.header + self.macros
        if self.publication:
            # Headers are topologically ordered. A selected macro may refer
            # to an earlier definition, including a quoted source-prefix name.
            declarations = []
            names = set()
            for line in header:
                tokens = tokenize(line)
                name = tokens[2].strip("|")
                names.add(name)
                declarations.append((name, tokens[6:], line))
            used = set()
            for line in lines:
                used.update(names.intersection(t.strip("|") for t in tokenize(line)))
            header = []
            for name, body, line in reversed(declarations):
                if name in used:
                    header.append(line)
                    used.update(names.intersection(t.strip("|") for t in body))
            header.reverse()
        return "".join([*header, *lines])

    def complete(self, trace, explicit_contraction=False):
        used, derived = self.resolution_steps(trace, explicit_contraction)
        lines = [self.lines[i] for i in sorted(used & self.assumptions)]
        for i in sorted(used - self.assumptions):
            if i < len(self.lines):
                if i in self.deferred_native:
                    step, lits = self.deferred_native[i]
                    lines.append(self.native_line(i, serialize(step), step, lits))
                lines.append(self.lines[i])
        lines.extend(derived)
        return (
            self.write_proof(lines),
            sorted(used & self.native),
            len(used & self.assumptions),
        )
