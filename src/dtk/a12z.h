#import <objc/objc.h>
enum { A12Z_TEXTURES = 118 };  // how many textures a shader can have, from the release notes
IMP a12z_put(Class c, SEL s, IMP new); // another implementation for a method, gives the old one
void a12z_tile(Class device);
NSString *a12z_lacks(id variant); // the message for a shader that the A12Z cannot run
