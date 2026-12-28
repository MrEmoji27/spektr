# Security

## Which versions get fixes

The newest [release](https://github.com/MrEmoji27/spektr/releases) and `main`. Nothing older. If you have an old one,
update.

## Found a hole?

Not a public issue. **[Report it privately here](https://github.com/MrEmoji27/spektr/security/advisories/new)**: only you
and I can read it. You need a GitHub account. The same form is under the repository's **Security** tab, **Report a
vulnerability**.

Tell me: which version (`spektr --version`), which system, what an attacker does, and what they get. A file or a
few lines that show it are worth more than a long report.

This is one person's free project. There is no bounty and no promised hour. A real hole goes before everything else, and
you get the credit in the changelog if you want it.

## What spektr touches

So you know where to look:

- **Sound.** It listens to what your speakers play. The microphone only if you pick it. No sound is saved and none is sent.
- **Network.** Nothing goes out until you turn on **lyrics lookup** or open **get more fonts**. The maker's settings,
  offered at the first start, have the lookup on. Lyrics send the song's
  title, artist and length to lrclib.net and, when that has no good answer, to Kugou, Kuwo, NetEase, QQ Music and
  JioSaavn. Fonts come from Google Fonts. All over HTTPS.
- **Files.** Its own settings folder. With **glow** on it also edits the settings of Windows Terminal or Ghostty; the
  Windows Terminal file is copied first.
- **Reports.** `spektr --doctor --save` and crash reports stay on your machine until you share them. Your home folder is
  written as `~`. They still hold your settings and your system's details: read one before you post it.

## What counts

- A plugin that runs before you trusted it, or after its file changed.
- A lyrics answer, a font, a theme or a song title that runs code, writes outside spektr's folder, or sends commands to
  your terminal.
- The install scripts putting in something other than the file on the release page.

## What does not

- **A trusted plugin can do anything you can.** Plugins are Python. spektr does not sandbox them and says so. Read one
  before you trust it.
- **Windows warns about the program.** It is not signed: certificates cost money. The install scripts check each download
  against the checksum GitHub publishes. By hand, compare the SHA-256 on the release page.

Flashing light is not a security matter, but it can hurt people. If a mode flashes hard and the
[README](README.md#modes) does not name it, open a normal issue.
