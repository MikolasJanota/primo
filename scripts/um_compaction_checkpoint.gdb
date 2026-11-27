set pagination off
set confirm off
set print elements 4
set disable-randomization off
set startup-with-shell on
break sat_lrat_replay
python
import os
import shlex
arguments = [os.environ["UM_PROFILE_CHALLENGE"], os.environ["UM_PROFILE_CERTIFICATE"],
             "-", "--raw", "--cadical", os.environ["PRIMO_SAT_SOLVER"]]
gdb.execute("run " + " ".join(shlex.quote(a) for a in arguments) + " > /dev/null")
if gdb.newest_frame().name() != "sat_lrat_replay":
    raise gdb.GdbError("replay checkpoint not reached")
for command in (
    "p sizeof(Clause)", "p sizeof(ClauseProof)", "p lrat_state.table_used",
    "p lrat_state.proof_payloads", "p lrat_state.peak_proof_payloads",
    "p 'kernel.c'::thm_limit", "p 'prover/core/theory.c'::slot_capacity",
    "p 'prover/core/theory.c'::reserved_count",
    "p 'prover/core/theory.c'::scratch_live", "p sizeof(FreeRun)",
    "p sizeof(FreeLinkPage)", "p 'prover/core/theory.c'::free_link_page_live",
    "p 'prover/core/theory.c'::free_link_page_peak",
    "p 'prover/core/theory.c'::free_link_page_capacity",
):
    print("GDB:", command)
    try:
        gdb.execute(command)
    except gdb.error as error:
        print("Unavailable in this variant:", error)
pid = gdb.selected_inferior().pid
with open("/proc/%d/status" % pid) as status:
    for line in status:
        if line.startswith(("VmSize:", "VmRSS:", "VmPeak:")):
            print(line.strip())
end
quit
