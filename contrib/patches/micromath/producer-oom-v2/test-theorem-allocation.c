/* Run under a 32 MiB address limit. The large write requests over 64 MiB. */
#include <assert.h>

#include "kernel.h"

static const Theorem large_slot = 2 * 1024 * 1024;
static unsigned failures;

static void observe(Theorem current, Theorem requested) {
  assert(current == get_thm_limit());
  assert(requested == large_slot + 1);
  ++failures;
}

int main(void) {
  assert(init());
  Theorem initial = get_thm_limit();
  assert(rule_refl(1, 5));
  set_thm_allocation_handler(observe);
  assert(!rule_refl(1, large_slot));
  assert(failures == 1 && get_thm_limit() == initial && get_thm(5)->out == 1);
  assert(!rule_substitute1(5, 5, 5, 5, large_slot));
  assert(failures == 1);
  assert(rule_refl(1, initial));
  assert(failures == 1 && get_thm_limit() > initial);
  set_thm_allocation_handler(NULL);
  assert(!rule_refl(1, large_slot));
  assert(failures == 1 && get_thm(initial)->out == 1);
}
