"""Interactive password manager. Works fully offline: nothing here opens a network connection."""
import getpass
import os
import sys

from vault import DuplicateEntry, Entry, Vault, VaultFormatError, WrongPassword, generate_password

VAULT_PATH = os.environ.get("PM_VAULT", "vault.bin")
MIN_MASTER_LENGTH = 8

HELP = """Commands:
  add                 add an entry (password can be generated)
  list                list all entries
  search <text>       find entries by name, username, tag, or notes
  tag <tag>           list entries with that tag
  show <name>         show one entry, including its password
  delete <name>       delete an entry
  gen [length]        generate a random password without saving it
  help                show this list
  quit                lock the vault and exit"""


def ask_new_master() -> str:
    print("Choose a master password. If you forget it, the vault cannot be recovered.")
    while True:
        first = getpass.getpass(f"New master password (at least {MIN_MASTER_LENGTH} characters): ")
        if len(first) < MIN_MASTER_LENGTH:
            print("Too short.")
            continue
        if first != getpass.getpass("Confirm master password: "):
            print("Passwords do not match. Try again.")
            continue
        return first


def unlock() -> Vault:
    if not os.path.exists(VAULT_PATH):
        print(f"No vault found at {VAULT_PATH}. Creating a new one.")
        return Vault.create(VAULT_PATH, ask_new_master())
    for _ in range(3):
        try:
            return Vault.open(VAULT_PATH, getpass.getpass("Master password: "))
        except WrongPassword:
            print("Wrong master password.")
    print("Too many failed attempts.")
    sys.exit(1)


def print_entries(entries: list[Entry]) -> None:
    if not entries:
        print("(no matching entries)")
        return
    width = max(len(e.name) for e in entries)
    for e in entries:
        print(f"  {e.name:<{width}}  {e.username:<28}  {', '.join(e.tags)}")
    count = len(entries)
    print(f"{count} entr{'y' if count == 1 else 'ies'}")


def print_entry(e: Entry) -> None:
    print(f"Name:     {e.name}")
    print(f"Username: {e.username}")
    print(f"Password: {e.password}")
    print(f"Tags:     {', '.join(e.tags)}")
    if e.notes:
        print(f"Notes:    {e.notes}")


def add_entry(vault: Vault) -> None:
    name = input("Name (e.g. GitHub): ").strip()
    username = input("Username or email: ").strip()
    password = getpass.getpass("Password (leave blank to generate one): ")
    if not password:
        password = generate_password()
        print(f"Generated password: {password}")
    tags = [t.strip() for t in input("Tags (comma separated, optional): ").split(",") if t.strip()]
    notes = input("Notes (optional): ").strip()
    try:
        vault.add(Entry(name=name, username=username, password=password, tags=tags, notes=notes))
        print("Saved.")
    except (DuplicateEntry, ValueError) as exc:
        print(f"Not saved: {exc}")


def main() -> int:
    try:
        vault = unlock()
    except VaultFormatError as exc:
        print(f"Cannot open {VAULT_PATH}: {exc}")
        return 1

    print(f"Unlocked. {len(vault.entries)} entries. Type 'help' for commands.")
    while True:
        try:
            line = input("pm> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue

        cmd, _, arg = line.partition(" ")
        arg = arg.strip()

        if cmd in ("quit", "exit"):
            break
        elif cmd == "help":
            print(HELP)
        elif cmd == "add":
            add_entry(vault)
        elif cmd == "list":
            print_entries(vault.entries)
        elif cmd == "search":
            if arg:
                print_entries(vault.search(arg))
            else:
                print("usage: search <text>")
        elif cmd == "tag":
            if arg:
                print_entries(vault.filter_by_tag(arg))
            else:
                print("usage: tag <tag>")
        elif cmd == "show":
            entry = vault.find(arg)
            if entry:
                print_entry(entry)
            else:
                print(f"No entry named {arg!r}.")
        elif cmd == "delete":
            if vault.delete(arg):
                print("Deleted.")
            else:
                print(f"No entry named {arg!r}.")
        elif cmd == "gen":
            try:
                print(generate_password(int(arg) if arg else 20))
            except ValueError as exc:
                print(f"Cannot generate: {exc}")
        else:
            print(f"Unknown command {cmd!r}. Type 'help'.")

    print("Vault locked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
