//! Lay out the memory of a virtual Mac as the Ambrosia firmware does, and write it as an arm64
//! "Linux kernel". Virtualization.framework's VZLinuxBootLoader puts that at the start of RAM.
use ambrosia::block::{BlockDevice, SECTOR};
use ambrosia::boot::{self, Memory};
use ambrosia::{bundle::Bundle, config::Config, files, tree::Machine};
use std::error::Error;
use std::fs::{self, File};
use std::io::Read;
use std::os::unix::fs::FileExt;

const RAM: u64 = 0x7000_0000;
/// The kernel, its drivers and the RAM disk stay below this offset.
const LIMIT: u64 = 512 << 20;
/// The first 2 MiB hold the start code and what it reads.
const HEAD: u64 = 2 << 20;
/// The firmware also uses the last part of RAM.
const TOP: u64 = 64 << 20;
const PAGE: u64 = 0x4000;
/// Offset of the values for the start code, see start.s.
const VALUES: usize = 0x1000;

std::arch::global_asm!(include_str!("start.s"), options(raw));
unsafe extern "C" {
    static start_code: u8;
    static start_code_end: u8;
}

struct Disk(File);

impl BlockDevice for Disk {
    type Error = std::io::Error;
    fn read(&mut self, sector: u64, buf: &mut [u8]) -> Result<(), Self::Error> {
        self.0.read_exact_at(buf, sector * SECTOR as u64)
    }
}

struct Ram {
    low: Vec<u8>,
    top: Vec<u8>,
    end: u64,
    first: u64,
}

impl Memory for Ram {
    fn bytes(&mut self, pa: u64, len: usize) -> Option<&mut [u8]> {
        let stop = pa.checked_add(len as u64)?;
        if pa >= RAM && stop <= RAM + LIMIT {
            self.first = self.first.min(pa);
            return self.low.get_mut((pa - RAM) as usize..(stop - RAM) as usize);
        }
        let at = self.end - TOP;
        if pa >= at && stop <= self.end {
            return self.top.get_mut((pa - at) as usize..(stop - at) as usize);
        }
        None
    }
}

/// A property as it is in a flattened Apple device tree.
fn property(name: &str, value: &[u8]) -> Vec<u8> {
    let mut v = vec![0u8; 32];
    v[..name.len()].copy_from_slice(name.as_bytes());
    v.extend((value.len() as u32).to_le_bytes());
    v.extend(value);
    v
}

fn replace(memory: &mut [u8], from: &[u8], to: &[u8]) -> Option<usize> {
    let at = (0..memory.len()).step_by(4).find(|&i| memory[i..].starts_with(from))?;
    memory[at..at + to.len()].copy_from_slice(to);
    Some(at)
}

fn run() -> Result<(), Box<dyn Error>> {
    let a: Vec<String> = std::env::args().collect();
    let [_, disk, aux, settings, memory, cpus, ecid, out] = &a[..] else {
        return Err("needs: disk nvram settings MiB cpus ecid output".into());
    };
    let size = memory.parse::<u64>()? << 20;
    if size < 4 << 30 {
        return Err("needs at least 4096 MiB".into());
    }
    let mut random = [0u8; 12];
    File::open("/dev/urandom")?.read_exact(&mut random)?;
    let rnd = u32::from_le_bytes(random[..4].try_into()?);
    let mut timer = u64::from_le_bytes(random[4..].try_into()?);
    let machine = Machine {
        ram_base: RAM,
        ram_size: size,
        pcie_window: (0x5000_0000, 0x1ffe_0000),
        cpus: cpus.parse()?,
        timebase_hz: 24_000_000,
        ecid: ecid.parse()?,
        rnd,
        serial: "EL1EVEN00001".into(),
        model: "VM0001".into(),
        region: "US/A".into(),
        soc_name: "Apple M1 (Virtual)".into(),
        platform_name: "vmapple2".into(),
        chip_id: 0xfe00,
        board_id: 0x20,
        display: None,
        display_nodes: vec![],
        avp_rtc: false,
    };
    let mut log = |a: std::fmt::Arguments| eprintln!("{a}");
    let data = fs::read(settings)?;
    let bundle = Bundle::find(&data).ok_or("no settings")?.map_err(|e| format!("{e:?}"))?;
    let config = Config::read(&bundle).map_err(|e| format!("{e:?}"))?;
    let found = files::read_all(&mut Disk(File::open(disk)?), &mut Disk(File::open(aux)?), &mut log)
        .map_err(|e| e.to_string())?;
    // The kernel's address is random. Take one that leaves the head free.
    let (ram, hand, seed) = loop {
        let seed = boot::seed(rnd, timer);
        let mut ram =
            Ram { low: vec![0; LIMIT as usize], top: vec![0; TOP as usize], end: RAM + size, first: u64::MAX };
        let hand = boot::prepare(&machine, &found.files(), &config, &mut ram, RAM + LIMIT, &seed, &mut log)
            .map_err(|e| e.to_string())?;
        if ram.first >= RAM + HEAD {
            break (ram, hand, seed);
        }
        timer = timer.wrapping_add(1);
    };
    let mut low = ram.low;

    // The kernel's part of the bridge, see osfmk/arm64/vz_bridge.c in patches/xnu.patch. Older
    // kernels do not have it. The device tree says where the kernel finds each device.
    let mut magic = 0x4556_4e45_314c_4556u64.to_le_bytes().to_vec();
    magic.extend(0x6567_6469_7242_5a56u64.to_le_bytes());
    let bridge = replace(&mut low, &magic, &magic)
        .ok_or("this virtual Mac has an older kernel. Run this first: bigsur update")?;
    low[bridge + 16] = 1;
    let interrupt = |n: u64| property("interrupts", &n.to_le_bytes());
    let range = |at: u64, size: u64| property("reg", &[at.to_le_bytes(), size.to_le_bytes()].concat());
    for (from, to) in [
        (interrupt(0x31), interrupt(254)),          // graphics
        (interrupt(0x30), interrupt(255)),          // IOSurface mapper
        (interrupt(0x1_0000_0032), interrupt(253)), // AES engine
        (property("compatible", b"qemu,pvpanic-mmio\0"), property("compatible", b"no-device,pvpanic\0")),
        // PCI configuration space, so that the kernel can change what drivers read there.
        (range(0x3000_0000, 0x1000_0000), range(0x2100_0000, 0x90_0000)),
    ] {
        replace(&mut low, &from, &to).ok_or("the device tree is not the expected one")?;
    }

    let written = hand.written.first().ok_or("the firmware wrote nothing")?;
    let used = (written.0 + written.1 - RAM).next_multiple_of(PAGE) as usize;
    let skip = ram.top.iter().position(|&b| b != 0).unwrap_or(0) & !(PAGE as usize - 1);
    let top = &ram.top[skip..];
    low.truncate(used);
    low.extend_from_slice(top);
    // SAFETY: both symbols are in start.s, in this order, with only code between them.
    let code = unsafe {
        let from = &raw const start_code;
        std::slice::from_raw_parts(from, (&raw const start_code_end).offset_from(from) as usize)
    };
    assert!(code.len() <= VALUES);
    low[..code.len()].copy_from_slice(code);
    let len = low.len() as u64;
    low[16..24].copy_from_slice(&len.to_le_bytes());
    let mut values = vec![
        hand.entry,
        hand.boot_args,
        RAM + used as u64,
        RAM + size - TOP + skip as u64,
        top.len() as u64,
    ];
    values.extend(boot::pac_keys(&seed));
    values.extend([0, RAM + bridge as u64]); // the last one is for main.m
    for (i, v) in values.iter().enumerate() {
        low[VALUES + i * 8..][..8].copy_from_slice(&v.to_le_bytes());
    }
    fs::write(out, &low)?;
    Ok(())
}

fn main() {
    if let Err(e) = run() {
        eprintln!("{e}");
        std::process::exit(1);
    }
}
