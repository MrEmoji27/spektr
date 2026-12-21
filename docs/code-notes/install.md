# install.ps1 and install.sh

**The order is the design (2026-12-21).** Look, download, checksum, unpack beside the old copy, run
it, load every mode, swap. Everything that can fail comes before the swap. The old script copied over
the working exe first and tested after.

**Windows swap.** The old `spektr.exe` and `_internal` go to `.old`, the new ones come from `.new`,
all in the same folder so each move is a rename. A move is tried for two seconds, because antivirus
holds new files open. A failure puts the old ones back. A run killed in the middle leaves `.old`; the
next run finds no `spektr.exe`, sees `.old`, and restores it before doing anything else. `$Mine` is
the list of what is ours; nothing else in the folder is touched, by the installer or the uninstaller.

**PATH.** `[Environment]::SetEnvironmentVariable('Path', ..., 'User')` writes back what the getter
expanded: `%USERPROFILE%\bin` becomes `C:\Users\name\bin` and REG_EXPAND_SZ becomes REG_SZ. So read
the registry value with DoNotExpandEnvironmentNames and write it with the kind it had. Registry
writes tell nobody; clearing a variable that does not exist through .NET sends the broadcast.

**No Get-FileHash.** Windows PowerShell started from PowerShell 7 inherits its module path and does
not find that function. SHA256 straight from .NET.

**Colour.** The site's `#0000f2` is a ground, never a text colour: as letters on black it is nearly
invisible. Off the blue, everything is the terminal's own colour, so a light terminal reads too.
install.sh uses 24-bit colour only when COLORTERM says so; Apple's Terminal reads the long codes as
something else.

**install.sh in functions.** `curl | sh` runs each line as it arrives. A connection cut half way used
to run half an installer. Now only the last line starts anything.

**The uv fallback.** Only for a fresh install whose binary does not start (old glibc, musl). With a
working spektr there it stops instead: replacing it by another kind of install was not asked for.
