"""Encrypted vault storage. This module makes no network connections.

File layout: b"PMV1" magic, 16-byte random salt, then a Fernet token holding the JSON
entries. The Fernet key comes from the master password via scrypt, so the same master
password plus the stored salt always reproduces the key.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import string
import tempfile
from dataclasses import asdict, dataclass, field

from cryptography.fernet import Fernet, InvalidToken

MAGIC = b"PMV1"
SALT_LEN = 16
SCRYPT_N = 2**15  # CPU/memory cost; slows down password guessing
SCRYPT_R = 8
SCRYPT_P = 1


class WrongPassword(Exception):
    """The master password does not decrypt the vault."""


class VaultFormatError(Exception):
    """The file is not a vault, or its contents cannot be read."""


class DuplicateEntry(Exception):
    """An entry with the same name already exists."""


@dataclass
class Entry:
    name: str
    username: str = ""
    password: str = ""
    tags: list[str] = field(default_factory=list)
    notes: str = ""


def _fernet_from_master(master: str, salt: bytes) -> Fernet:
    key = hashlib.scrypt(
        master.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )
    return Fernet(base64.urlsafe_b64encode(key))


class Vault:
    def __init__(self, path: str, salt: bytes, fernet: Fernet, entries: list[Entry]):
        self.path = path
        self._salt = salt
        self._fernet = fernet
        self.entries = entries

    @classmethod
    def create(cls, path: str, master: str) -> "Vault":
        salt = secrets.token_bytes(SALT_LEN)
        vault = cls(path, salt, _fernet_from_master(master, salt), [])
        vault.save()
        return vault

    @classmethod
    def open(cls, path: str, master: str) -> "Vault":
        with open(path, "rb") as f:
            data = f.read()
        header = len(MAGIC) + SALT_LEN
        if len(data) <= header or not data.startswith(MAGIC):
            raise VaultFormatError("not a password vault file")
        salt = data[len(MAGIC):header]
        fernet = _fernet_from_master(master, salt)
        try:
            payload = fernet.decrypt(data[header:])
        except InvalidToken as exc:
            raise WrongPassword("wrong master password (or the file is damaged)") from exc
        try:
            raw = json.loads(payload.decode("utf-8"))
            entries = [Entry(**item) for item in raw["entries"]]
        except (ValueError, KeyError, TypeError) as exc:
            raise VaultFormatError("vault contents are unreadable") from exc
        return cls(path, salt, fernet, entries)

    def save(self) -> None:
        """Encrypts everything and replaces the file atomically, so a crash can't corrupt it."""
        payload = json.dumps({"entries": [asdict(e) for e in self.entries]}).encode("utf-8")
        data = MAGIC + self._salt + self._fernet.encrypt(payload)
        directory = os.path.dirname(os.path.abspath(self.path))
        fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".vault-", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.path)
        except BaseException:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            raise

    def find(self, name: str) -> Entry | None:
        wanted = name.strip().lower()
        for entry in self.entries:
            if entry.name.lower() == wanted:
                return entry
        return None

    def add(self, entry: Entry) -> None:
        entry.name = entry.name.strip()
        if not entry.name:
            raise ValueError("name cannot be empty")
        if self.find(entry.name):
            raise DuplicateEntry(f"an entry named {entry.name!r} already exists")
        self.entries.append(entry)
        self.entries.sort(key=lambda e: e.name.lower())
        try:
            self.save()
        except OSError:
            self.entries.remove(entry)  # keep memory and disk in sync if the save failed
            raise

    def delete(self, name: str) -> bool:
        entry = self.find(name)
        if entry is None:
            return False
        self.entries.remove(entry)
        self.save()
        return True

    def search(self, text: str) -> list[Entry]:
        """Matches name, username, tags, and notes. Passwords are never searched."""
        needle = text.strip().lower()
        return [
            e for e in self.entries
            if needle in e.name.lower()
            or needle in e.username.lower()
            or needle in e.notes.lower()
            or any(needle in tag.lower() for tag in e.tags)
        ]

    def filter_by_tag(self, tag: str) -> list[Entry]:
        wanted = tag.strip().lower()
        return [e for e in self.entries if any(t.lower() == wanted for t in e.tags)]

    def all_tags(self) -> list[str]:
        return sorted({t for e in self.entries for t in e.tags}, key=str.lower)

    def filter_entries(self, text: str = "", tag: str | None = None) -> list[Entry]:
        """Entries matching the search text and, if given, the tag."""
        results = self.search(text) if text.strip() else list(self.entries)
        if tag:
            wanted = tag.lower()
            results = [e for e in results if any(t.lower() == wanted for t in e.tags)]
        return results


def generate_password(length: int = 20) -> str:
    """Random password that includes lowercase, uppercase, digits, and symbols."""
    if length < 8:
        raise ValueError("length must be at least 8")
    classes = [string.ascii_lowercase, string.ascii_uppercase, string.digits, "!@#$%^&*-_=+?"]
    alphabet = "".join(classes)
    while True:
        candidate = "".join(secrets.choice(alphabet) for _ in range(length))
        if all(any(ch in cls for ch in candidate) for cls in classes):
            return candidate
