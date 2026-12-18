# The 52nd distinct threshold is the first one excluded by the default cutoff.
set(input "${CMAKE_CURRENT_BINARY_DIR}/lia_bound_lemmas_cli.smt2")
file(WRITE "${input}" "(set-logic QF_LIA)\n(declare-const x Int)\n")
foreach(k RANGE 1 52)
  file(APPEND "${input}" "(assert (<= x ${k}))\n")
endforeach()
file(APPEND "${input}" "(check-sat)\n")

function(check_links expected)
  execute_process(
    COMMAND "${PRIMO_EXECUTABLE}" --quiet --stats --preprocessing-mode=off
      --lia-branching=hybrid ${ARGN} "${input}"
    RESULT_VARIABLE status OUTPUT_VARIABLE answer ERROR_VARIABLE stats)
  # Zero counters are omitted from the statistics stream.
  set(links 0)
  if(stats MATCHES ":lia\\.branching\\.initial-bound-lemmas ([0-9]+)")
    set(links "${CMAKE_MATCH_1}")
  endif()
  if(NOT status EQUAL 0 OR NOT answer MATCHES "^sat\n" OR NOT links EQUAL expected)
    message(FATAL_ERROR "${ARGN} expected ${expected} links, got ${links}\n${answer}\n${stats}")
  endif()
endfunction()

check_links(0)
check_links(0 --lia-bound-lemma-cutoff=0)
check_links(0 --lia-bound-lemma-cutoff=1)
check_links(50 --lia-bound-lemmas)
check_links(51 --lia-bound-lemmas --lia-bound-lemma-cutoff=0)
check_links(1 --lia-bound-lemmas --lia-bound-lemma-cutoff=1)
file(REMOVE "${input}")
