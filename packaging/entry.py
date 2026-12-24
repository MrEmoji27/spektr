"""Frozen entry point."""

from __future__ import annotations

import multiprocessing
import os
import sys

#: Where Linux systems keep the certificates that https needs, one file each.
CERTIFICATES = (
    "/etc/pki/tls/cert.pem",                              # Fedora, RHEL
    "/etc/ssl/certs/ca-certificates.crt",                 # Debian, Ubuntu, Arch, Gentoo, NixOS
    "/etc/ssl/ca-bundle.pem",                             # openSUSE
    "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem",  # Fedora, newer
    "/etc/ssl/cert.pem",                                  # Alpine
)


def fit_linux(env, exists=os.path.exists) -> None:
    """Undo two things the packed Linux binary brings from the machine it was built on.

    Its OpenSSL looks for certificates only where AlmaLinux keeps them. Elsewhere every https call
    fails: no lyrics, no Google Fonts. And the loader puts the binary's own, older libraries on
    LD_LIBRARY_PATH, where a program spektr starts (a file manager, xrandr) picks them up and dies.
    This process read that variable when it started, so putting it back changes only the children.
    """
    if not env.get("SSL_CERT_FILE") and not env.get("SSL_CERT_DIR"):
        found = next((path for path in CERTIFICATES if exists(path)), None)
        if found:
            env["SSL_CERT_FILE"] = found
    before = env.pop("LD_LIBRARY_PATH_ORIG", None)
    if before is not None:
        env["LD_LIBRARY_PATH"] = before
    else:
        env.pop("LD_LIBRARY_PATH", None)


def main() -> None:
    multiprocessing.freeze_support()
    if sys.platform.startswith("linux") and getattr(sys, "frozen", False):
        fit_linux(os.environ)

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

    from spektr_audio.app import main as run

    run()


if __name__ == "__main__":
    main()
