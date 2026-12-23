# install.ps1 and install.sh

**Order.** Download, checksum, unpack beside the old copy, run it, load every mode, swap. Everything
that can fail comes before the swap.

**Windows swap.** Old files go to `.old`, new ones come from `.new`, in the same folder, so each move is
a rename. Moves are retried: antivirus holds new files open. If a run dies in the middle, the next one
restores `.old` first. `$Mine` lists what is ours; nothing else in the folder is touched.

**PATH.** Read and write the registry value unexpanded, with the kind it had. .NET's
`SetEnvironmentVariable` turns `%USERPROFILE%\bin` into a fixed folder. Registry writes tell nobody, so
clearing an unused variable through .NET sends the broadcast.

**No Get-FileHash.** Windows PowerShell started from PowerShell 7 does not find it.

**Animation.** Every frame is worked out from the clock (the frame number in sh) alone, so a slow frame
drops out and nothing drifts. The sheet is redrawn by going up `Below` rows: every line printed under it
must be counted, wrapped ones too. It stops once it has scrolled out of the window.

**The logo.** `Art` is `assets/spektr.svg` at 36 by 18 pixels, two by two in a cell, so 18 by 9 cells. Each
pixel holds the number of its piece, in landing order. The right one of a pair lands first: the cuts lean,
and a left piece coming down past a right one does not cross it, the other way round it would. A piece
hops 0 to 2 pixels (one row of room above) and never less than the piece under it, so the cuts stay open.
`test_installers.py` compares the pixels with the picture and tries every hop.

**Fonts.** The old Windows console and the Linux text console have no quarter blocks and no braille. `Cell`
(`QUARTERS` in sh) then maps the same sixteen fills to half blocks, a half only when both its quarters are
on. `WT_SESSION` is empty when Windows opens Windows Terminal by itself, hence the look at
`HKCU\Console\%%Startup`.

**install.sh.** `curl | sh` runs lines as they arrive, so all of it is functions and the last line starts
them. 24-bit colour only when `COLORTERM` says so.
