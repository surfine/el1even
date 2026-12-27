// Shares copied text with the other side of a virtual Mac. Both sides use this file: src/guest/clipboard.m in the
// virtual Mac, and src/vz/main.m on this Mac. With QEMU, QEMU is the other side.
//
// It speaks the protocol of the SPICE agent. The layout of the messages is in spice/vd_agent.h of spice-protocol.
//
// The file that includes this one defines three functions:
//   broken()     the port does not work any more. It must not return
//   confused()   the data makes no sense, for example because a program at the other end stopped in the middle
//   connected()  the program at the other end has started
#import <AppKit/AppKit.h>

static void broken(void) __attribute__((noreturn));
static void confused(void);
static void connected(void);

#define LIMIT (16 << 20)

enum { CLIPBOARD = 4, CAPABILITIES = 6, GRAB = 7, REQUEST = 8 };
enum { NOTHING, TEXT };
enum { BY_DEMAND = 1 << 5, SELECTION = 1 << 6 };

typedef struct __attribute__((packed)) { uint32_t port, size; } Chunk;
typedef struct __attribute__((packed)) { uint32_t protocol, type; uint64_t opaque; uint32_t size; } Message;

static int from_other, to_other;     // the two directions of the port
static dispatch_queue_t sender;       // the other side may be slow to read, so do not wait for it on the main thread
static size_t extra;        // if both sides know selections, each message starts with one: 4 bytes, 0 for the clipboard
static NSInteger seen;      // the last state of the clipboard that the other side knows

static void put(const void *data, size_t size) {
    for (ssize_t n; size; data = (const char *)data + n, size -= n)
        if ((n = write(to_other, data, size)) <= 0) broken();
}
static void send_message(uint32_t type, const void *data, size_t size) {
    Message m = {.protocol = 1, .type = type, .size = (uint32_t)size};
    NSMutableData *all = [NSMutableData dataWithBytes:&m length:sizeof m];
    [all appendBytes:data length:size];
    dispatch_async(sender, ^{
        for (size_t at = 0; at < all.length; at += 1024) {
            Chunk c = {1, (uint32_t)MIN(1024, all.length - at)};
            put(&c, sizeof c);
            put((const char *)all.bytes + at, c.size);
        }
    });
}
static void announce(uint32_t ask) { send_message(CAPABILITIES, (uint32_t[]){ask, BY_DEMAND | SELECTION}, 8); }
static void send_clipboard(uint32_t type, NSData *data) {
    NSMutableData *all = [NSMutableData dataWithLength:extra];
    [all appendData:data];
    send_message(type, all.bytes, all.length);
}
static void offer(void) {
    uint32_t type = TEXT;
    if ([NSPasteboard.generalPasteboard availableTypeFromArray:@[NSPasteboardTypeString]]) send_clipboard(GRAB, [NSData dataWithBytes:&type length:4]);
}

static void receive(uint32_t type, NSData *data) {
    NSPasteboard *board = NSPasteboard.generalPasteboard;
    uint32_t first = NOTHING;
    if (type == CAPABILITIES && data.length >= 8) {
        [data getBytes:&first range:NSMakeRange(4, 4)];
        extra = first & SELECTION ? 4 : 0;
        [data getBytes:&first length:4];
        if (first) { announce(0); connected(); }
        return;
    }
    if (data.length < extra) return;
    if (extra) {
        [data getBytes:&first length:1];
        if (first) return;      // not the clipboard, but one of the others that X11 has
        data = [data subdataWithRange:NSMakeRange(extra, data.length - extra)];
    }
    if (data.length >= 4) [data getBytes:&first length:4];
    if (type == GRAB)
        for (NSUInteger at = 0; at + 4 <= data.length; at += 4) {
            [data getBytes:&first range:NSMakeRange(at, 4)];
            if (first == TEXT) { send_clipboard(REQUEST, [NSData dataWithBytes:&first length:4]); break; }
        }
    if (type == REQUEST) {
        NSString *text = first == TEXT ? [board stringForType:NSPasteboardTypeString] : nil;
        first = text ? TEXT : NOTHING;
        NSMutableData *answer = [NSMutableData dataWithBytes:&first length:4];
        if (text) [answer appendData:[text dataUsingEncoding:NSUTF8StringEncoding]];
        send_clipboard(CLIPBOARD, answer);
    }
    if (type == CLIPBOARD && first == TEXT) {
        NSString *text = [[NSString alloc] initWithData:[data subdataWithRange:NSMakeRange(4, data.length - 4)] encoding:NSUTF8StringEncoding];
        if (!text) return;
        [board clearContents];
        [board setString:text forType:NSPasteboardTypeString];
        seen = board.changeCount;
    }
}

static void get(void *data, size_t size) {
    for (ssize_t n; size; data = (char *)data + n, size -= n)
        if ((n = read(from_other, data, size)) <= 0) broken();
}
static void listen_forever(void) {
    NSMutableData *all = [NSMutableData data];
    for (;;) @autoreleasepool {
        Chunk c;
        get(&c, sizeof c);
        if (c.size > LIMIT || (c.port != 1 && c.port != 2)) { confused(); all.length = 0; continue; }
        NSMutableData *part = [NSMutableData dataWithLength:c.size];
        get(part.mutableBytes, c.size);
        [all appendData:part];
        Message m;
        while (all.length >= sizeof m) {
            [all getBytes:&m length:sizeof m];
            if (m.size > LIMIT || m.protocol != 1) { confused(); all.length = 0; break; }
            if (all.length < sizeof m + m.size) break;
            NSData *data = [all subdataWithRange:NSMakeRange(sizeof m, m.size)];
            [all replaceBytesInRange:NSMakeRange(0, sizeof m + m.size) withBytes:NULL length:0];
            uint32_t type = m.type;
            dispatch_async(dispatch_get_main_queue(), ^{ receive(type, data); });
        }
    }
}

// Needs a run loop on the main thread.
static void share_clipboard(int in, int out) {
    from_other = in; to_other = out;
    sender = dispatch_queue_create("clipboard", 0);
    NSPasteboard *board = NSPasteboard.generalPasteboard;
    seen = board.changeCount;
    [NSThread detachNewThreadWithBlock:^{ listen_forever(); }];
    announce(1);
    [NSTimer scheduledTimerWithTimeInterval:0.5 repeats:YES block:^(NSTimer *timer) {
        if (board.changeCount == seen) return;
        seen = board.changeCount;
        offer();
    }];
}
