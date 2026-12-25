# IBM PS/2 Micro Channel: Model 50, 70 486, 80

No setup in ROM. A blank CMOS stops POST at 161 (battery; 162 on the 70) and 163 (date and time),
then F1 boots on. The Reference Diskette (manifest id `ps2-reference`) configures the machine;
`lib/bios_ps2.py` drives it by the text of its screens.

- Disks: the Model 50/60 disk is the one patched by 86Box's TC1995 (the original stops at 164
  under emulation). The Model 70/80 disk v1.11 (91F8754) works on both the 70 type 4 and the 80
  type 3.
- It must be writable: with a write-protected copy, the automatic configuration stops at "The
  diskette in the default drive is write protected".
- Boot screens: the IBM logo ("Press Enter to continue"), then pages for each POST error (F8=Fwd,
  then Enter). Old configuration data gets "Press Enter to attempt to restore the configuration":
  Esc runs the automatic configuration instead. "The automatic configuration program is complete"
  (50/60) or "Automatic configuration complete" (70/80): Enter restarts, from the disk again.
- 163 then shows its page and the Main Menu: Set features, Set date and time, Enter (the clock as
  shown), Enter on "have been updated", F3 back to the Main Menu, F3 there: "Press Enter to restart
  the computer".
- A card without its ADF on the disk: "The description file for the adapter in slot 1 was not
  found". The 70/80 disk lacks the EtherNext/MC's `@611F.ADF`; the builder copies it in from the
  50/60 disk (`fatdisk.Floppy12`), which is what "Copy an option diskette" would do.
- The automatic configuration gives the EtherNext/MC the ADF's first choices: I/O 300h, IRQ 3. DOS
  drives it with Crynwr's NE2000.COM at those (NE2.COM only finds Novell's NE/2, ID 7154h).
- Its dialogs' sentences wrap inside box frames: match on the text with the frame characters
  taken out (`flat()`).
- Nothing to boot: a picture of a diskette going into the drive, over the F-key row. The 50 boots a
  disk put in A: then; the 70 and 80 don't, so setup() puts back the recipe's disk before its last
  restart.
- Floppy drives: the PS/2 BIOS takes every drive for a 3.5" one (the Reference Diskette reports a
  5.25" 1.2 MB B: as "1.44MB 3.5"", and DOS then gets "General failure reading drive B"). The
  presets have two 3.5" 1.44 MB drives.
- The hard disk is ESDI (`machine.disk_bus`): the onboard IBM ESDI controller of the 50 and 70, the
  IBM ESDI Fixed Disk Adapter (`esdi_mca`) in the 80, which has no onboard one. No CD-ROM: there is
  no IDE.
