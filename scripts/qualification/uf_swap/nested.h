#include "prover/core/export.h"

// Private helpers for swap.c. Design and proof obligations in the coverage
// note, "Nested substitutions of object values". All symbols belong to the
// loaded challenge or its current theory. Only the theorem crosses frames.
enum { MAX_GROUPS = 64 };
typedef struct {
  Symbol a, b, t, p, q, r, row;
} Group;

// Match build-challenge.c's balanced variable_tree over X. Substitute
// the tuple of object projections, not a permutation of Boolean atoms.
static Symbol pack(const Symbol* values, size_t n) {
  if (n == 1) return values[0];
  size_t left = (n + 1) / 2;
  Symbol x = pack(values, left);
  return term(boolean.Pair, x, pack(values + left, n - left));
}
static Theorem project(Symbol g, Symbol target) {
  if (g == target)
    return proof_as_application(proof_symm(bool_implies_refl(g)), boolean.Impl, g, g);
  ThmBody h = *get_thm(theory_node(g).definition);
  if (h.f != boolean.And) return 0;
  for (int i = 0; i < 2; i++) {
    Theorem sub = project(i ? h.y : h.x, target);
    if (sub) return bool_implication_transitive(bool_and_projection(h.x, h.y, i != 0), sub);
  }
  return 0;
}
static Theorem premise(Symbol g, Symbol target) {
  Theorem t = project(g, target);
  theory_require(t != 0, "missing conjunct");
  return t;
}
static Theorem contradiction(Symbol g, Symbol atom, Theorem positive) {
  Theorem both_signs = bool_implications_conjoin(positive, premise(g, neg(atom)));
  Symbol atoms[] = {g, atom};
  Theorem rule = boolean_tautology(implies(implies(g, both(atom, neg(atom))), neg(g)), 2, atoms);
  return apply(rule, proof_equation(both_signs));
}

// Deliberately use only p -> r. Without the exclusion, p=false,q=true
// does not imply r from these selected premises.
static Theorem branch(Symbol g, const Group* rows, size_t n) {
  ScratchMark frame = theory_scratch_mark();
  if (n > 1) {
    size_t left = (n + 1) / 2;
    Theorem l = branch(g, rows, left);
    Theorem r = branch(g, rows + left, n - left);
    return theory_scratch_return(frame, bool_implications_conjoin(l, r));
  }
  Symbol p = rows->p, q = rows->q, r = rows->r;
  Symbol domain = either(p, q), forward = implies(p, r);
  Theorem facts = bool_implications_conjoin(premise(g, domain), premise(g, forward));
  facts = bool_implications_conjoin(facts, premise(g, neg(q)));
  Symbol body = both(both(domain, forward), neg(q)), atoms[] = {p, q, r};
  Theorem law = boolean_tautology(implies(body, r), 3, atoms);
  return theory_scratch_return(
      frame, bool_implication_transitive(facts, proof_as_application(law, boolean.Impl, body, r)));
}

// Return the original guard = its permutation, without inspecting the
// previous refutation. Every other group is fixed by this transposition.
static Theorem transport(Symbol g, const Group* v) {
  if (g == v->row) {
    Symbol f = implies(v->p, v->r), s = implies(v->q, v->r), atoms[] = {f, s};
    Theorem domain = bool_or_commutative(v->p, v->q);
    Theorem arrows = boolean_equation(both(f, s), both(s, f), 2, atoms);
    Theorem neq = proof_diagonal_congruence(boolean.Not, eq_symmetric_values(v->a, v->b));
    return proof_congruence(boolean.And, proof_congruence(boolean.And, domain, arrows), neq);
  }
  ThmBody h = *get_thm(theory_node(g).definition);
  if (h.f != boolean.And) return proof_refl(g);
  Theorem l = transport(h.x, v);
  Theorem r = transport(h.y, v);
  return proof_congruence(boolean.And, l, r);
}

static Theorem forced(Symbol g, Symbol atom, Theorem restricted) {
  Symbol atoms[] = {g, atom};
  Theorem law = boolean_tautology(implies(neg(both(g, neg(atom))), implies(g, atom)), 2, atoms);
  return proof_as_application(apply(law, restricted), boolean.Impl, g, atom);
}

static Theorem nested(const SatClauses* s, Symbol original, bool wrong) {
  uint64_t count = 0;
  theory_require(theorem_metadata_property(&s->metadata, "smt.declarations", &count) && count &&
                     count % 4 == 0 && count <= 4 * MAX_GROUPS,
                 "four declarations per group");
  Symbol values[4 * MAX_GROUPS], guards[MAX_GROUPS + 1];
  Group rows[MAX_GROUPS] = {0};
  size_t n = count / 4;
  guards[0] = original;
  for (size_t i = 0; i < count; i++) {
    char key[64];
    snprintf(key, sizeof(key), "smt.declaration.%zu", i + 1);
    theory_require(
        theorem_metadata_property(&s->metadata, key, &values[i]) && values[i] <= s->last_symbol,
        "object declaration");
  }
  for (size_t i = 0; i < n; i++) {
    Symbol a = values[4 * i], b = values[4 * i + 1], t = values[4 * i + 2], u = values[4 * i + 3];
    Symbol p = eq_value(a, t), q = eq_value(b, t), r = eq_value(t, u);
    Symbol arrows = both(implies(p, r), implies(q, r));
    Symbol row = both(both(either(p, q), arrows), neg(eq_value(a, b)));
    rows[i] = (Group){a, b, t, p, q, r, row};
    guards[i + 1] = both(guards[i], neg(q));
  }
  ThmBody root = *get_thm(theory_node(original).definition);
  ThmBody denied = *get_thm(theory_node(root.y).definition);
  theory_require(root.f == boolean.And && denied.f == boolean.Not, "expected denied conjunction");
  uint64_t start = record_proof_input_steps(), swaps = 0;
  unsigned saved = proof_export_profile_scope(1);
  ScratchMark mark = theory_scratch_mark();
  Theorem refutation = contradiction(guards[n], denied.x, branch(guards[n], rows, n));
  refutation = theory_scratch_return(mark, refutation);
  uint64_t built = record_proof_input_steps();
  for (size_t i = n; i-- > 0;) {
    Group v = rows[i];
    Symbol g = guards[i];
    proof_export_profile_scope(2);
    uint64_t before = record_proof_input_steps();
    values[4 * i] = v.b;
    values[4 * i + 1] = v.a;
    Theorem other =
        proof_template_instantiate(refutation, wrong && i == 0 ? X : pack(values, count), Y);
    values[4 * i] = v.a;
    values[4 * i + 1] = v.b;
    swaps += record_proof_input_steps() - before;
    proof_export_profile_scope(3);
    Theorem symmetry = transport(g, &v);
    Theorem rewrite = proof_congruence(boolean.And, proof_symm(symmetry), proof_refl(neg(v.p)));
    ThmBody h = *get_thm(other);
    theory_require(
        h.out == boolean.True && h.f == neg(get_thm(rewrite)->out) && h.x == X && h.y == Y,
        "swapped refutation mismatch");
    other = proof_trans(other, proof_diagonal_congruence(boolean.Not, rewrite));
    Theorem p = forced(g, v.p, other), q = forced(g, v.q, refutation);
    Theorem reverse = bool_implication_transitive(q, eq_symmetry(v.b, v.t));
    Theorem equal = bool_implication_transitive(bool_implications_conjoin(p, reverse),
                                                eq_transitivity(v.a, v.t, v.b));
    refutation = theory_scratch_return(mark, contradiction(g, eq_value(v.a, v.b), equal));
  }
  proof_export_profile_scope(saved);
  printf("groups=%zu branch_calls=%" PRIu64 " swap_calls=%" PRIu64 " discharge_calls=%" PRIu64
         " peak_slots=%zu\n",
         n, built - start, swaps, record_proof_input_steps() - built, theory_scratch_peak());
  return refutation;
}
