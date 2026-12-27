[Back to EL1EVEN](../README.md)

English | [简体中文](making-of.zh-CN.md)

# Pictures from the making of EL1EVEN

This page keeps the pictures that we took along the way, most of them of things that did not work. All of it happened in the last
week of December 2026.

## 24 December: a desktop, in the end

![Six screens of one day: a white login screen, a black one, one with a wallpaper, one with a black hole in the wallpaper, a Finder window with doubled icons, and a correct desktop](making/first-day.jpg)

By then, Big Sur started. It did not know how to draw. The login screen was white, then black, and then it had its wallpaper. We did not
write down what was wrong in the first two pictures, so we cannot tell you.

We do know the reason for the doubled icons. Big Sur's driver for the virtual graphics chip says that it is one of an Intel Mac. The
part of macOS that draws windows then works as it did on Intel Macs, and reads a picture while it draws into it. A chip from Apple returns
old contents at that moment, so the icons of the last frame shine through. We made the driver give the right answer to one question, and
the icons were fine.

The virtual Mac also stopped twice that day. Big Sur waits only so long for another processor. Our Mac was so busy that the
second time, one of them had to wait for nine seconds. The virtual Mac is more patient now.

![A black window with the words: Guest has not initialized the display (yet)](making/not-yet.jpg)

We saw this window a lot. QEMU shows it until macOS begins to draw. We grew fond of the "(yet)".

## 25 December: penguins

![Three steps: a smooth plastic penguin, the same scene in green and purple, and gentoo penguins with feathers and a chick](making/penguins.jpg)

The film needed a photo library, and we did not want to borrow anybody's photos. An early penguin was a bowling pin with
a beak. We then learned how a real gentoo penguin is built, and gave ours feathers, a white patch over the eye and a chick. The green and purple
picture is a test that shows the program what is penguin and what is grass.

![Three sets as plain shapes, and the same sets in the film](making/sets.jpg)

The other sets started as plain shapes too. In Canyon, an egg stood in for the robot at first, and it did very well.

## 26 December: Apple's own framework

![Three screens: black with a pointer, a desktop with the Keyboard Setup Assistant, and a calculator that shows 12345](making/vz.jpg)

Everybody knew that Virtualization.framework does not start macOS 11. At 13:47 it showed a black screen with a pointer. At 14:04 there
was a desktop, and it asked us to identify our keyboard, which is hard to do without a keyboard. At 14:10 it could count to five.
[How it works](virtualization-framework.md) is on its own page.

## 26 December: April 2020

![Build 20A2261g with the look of Catalina, a folder full of Apple's internal apps, and About This Mac with version 10.16](internal-apps.jpg)

To see how far this goes, we tried a build that Apple made two months before it showed Big Sur to anybody. At first the window
stayed at "(yet)", because our copy had lost an empty folder. With the folder back, it started. The Applications folder is full of tools
from inside Apple, such as Bloodhound, Cauldron and Crash Test Dummy. The rest of that story is in [Glade and Vapor](glade.md).
