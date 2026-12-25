# BIOSes that draw their text in graphics modes

Intel's own boards with Phoenix 4.0 Release 6 (AL440LX, SE440BX-2, the HP Pavilion 8500,
Gateway G6), the Sony VAIO PCV-90 and the Packard Bell Multimedia show POST, and often setup
itself, in a VGA graphics mode (GR6 bit 0 set, BIOS mode 21h): the automation socket's `text`
command answers "not a text mode". The Award 6.00PG on the IBM Aptiva draws its POST over the
Energy Star logo the same way.

- `Emu.ocr_text()` screenshots the screen and reads it with Tesseract (`--psm 6`). Rough but
  good enough for prompts: "NURAM Checksun Error", "Press <F1> for Setup". `IN_SETUP` and
  `SETUP_KEY` in lib/bios.py allow for its usual misreads ("Iten Specific Help", "fdvanced").
- A setup that can't be read back is saved through its Exit menu: grey left from Main wraps to
  Exit, whose first item is "Exit Saving Changes"; Enter, then Enter on [Yes]. OCR confirms each
  step ("Exit Discarding Changes" in the menu, "Save configuration changes and exit now?"). The
  defaults that the bad checksum loaded detect the IDE disk and CD-ROM and boot A: first, which
  is all a blank disk needs. Function keys are no good blind: F10 is "Previous Values" on the
  Sony PCV-90 and F9 is unbound on the Packard Bell (Enter then opens the date editor).
  `tools/bios_nvr.py` then checks two boots by OCR.
- Several boards (Compaq Presario 4500 and K6-2, Gateway P5-90, Sony VAIO PCV-R, IBM Aptiva)
  boot on their defaults without stopping once 86Box has written a first CMOS file; nothing is
  set for them.

## Keys that differ

- Phoenix 4.0 R6: "Press <F1> to resume, <F2> to Setup", or the reverse on the HP ("<F1> to
  Setup, <F2> to Resume"); the setup key is taken from the prompt line, last line first.
- AMIBIOS 8 (Virtual PC 2007): "Press DEL to run Setup" at the top, then "Press F1 to Run
  SETUP" at the bottom where it actually stops: F1. Save is F10 and an [Ok] button.
- A Phoenix POST that is reset during the boot after a save reports "0280: Previous boot
  incomplete"; the check waits for that boot to reach the disk before resetting.
