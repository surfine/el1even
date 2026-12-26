// Only in a build with -DTEST: play the steps in the variable VZ_TEST, without taking the keyboard, the pointer
// or the screen from the person at the Mac. Steps are separated by commas, x and y go from 0 to 1:
//   seconds:move:x:y   seconds:click:x:y   seconds:keys:text   seconds:picture:file   seconds:pointer   seconds:quit
#import <objc/runtime.h>
#import <CoreImage/CoreImage.h>

static NSEvent *mouse(NSView *view, NSArray<NSString *> *a, NSEventType type, int clicks) {
    NSPoint at = NSMakePoint(a[2].doubleValue * view.bounds.size.width, (1 - a[3].doubleValue) * view.bounds.size.height);
    return [NSEvent mouseEventWithType:type location:[view convertPoint:at toView:nil] modifierFlags:0 timestamp:NSProcessInfo.processInfo.systemUptime
        windowNumber:view.window.windowNumber context:nil eventNumber:0 clickCount:clicks pressure:type == NSEventTypeLeftMouseDown];
}
static void play(NSArray<NSString *> *a, CALayer *picture, NSView *view) {
    NSString *what = a[1];
    if ([what isEqual:@"quit"]) exit(0);
    if ([what isEqual:@"pointer"]) {
        NSCursor *c = [view valueForKey:@"pointer"];
        fprintf(stderr, "pointer %gx%g at %g,%g hidden %d\n", c.image.size.width, c.image.size.height, c.hotSpot.x, c.hotSpot.y, [[view valueForKey:@"pointerHidden"] boolValue]);
    } else if ([what isEqual:@"picture"]) {
        id s = picture.contents;
        if (s) [[CIContext context] writePNGRepresentationOfImage:[CIImage imageWithIOSurface:(__bridge IOSurfaceRef)s] toURL:[NSURL fileURLWithPath:a[2]]
            format:kCIFormatRGBA8 colorSpace:CGColorSpaceCreateWithName(kCGColorSpaceSRGB) options:@{} error:nil];
    } else if ([what isEqual:@"keys"]) {
        for (NSUInteger i = 0; i < a[2].length; i++) {
            static const char codes[] = "asdfhgzxcv?bqweryt123465=97-80]ou[ip?lj'k;?,/nm.? ";   // the index is the key code; \ is Return
            const char *at = strchr(codes, [a[2] characterAtIndex:i]);
            for (int down = 1; down >= 0; down--) {
                CGEventRef e = CGEventCreateKeyboardEvent(NULL, at ? at - codes : 36, down);
                NSEvent *n = [NSEvent eventWithCGEvent:e];
                if (down) [view keyDown:n]; else [view keyUp:n];
                CFRelease(e);
                usleep(15000);
            }
        }
    } else {
        [view setNeedsLayout:YES]; [view layoutSubtreeIfNeeded];
        [view mouseMoved:mouse(view, a, NSEventTypeMouseMoved, 0)];
        if ([what isEqual:@"click"]) dispatch_after(dispatch_time(0, 60 * NSEC_PER_MSEC), dispatch_get_main_queue(), ^{
            [view mouseDown:mouse(view, a, NSEventTypeLeftMouseDown, 1)];
            dispatch_after(dispatch_time(0, 80 * NSEC_PER_MSEC), dispatch_get_main_queue(), ^{ [view mouseUp:mouse(view, a, NSEventTypeLeftMouseUp, 1)]; });
        });
    }
}

// The view passes events on only in a key window.
static BOOL yes(id self, SEL s) { return YES; }
static BOOL test(CALayer *picture, NSWindow *window, NSView *view) {
    if (!getenv("VZ_TEST")) return NO;
    class_replaceMethod(NSWindow.class, @selector(isKeyWindow), (IMP)yes, "c@:");
    NSApp.activationPolicy = NSApplicationActivationPolicyAccessory;
    [window orderBack:nil];
    for (NSString *step in [@(getenv("VZ_TEST")) componentsSeparatedByString:@","]) {
        NSArray<NSString *> *a = [step componentsSeparatedByString:@":"];
        dispatch_after(dispatch_time(0, a[0].doubleValue * NSEC_PER_SEC), dispatch_get_main_queue(), ^{ play(a, picture, view); });
    }
    return YES;
}
