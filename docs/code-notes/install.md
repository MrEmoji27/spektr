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

**Braille.** The old Windows console and the Linux text console have none in their fonts and get block
letters. `WT_SESSION` is empty when Windows opens Windows Terminal by itself, hence the look at
`HKCU\Console\%%Startup`.

**install.sh.** `curl | sh` runs lines as they arrive, so all of it is functions and the last line starts
them. 24-bit colour only when `COLORTERM` says so.
