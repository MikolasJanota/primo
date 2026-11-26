// Observe failed allocations without changing uM's kernel or proof rules.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/resource.h>
#include <unistd.h>

extern void* __real_reallocarray(void* pointer, size_t count, size_t size);
extern uint64_t get_thm_limit(void);

void* __wrap_reallocarray(void* pointer, size_t count, size_t size) {
  void* result = __real_reallocarray(pointer, count, size);
  if (result == NULL && count != 0 && size != 0) {
    int failure_errno = errno;
    struct rlimit limit;
    int have_limit = getrlimit(RLIMIT_AS, &limit) == 0;
    fprintf(stderr,
            "UM_ALLOC_FAILURE count=%zu size=%zu errno=%d caller=%p "
            "kernel_capacity=%" PRIu64 " address_limit=%" PRIu64 "\n",
            count, size, failure_errno, __builtin_return_address(0), get_thm_limit(),
            have_limit ? (uint64_t)limit.rlim_cur : UINT64_MAX);
    int fd = open("/proc/self/status", O_RDONLY);
    if (fd >= 0) {
      char buffer[4096];
      ssize_t used;
      while ((used = read(fd, buffer, sizeof(buffer))) > 0) {
        // Diagnostic output is best effort; the original allocation still fails.
        ssize_t ignored = write(STDERR_FILENO, buffer, (size_t)used);
        (void)ignored;
      }
      close(fd);
    }
    errno = failure_errno;
  }
  return result;
}
