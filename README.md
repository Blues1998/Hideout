# Hideout

An encrypted vault for macOS, with a small Tkinter window in front of it.

macOS can already make an encrypted disk image that behaves like a USB stick
you plug in and pull out — `hdiutil` has done this for years. What it does not
have is an obvious front end. Hideout is that front end: four buttons over an
AES-256 sparsebundle.

## What it does

- **Create Vault** — makes an AES-256 encrypted APFS sparsebundle
- **Unlock** — mounts it at `/Volumes/HideoutVault`
- **Lock** — detaches it, so the contents are ciphertext again
- **Open in Finder** — reveals the mounted volume

The vault lives at `~/Library/Application Support/Hideout/hideout.vault.sparsebundle`.
Sparsebundle rather than a fixed image so it grows with what you put in it,
instead of reserving the full size up front.

## Running it

```bash
python3 main.py
```

Requires macOS and Python 3 with Tkinter (the python.org builds include it;
some Homebrew builds need `brew install python-tk`). No third-party packages.

## Status

Early prototype, and worth being clear about the limits:

- **macOS only.** It shells out to `hdiutil` and exits on anything else.
- Passwords go to `hdiutil` over stdin rather than the command line, so they
  do not appear in the process list — but this has had no security review, and
  it is not the thing to trust with something that really matters.
- No packaging or code signing, so Gatekeeper will have opinions.

## Licence

MIT.
