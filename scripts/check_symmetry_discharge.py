"""Finite check of docs/leads/uf-symmetry-composition.md, without a solver."""

from itertools import product


def restrictions(width, size, precedence):
    for i in range(size):
        for j in reversed(range(1, width)):
            if j > i or precedence:
                yield i, j


def holds(row, entry):
    i, j = entry
    return row[i] != j or (j <= i and j - 1 in row[:i])


def exchange(row, j):
    return tuple(j if x == j - 1 else j - 1 if x == j else x for x in row)


def check_rows(precedence):
    identities = exchanges = 0
    for width in range(2, 6):
        for size in range(1, 6):
            order = list(restrictions(width, size, precedence))
            # One extra class represents all values outside the group.
            for row in product(range(width + 1), repeat=size):
                for index, entry in enumerate(order):
                    if holds(row, entry):
                        identities += 1
                        continue
                    i, j = entry
                    swapped = exchange(row, j)
                    if j in row[:i] or j - 1 in row[:i] or not all(
                        holds(swapped, prior) for prior in order[: index + 1]
                    ):
                        raise AssertionError((precedence, width, row, entry, swapped))
                    exchanges += 1
                    # No later entry has a satisfied prefix in this valuation.
                    break
    return identities, exchanges


def check_composition():
    # Prior group excludes a subset of {a,b,c} for the same fixed term.
    # Its conjunction must survive the new group's swap (b,c).
    preserved = rejected = 0
    for mask in range(8):
        excluded = {x for x in range(3) if mask & (1 << x)}
        invariant = set(exchange(excluded, 2)) == excluded
        counterexample = any(
            x not in excluded and y in excluded
            for x, y in enumerate(exchange(range(4), 2))
        )
        if invariant == counterexample:
            raise AssertionError(excluded)
        if invariant:
            preserved += 1
        else:
            rejected += 1
    return preserved, rejected


def main():
    for mode in (False, True):
        identities, exchanges = check_rows(mode)
        print(f"precedence={mode} identities={identities} exchanges={exchanges}")
    preserved, rejected = check_composition()
    print(f"overlap preserved={preserved} rejected={rejected}")
    # Ascending order would break the already enforced first exclusion.
    if not holds((2,), (0, 1)) or holds(exchange((2,), 2), (0, 1)):
        raise AssertionError("missing ascending-order counterexample")


if __name__ == "__main__":
    main()
