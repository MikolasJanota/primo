# Include after the v59 Makefile in a private build directory.
swap: $(COMMON) build/sat/clauses.o build/proof-stream.o build/prover/core/export.o build/prover/core/record.o swap.c nested.h
	$(CC) $(CPPFLAGS) $(CFLAGS) $(LDFLAGS) $(RECORD_FLAGS) $(filter-out %.h,$^) -o $@
