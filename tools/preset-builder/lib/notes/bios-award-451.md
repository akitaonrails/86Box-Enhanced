# Award Modular BIOS 4.5x

See `recipes/notes/freedos.md` ("BIOS" section) for the walkthrough on `vli486sv2g` (4.51G).
Scripted as `lib/bios.award_setup`.

- Uses IDE HDD AUTO DETECTION. On each drive's prompt, type Y or N, then Enter.
- Sets Boot Sequence to A,C and Boot Up NumLock Status to Off.
- Keys: keypad arrows and PgUp/PgDn. The grey E0 keys are ignored.
- The highlight is attribute 0x4F.

## ABIT CPU SOFT MENU (BX6, BP6)

ABIT boards set the CPU in setup, not with jumpers. A fresh CMOS has "CPU Operating Speed :
233(66)", and every boot stops at "CPU is unworkable or has been changed. Please recheck - CPU
SOFT MENU / Press F1 to continue, DEL to enter SETUP". The script opens "!! CPU SOFT MENU II !!"
and steps the speed (PgDn) to the preset's MHz(bus), e.g. 300(66), from 86Box's multiplier
table (`machine.cpu_bus`).

## Award Medallion 6.0 and 6.00PG with a menu bar

"AwardBIOS Setup Utility" with Main / Advanced / Power / Boot / Exit and [value] fields (ASUS
CUV4X-LS, ME99): the generic menu setup sets the floppy types (keypad +) and saves with F10, Y.
The Award 4.60PGA (FIC VA-503+) names the boot order "Boot Sequence(LS120/ZIP100)".

## Save prompt timing

"SAVE to CMOS and EXIT (Y/N)?" can come up after a key sent blind, and miss a key sent right
away. The script waits for the prompt, presses Y until it is echoed (lower case "y" on the FIC
boards), then Enter until the prompt is gone.

The FIC VA-502 with a ViRGE hangs on the warm reboot after the save (no new frames, the BIOS
tick count stays 0), and on a hard reset in the same process. A new 86Box process boots the
saved CMOS normally, so `bios_nvr.py` checks launches, not resets.
