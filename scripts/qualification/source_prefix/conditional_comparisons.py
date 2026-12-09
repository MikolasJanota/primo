"""Transport an order atom through a Real ITE branch (Alethe rules 10 and 24)."""

from functools import cache


def connect_conditional_comparisons(problem):
    # Snapshot order atoms and seed both order directions of written equalities.
    # real_equality later constructs these same terms and proves their connection.
    pending = []
    for i, (op, args, _) in enumerate(problem.nodes.copy()):
        if op in ("<", "<=", ">", ">="):
            pending.append(i)
        elif op == "=" and len(args) == 2 and problem.nodes[args[0]][2] == "Real":
            pending.append(problem.intern("<=", args, "Bool"))
            pending.append(problem.intern("<=", args[::-1], "Bool"))

    @cache
    def outer_conditional(i):
        op, args, _ = problem.nodes[i]
        if op == "ite":
            return i
        for child in args:
            found = outer_conditional(child)
            if found:
                return found
        return None

    visited = set()
    while pending:
        atom = pending.pop()
        if atom in visited:
            continue
        visited.add(atom)
        conditional = outer_conditional(atom)
        if conditional is None:
            continue
        for branch in dict.fromkeys(problem.nodes[conditional][1][1:]):
            pending.append(prove_branch(problem, atom, conditional, branch))


def prove_branch(problem, atom, conditional, branch):
    eq = problem.intern("=", (conditional, branch), "Bool")
    tag = f"{problem.prefix}branch{atom}_{branch}"
    lines = [f"(anchor :step {tag})", f"(assume {tag}.a {problem.lit(eq)})"]

    @cache
    def substitute(i):
        if i == conditional:
            return branch, tag + ".a"
        op, args, sort = problem.nodes[i]
        # Other conditionals are opaque coordinates on this branch.
        if op == "ite" or not args:
            return i, None
        children = [substitute(c) for c in args]
        premises = [label for _, label in children if label]
        if not premises:
            return i, None
        j = problem.intern(op, tuple(c for c, _ in children), sort)
        label = f"{tag}.c{i}"
        lines.append(
            f"(step {label} (cl (= {problem.lit(i)} {problem.lit(j)}))"
            f" :rule cong :premises ({' '.join(premises)}))"
        )
        return j, label

    other, _ = substitute(atom)
    equiv = problem.intern("=", (atom, other), "Bool")
    lines.append(
        f"(step {tag} (cl (not {problem.lit(eq)}) {problem.lit(equiv)})"
        f" :rule subproof :discharge ({tag}.a))"
    )
    problem.add([-eq, equiv], "", label=tag, line="\n".join(lines) + "\n")
    return other
