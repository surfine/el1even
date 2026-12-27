/* What the configure script of unfs3 finds on macOS, so that build.sh does not need autoconf. */
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <unistd.h>
#define HAVE_INTTYPES_H 1
#define HAVE_STATVFS 1
#define HAVE_STDINT_H 1
#define HAVE_STRUCT_STAT_ST_GEN 1
#define HAVE_SYS_MOUNT_H 1
#define HAVE_VSYSLOG 1
#define HAVE_XDR_INT 1
#define HAVE_XDR_INT32_T 1
#define HAVE_XDR_U_INT 1
#define HAVE_XDR_U_INT32_T 1
#define HAVE_XDR_U_INT64_T 1
#define PACKAGE_VERSION "0.9.23"
