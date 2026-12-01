// Exercise the libc result used by uM's LRAT reader, without any SMT input.
#define _GNU_SOURCE
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>

// The optional observer references this uM diagnostic accessor.
uint64_t get_thm_limit(void) { return 0; }

int main(int argc, char** argv) {
  int short_line = argc == 2 && strcmp(argv[1], "short") == 0;
  FILE* input = tmpfile();
  if (input == NULL) return 2;
  char chunk[4096];
  memset(chunk, 'x', sizeof(chunk));
  size_t blocks = short_line ? 1 : 4096;
  for (size_t i = 0; i < blocks; ++i) {
    if (fwrite(chunk, 1, sizeof(chunk), input) != sizeof(chunk)) return 3;
  }
  if (fputc('\n', input) == EOF || fseek(input, 0, SEEK_SET) != 0) return 4;
  void* retained = short_line ? NULL : malloc(48 * 1024 * 1024);
  if (!short_line && retained == NULL) return 5;
  char* line = NULL;
  size_t capacity = 0;
  errno = 0;
  ssize_t result = getline(&line, &capacity, input);
  if (short_line) {
    if (result != 4097) return 6;
    errno = 0;
    result = getline(&line, &capacity, input);
  }
  int saved_errno = errno;
  struct rlimit limit;
  if (getrlimit(RLIMIT_AS, &limit) != 0) return 7;
  printf(
      "{\"result\":%zd,\"errno\":%d,\"feof\":%d,\"ferror\":%d,"
      "\"capacity\":%zu,\"address_bytes\":%llu}\n",
      result, saved_errno, feof(input), ferror(input), capacity,
      (unsigned long long)limit.rlim_cur);
  free(line);
  free(retained);
  fclose(input);
  return 0;
}
