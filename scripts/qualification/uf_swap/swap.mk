# Include after the v58 Makefile in a private build directory.
swap: $(COMMON) build/sat/clauses.o build/proof-stream.o build/prover/core/export.o build/prover/core/record.o swap.c
	$(CC) $(CPPFLAGS) $(CFLAGS) $(LDFLAGS) $(RECORD_FLAGS) $^ -o $@
