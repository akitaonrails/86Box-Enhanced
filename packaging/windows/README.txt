86Box-Enhanced for Windows (x64)
================================

86Box with the VM Manager's preset Wizard. Unzip anywhere and run 86Box.exe.
Nothing is installed; delete the folder to remove it.

Where it keeps things
---------------------

  Virtual machines   %USERPROFILE%\86Box VMs                  (Settings in the VM Manager)
  ROMs               %LOCALAPPDATA%\86Box\roms                 (the Wizard's "Download ROMs")
  Preset library     %LOCALAPPDATA%\86Box\library              pre-installed disks, install media

86Box also reads ROMs from a "roms" folder next to 86Box.exe. With an 86box_global.cfg next
to 86Box.exe (portable mode), everything goes there instead: Virtual Machines, roms and library.

The first time you open the Wizard, a "Before you start" card says what is missing
(the library, the ROMs) and how to fix it.

Keeping the library on a NAS or another disk
--------------------------------------------

Make the standard library folder a link to it, so 86Box only ever sees the standard path.
In a Command Prompt (a link to a network share needs Windows' Developer Mode, or a Command
Prompt run as administrator):

  mklink /D "%LOCALAPPDATA%\86Box\library" "\\nas\share\library"
  mklink /D "%LOCALAPPDATA%\86Box\roms"    "\\nas\share\library\roms"

For a folder on another local disk, a junction needs no special rights:

  mklink /J "%LOCALAPPDATA%\86Box\library" "D:\86Box library"

Move an existing roms folder aside before linking it. The Wizard only reads the library: each
new machine gets its own copy of a pre-installed disk.

Pre-installed disks are built on Linux by the builder in the source repository
(tools/preset-builder); see docs/preset-library.md there:
https://github.com/akitaonrails/86Box-Enhanced/blob/master/docs/preset-library.md
