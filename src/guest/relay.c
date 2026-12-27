// Runs in the virtual Mac on Virtualization.framework, for the shared folder. mount_nfs speaks TCP, and the program
// at the other end is behind a socket of the virtual machine, see share_folder in src/vz/main.m. This one connects the two.
#include <netinet/in.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <sys/vsock.h>
#include <unistd.h>

#define PORT 2049       // in the socket of the virtual machine
#define LOCAL 12049     // in guest/share.sh too

static int host(void) {
    struct sockaddr_vm a = {.svm_len = sizeof a, .svm_family = AF_VSOCK, .svm_port = PORT, .svm_cid = VMADDR_CID_HOST};
    int s = socket(AF_VSOCK, SOCK_STREAM, 0);
    if (s >= 0 && connect(s, (struct sockaddr *)&a, sizeof a)) { close(s); return -1; }
    return s;
}

static void *carry(void *socket) {
    static const int size = 1 << 15;     // macOS 11 can stop for good after one write of more than 64 KB to this socket
    int ends[2] = {(int)(intptr_t)socket, host()};
    char *data = malloc(size);
    struct pollfd p[2] = {{ends[0], POLLIN}, {ends[1], POLLIN}};
    while (data && ends[1] >= 0 && poll(p, 2, -1) > 0)
        for (int i = 0; i < 2; i++) {
            if (!p[i].revents) continue;
            ssize_t n = read(ends[i], data, size);
            if (n <= 0) goto done;
            for (ssize_t at = 0, w; at < n; at += w) if ((w = write(ends[!i], data + at, n - at)) <= 0) goto done;
        }
done:
    free(data);
    close(ends[0]);
    if (ends[1] >= 0) close(ends[1]);
    return NULL;
}

// macOS stops this program before it unmounts the folder, and would then wait for a server that is gone. So unmount it now,
// while the last changes can still go through.
static void *leave(void *signals) {
    int s;
    sigwait(signals, &s);
    system("/sbin/umount /Volumes/Shared");
    exit(0);
}

int main(void) {
    signal(SIGPIPE, SIG_IGN);
    // Without a shared folder nobody answers. launchd does not start the program again then.
    int s = host(), one = 1;
    if (s < 0) return 0;
    close(s);
    struct sockaddr_in a = {.sin_len = sizeof a, .sin_family = AF_INET, .sin_port = htons(LOCAL), .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
    int door = socket(AF_INET, SOCK_STREAM, 0);
    setsockopt(door, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    if (bind(door, (struct sockaddr *)&a, sizeof a) || listen(door, 8)) return 1;
    static sigset_t end;
    pthread_t t;
    sigaddset(&end, SIGTERM);
    pthread_sigmask(SIG_BLOCK, &end, NULL);
    if (pthread_create(&t, NULL, leave, &end)) return 1;
    for (;;) {
        int c = accept(door, NULL, NULL);
        if (c >= 0 && pthread_create(&t, NULL, carry, (void *)(intptr_t)c)) close(c);
        else if (c >= 0) pthread_detach(t);
    }
}
