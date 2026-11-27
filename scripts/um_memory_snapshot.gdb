set pagination off
set confirm off
set print elements 4
set print repeats 4
set disable-randomization off
set startup-with-shell on
break prover/core/theory.c:115
python
import os
import shlex
arguments = [os.environ["UM_PROFILE_CHALLENGE"], os.environ["UM_PROFILE_CERTIFICATE"],
             "-", "--raw", "--cadical", os.environ["PRIMO_SAT_SOLVER"]]
gdb.execute("run " + " ".join(shlex.quote(a) for a in arguments) + " > /dev/null")
commands = [
    "bt 14",
    "p 'kernel.c'::thm_limit",
    "p sizeof(ThmBody)",
    "p sizeof(TheoryNode)",
]
for name in ("slot_capacity", "slot_extent", "reserved_count", "scratch_live", "scratch_peak",
             "live_peak", "node_definitions", "symbol_count", "capacity",
             "definition_capacity", "definition_count"):
    commands.append("p 'prover/core/theory.c'::" + name)
commands.append("p sizeof(*'prover/core/theory.c'::free_runs)")
for command in commands:
    print("GDB:", command)
    try:
        gdb.execute(command)
    except gdb.error as error:
        print("Unavailable:", error)
frame = gdb.newest_frame()
while frame is not None and frame.name() != "main":
    frame = frame.older()
if frame is not None:
    frame.select()
    for command in ("p metadata", "p certificate.count"):
        print("GDB:", command)
        try:
            gdb.execute(command)
        except gdb.error as error:
            print("Unavailable:", error)
end
quit
