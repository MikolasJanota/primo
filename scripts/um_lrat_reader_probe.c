// Observe getline failures without changing uM's parsing or proof rules.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <unistd.h>

extern ssize_t __real_getline(char** line, size_t* capacity, FILE* stream);
extern void* __real_reallocarray(void* pointer, size_t count, size_t size);
extern uint64_t get_thm_limit(void);

static void memory_snapshot(void) {
  int status = open("/proc/self/status", O_RDONLY);
  if (status >= 0) {
    char buffer[4096];
    ssize_t used;
    while ((used = read(status, buffer, sizeof(buffer))) > 0) {
      ssize_t ignored = write(STDERR_FILENO, buffer, (size_t)used);
      (void)ignored;
    }
    close(status);
  }
}

ssize_t __wrap_getline(char** line, size_t* capacity, FILE* stream) {
  ssize_t result = __real_getline(line, capacity, stream);
  if (result < 0) {
    int failure_errno = errno;
    int at_end = feof(stream);
    int error = ferror(stream);
    off_t offset = ftello(stream);
    struct stat status;
    int have_status = fstat(fileno(stream), &status) == 0;
    struct rlimit limit;
    int have_limit = getrlimit(RLIMIT_AS, &limit) == 0;
    fprintf(stderr,
            "UM_GETLINE_END result=%zd errno=%d feof=%d ferror=%d capacity=%zu "
            "offset=%jd file_bytes=%jd kernel_capacity=%" PRIu64 " address_limit=%" PRIu64
            " caller=%p\n",
            result, failure_errno, at_end, error, *capacity, (intmax_t)offset,
            have_status ? (intmax_t)status.st_size : (intmax_t)-1, get_thm_limit(),
            have_limit ? (uint64_t)limit.rlim_cur : UINT64_MAX, __builtin_return_address(0));
    if (!at_end) memory_snapshot();
    errno = failure_errno;
  }
  return result;
}

void* __wrap_reallocarray(void* pointer, size_t count, size_t size) {
  void* result = __real_reallocarray(pointer, count, size);
  if (result == NULL && count != 0 && size != 0) {
    int failure_errno = errno;
    fprintf(stderr, "UM_ALLOC_FAILURE count=%zu size=%zu errno=%d caller=%p\n", count, size,
            failure_errno, __builtin_return_address(0));
    memory_snapshot();
    errno = failure_errno;
  }
  return result;
}
