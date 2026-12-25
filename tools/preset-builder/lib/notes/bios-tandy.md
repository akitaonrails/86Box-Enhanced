# Tandy 1000 RSX / Sensation II ROM setup ("SETUP PROGRAM 01.10.00 / 01.10.04", 1992-93)

POST stops at "103" on a fresh CMOS; Ctrl-Alt-Esc / the prompt opens SETUP PROGRAM.

- One screen of boxes. The text cursor marks the current field; the grey arrows move it.
- Space steps a value. A: and B: cycle 360KB 5.25, 1.2MB 5.25, 720KB 3.5, 1.44MB 3.5, None.
- C: and D: open a list of drive types: SCSI, AUTO, None, then types 1-47. The selection is a
  highlighted line (attribute 0x74 on 0x1F); Enter takes it, Esc leaves it. AUTO detects the IDE
  disk at every boot.
- F2 saves and reboots; Esc leaves without saving.
