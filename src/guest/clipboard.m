// Runs in the virtual Mac, for the user who is logged in: shares copied text with this Mac.
#import "../clipboard.h"
#import <sys/ioctl.h>
#import <termios.h>

// QEMU gives the port this name. Virtualization.framework gives macOS 11 a port without a name, see src/vz/main.m.
static const char *const devices[] = {"/dev/cu.com.redhat.spice.0", "/dev/cu.virtio"};

// launchd starts the program again.
static void broken(void) { exit(1); }
static void confused(void) { exit(1); }
static void connected(void) {}

int main(void) { @autoreleasepool {
    const char *device = devices[access(devices[0], F_OK) != 0];
    // Without a port, the clipboard is not shared. launchd does not start the program again then.
    if (access(device, F_OK)) return 0;
    int port = open(device, O_RDWR | O_NOCTTY);
    struct termios t;
    if (port < 0 || ioctl(port, TIOCEXCL) || tcgetattr(port, &t)) return 1;
    cfmakeraw(&t);
    t.c_cc[VMIN] = 1; t.c_cc[VTIME] = 0;
    if (tcsetattr(port, TCSANOW, &t)) return 1;
    share_clipboard(port, port);
    [NSRunLoop.mainRunLoop run];
} return 0; }
