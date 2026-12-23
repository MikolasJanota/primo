// Mirek's two-case argument. See docs/leads/alethe-certificate-coverage.md.
// This fixture consumes a normal typed challenge and writes a sliced proof.
#include <inttypes.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "axioms.h"
#include "prover/core/cache.h"
#include "prover/core/load-axioms.h"
#include "prover/core/recipes.h"
#include "prover/core/record.h"
#include "prover/core/setup.h"
#include "prover/core/theory.h"
#include "prover/logic/bool.h"
#include "prover/logic/boolean-prover.h"
#include "prover/logic/eq.h"
#include "sat/clauses.h"
#include "symbols.h"
#include "theorem-dump.h"

static Symbol neg(Symbol a) { return unary(boolean.Not, a); }
static Symbol both(Symbol a, Symbol b) { return term(boolean.And, a, b); }
static Symbol either(Symbol a, Symbol b) { return term(boolean.Or, a, b); }
static Symbol implies(Symbol a, Symbol b) { return term(boolean.Impl, a, b); }

// Remove only assertion wrappers and align connective definitions. Stop at
// equality atoms. Every rewrite uses the actual challenge definition.
static Theorem align(const SatClauses* s, Symbol id, unsigned depth) {
  theory_require(depth < 20 && id <= s->last_symbol && s->definitions[id] != UINT64_MAX,
                 "fixture node");
  Theorem d = s->definitions[id];
  ThmBody h = *get_thm(d);
  if (h.f == equality_axioms.Eq) return proof_refl(id);
  theory_require(h.f == X || h.f == boolean.Impl || h.f == boolean.Or || h.f == boolean.And ||
                     h.f == boolean.Not,
                 "fixture operator");
  Theorem l = align(s, h.x, depth + 1);
  Theorem r = h.x == h.y ? l : align(s, h.y, depth + 1);
  return proof_trans(proof_equation(d), proof_congruence(h.f, l, r));
}

static Theorem apply(Theorem chain, Theorem fact) {
  ThmBody h = *get_thm(chain);
  ThmBody op = *get_thm(theory_node(h.f).definition);
  return bool_apply_implication(proof_as_application(chain, boolean.Impl, op.x, op.y), fact);
}

// The two scratch results outlive the retained lemma handle.
static void instantiate_pair(Symbol statement, size_t count, const Symbol* atoms,
                             const Symbol* swapped, bool wrong, Theorem* first, Theorem* second) {
  BooleanLemma* lemma = NULL;
  uint64_t start = record_proof_input_steps();
  theory_require(boolean_lemma_acquire(statement, count, atoms, BOOLEAN_DEFAULT_BUDGET, &lemma) ==
                     BOOLEAN_PROVED,
                 "restricted theorem");
  uint64_t built = record_proof_input_steps();
  *first = boolean_lemma_apply(lemma, count, atoms);
  uint64_t used = record_proof_input_steps();
  *second = boolean_lemma_apply(lemma, count, wrong ? atoms : swapped);
  uint64_t reused = record_proof_input_steps();
  boolean_lemma_release(lemma);
  printf("derive=%" PRIu64 " first=%" PRIu64 " swapped=%" PRIu64 "\n", built - start, used - built,
         reused - used);
}

static Theorem refute(Symbol p, Symbol q, bool wrong) {
  Symbol np = neg(p), nq = neg(q);
  Symbol f = both(either(p, q), both(np, nq)), g = both(either(q, p), both(nq, np));
  Symbol b = implies(p, q), c = implies(q, p);
  // Make the first negative literal opaque: the restricted proof must
  // work without using it. Dropping the breaker then admits p=true,q=false.
  Symbol atoms[] = {p, q, np}, swapped[] = {q, p, nq};
  Theorem first, second;
  instantiate_pair(implies(b, neg(f)), 3, atoms, swapped, wrong, &first, &second);

  // Prove symmetry structurally, then transport the swapped theorem.
  Symbol negatives[] = {nq, np};
  Theorem left = bool_or_commutative(q, p);
  Theorem right = boolean_equation(both(nq, np), both(np, nq), 2, negatives);
  Theorem symmetry = proof_congruence(boolean.And, left, right);
  theory_require(get_thm(symmetry)->out == g && get_thm(symmetry)->f == f, "swap symmetry");
  Theorem rewrite = proof_diagonal_congruence(boolean.Not, symmetry);
  second = proof_trans(second, proof_congruence(boolean.Impl, proof_refl(c), rewrite));

  // The final case split cannot inspect F or the two guards.
  Symbol cover = either(b, c), goal = neg(f), opaque[] = {f, b, c};
  Theorem coverage = boolean_tautology(cover, 2, atoms);
  Symbol rule = implies(cover, implies(implies(b, goal), implies(implies(c, goal), goal)));
  Theorem split = boolean_tautology(rule, 3, opaque);
  Theorem result = apply(apply(apply(split, coverage), first), second);
  // Guard against a vacuous experiment. Without B this abstract branch
  // has a model, even though the concrete formula has none.
  Theorem unused = 0;
  theory_require(
      boolean_prove(neg(f), 3, atoms, BOOLEAN_DEFAULT_BUDGET, &unused) == BOOLEAN_NOT_TAUTOLOGY,
      "breaker must be needed for the abstract branch");
  return result;
}

// Two-value case in docs/leads/alethe-certificate-coverage.md.
// p = (a=t), q = (b=t). Prove the exclusion q=false impossible
// using just the domain and p=>q. Reuse that lemma for p=false.
static Theorem exclusion(const SatClauses* s, Symbol p, Symbol q, bool wrong) {
  theory_require(p <= s->last_symbol && q <= s->last_symbol && s->definitions[p] != UINT64_MAX &&
                     s->definitions[q] != UINT64_MAX,
                 "choice atoms");
  ThmBody l = *get_thm(s->definitions[p]), r = *get_thm(s->definitions[q]);
  theory_require(l.f == equality_axioms.Eq && r.f == l.f && l.y == r.y && l.x != r.x,
                 "two distinct value symbols");
  Symbol a = l.x, b = r.x, t = l.y;
  Symbol pq = implies(p, q), qp = implies(q, p);
  Symbol domain = either(p, q), restrictions = both(pq, qp);
  Symbol d = eq_value(a, b), reverse = eq_value(t, b);
  Symbol f = both(both(domain, restrictions), neg(d));
  Symbol branch = implies(both(domain, pq), q);
  Symbol args[] = {p, q}, swapped[] = {q, p};
  Theorem first, second;
  instantiate_pair(branch, 2, args, swapped, wrong, &first, &second);

  // The two implications are opaque to the final propositional proof.
  // Requiring both orientations prevents it from bypassing the instances.
  Theorem flip = proof_equation(eq_symmetry(b, t));
  Theorem trans = proof_equation(eq_transitivity(a, t, b));
  Symbol atoms[] = {p, q, pq, qp, reverse, d};
  Symbol other = implies(both(either(q, p), qp), p);
  Symbol split = implies(
      branch,
      implies(other, implies(implies(q, reverse), implies(implies(both(p, reverse), d), neg(f)))));
  Theorem result = boolean_tautology(split, 6, atoms);
  result = apply(result, first);
  result = apply(result, second);
  result = apply(result, flip);
  return apply(result, trans);
}

#include "nested.h"

int main(int argc, char** argv) {
  bool finite = argc >= 4 && !strcmp(argv[3], "--exclusion");
  bool chain = argc >= 4 && !strcmp(argv[3], "--nested");
  int next = finite || chain ? 4 : 3;
  bool wrong = argc == next + 1 && !strcmp(argv[next], "--wrong-swap");
  if (argc != next && !wrong) return 2;
  SatClauses s;
  if (!sat_clauses_load(argv[1], &s)) return 1;
  prover_load_axioms(&s.metadata, AXIOMS_EQUALITY);
  FILE* out = tmpfile();
  if (!out) return 1;
  theory_require(record_proof_begin(out), "record");
  axioms_prove_equality_metadata();
  proof_cache_begin(4096);
  proof_recipes_begin_standard(256, true);
  theory_require(s.count == (chain ? 1u : finite ? 3u : 2u), "assertion count");
  Theorem aligned = align(&s, s.cnf, 0);
  Theorem answer;
  if (chain) {
    answer = nested(&s, get_thm(aligned)->f, wrong);
  } else {
    ThmBody disjunction = *get_thm(s.definitions[s.clauses[0]]);
    theory_require(disjunction.f == boolean.Or, "first assertion");
    answer = finite ? exclusion(&s, disjunction.x, disjunction.y, wrong)
                    : refute(disjunction.x, disjunction.y, wrong);
  }
  Theorem original =
      proof_trans(answer, proof_symm(proof_diagonal_congruence(boolean.Not, aligned)));
  Symbol challenge;
  theory_require(theorem_metadata_symbol(&s.metadata, "challenge", &challenge), "challenge");
  // The sliced exporter follows the last recorded kernel step.
  Theorem conclusion = proof_as_application(original, boolean.Not, s.cnf, s.cnf);
  Theorem id = proof_refl(s.cnf), result = theory_scratch_reserve(1);
  theory_require(rule_substitute2(s.definitions[challenge], id, id, conclusion, result),
                 "close original challenge");
  ThmBody h = *get_thm(result);
  theory_require(h.out == boolean.True && h.f == challenge && h.x == X && h.y == Y,
                 "exact conclusion");
  theory_require(record_proof_end() && !fseek(out, 0, SEEK_SET), "finish");
  FILE* dest = fopen(argv[2], "wbx");
  if (!dest) {
    fclose(out);
    return 1;
  }
  char buffer[8192];
  size_t bytes;
  while ((bytes = fread(buffer, 1, sizeof(buffer), out)))
    theory_require(fwrite(buffer, 1, bytes, dest) == bytes, "write proof");
  int failed = ferror(out);
  failed |= fclose(out);
  failed |= fclose(dest);
  theory_require(!failed, "close proof");
  printf("exported=%" PRIu64 "\n", record_proof_steps());
  sat_clauses_free(&s);
  return 0;
}
