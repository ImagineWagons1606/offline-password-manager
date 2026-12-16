# Offline Password Manager

A terminal password manager that runs entirely on your computer. It never connects to the internet. Your passwords are stored in one encrypted file, and you unlock it with a master password.

## Features

- Master password required at startup. Wrong passwords are rejected, with three attempts before exit.
- Add entries by hand: name, username, password, tags, and notes. A strong password can be generated for you.
- Search by name, username, tag, or notes. Passwords are never searched.
- Filter by tag.
- Show one entry, including its password, or list all entries without passwords.
- Delete entries.
- Generate random passwords on demand.

## Setup

Requires Python 3.9 or newer.

```bash
pip install -r requirements.txt
```

## Run

Graphical window (recommended):

```bash
python3 gui.py
```

The window lets you search as you type, filter by tag, show or copy an entry's password, add entries (with a password generator), and delete entries. It uses only tkinter, which is included with most Python installs.

Terminal version:

```bash
python3 cli.py
```

The first run creates `vault.bin` in the current folder. To keep the vault somewhere else, set the `PM_VAULT` environment variable:

```bash
PM_VAULT=~/passwords.bin python3 cli.py
```

Example session:

```
pm> add
Name (e.g. GitHub): GitHub
Username or email: me@example.com
Password (leave blank to generate one):
Tags (comma separated, optional): work, dev
Notes (optional):
Saved.
pm> search dev
  GitHub  me@example.com  work, dev
1 entry
pm> show github
```

## Tests

```bash
python3 -m unittest discover tests
```

GUI tests need a display. On Linux without one, run them with `xvfb-run python3 -m unittest discover tests`; they are skipped where tkinter has no display.

## Security design

- **Key derivation:** the master password is stretched with scrypt (N=2^15, r=8, p=1) using a random 16-byte salt stored in the file. This makes guessing passwords slow.
- **Encryption:** the entries are encrypted with Fernet from the `cryptography` library, which uses AES-128 in CBC mode with an HMAC-SHA256 integrity check. Any tampering or wrong key is detected.
- **Atomic saves:** the file is written to a temporary file and then swapped in, so a crash during a save can't corrupt the vault.
- **No network:** the code contains no networking, and the only third-party dependency is `cryptography`. You can check with `grep -rn "socket\|urllib\|http" *.py`, which should find nothing.

## Limitations

- **If you forget the master password, the vault can't be recovered.** This is by design.
- The `cryptography` library has been reviewed, but this project itself has not been audited. Don't rely on it for anything critical without a professional review.
- Passwords are shown in the terminal when you use `show`, so someone looking at your screen can read them. Nothing is copied to the clipboard.
- The vault stays unlocked in memory until you quit, and Python doesn't reliably erase memory, so a malicious program with access to your computer could read it.
- There is no automatic lock after inactivity.
