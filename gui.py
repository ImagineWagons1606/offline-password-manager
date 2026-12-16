"""Graphical interface for the offline password manager.

Uses only tkinter from the standard library. Nothing here makes network connections.
Run with:  python3 gui.py
"""
import os
import tkinter as tk
from tkinter import messagebox, ttk

from vault import (
    DuplicateEntry,
    Entry,
    Vault,
    VaultFormatError,
    WrongPassword,
    generate_password,
)

VAULT_PATH = os.environ.get("PM_VAULT", "vault.bin")
MIN_MASTER_LENGTH = 8
ALL_TAGS = "All tags"
MASK = "•" * 12


class UnlockDialog(tk.Toplevel):
    """Asks for the master password, or asks the user to choose one if no vault exists yet."""

    MAX_ATTEMPTS = 3

    def __init__(self, parent, creating):
        super().__init__(parent)
        self.title("Create vault" if creating else "Unlock vault")
        self.resizable(False, False)
        self.creating = creating
        self.result = None
        self.attempts = 0

        frame = ttk.Frame(self, padding=24)
        frame.pack(fill="both", expand=True)
        intro = (
            "Choose a master password. If you forget it, the vault cannot be recovered."
            if creating
            else "Enter your master password to unlock the vault."
        )
        ttk.Label(frame, text=intro, wraplength=340).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 14))

        ttk.Label(frame, text="Master password").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=4)
        self.pw1 = ttk.Entry(frame, show="•", width=28)
        self.pw1.grid(row=1, column=1, pady=4)

        next_row = 2
        self.pw2 = None
        if creating:
            ttk.Label(frame, text="Confirm").grid(row=2, column=0, sticky="w", padx=(0, 10), pady=4)
            self.pw2 = ttk.Entry(frame, show="•", width=28)
            self.pw2.grid(row=2, column=1, pady=4)
            next_row = 3

        self.message = ttk.Label(frame, foreground="#b00020", wraplength=340)
        self.message.grid(row=next_row, column=0, columnspan=2, sticky="w", pady=(8, 0))

        buttons = ttk.Frame(frame)
        buttons.grid(row=next_row + 1, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(buttons, text="Cancel", command=self.cancel).pack(side="right", padx=(8, 0))
        ttk.Button(buttons, text="Create" if creating else "Unlock", command=self.submit).pack(side="right")

        self.bind("<Return>", lambda _e: self.submit())
        self.bind("<Escape>", lambda _e: self.cancel())
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.transient(parent)
        # Claim focus once the window has appeared. This does not block, unlike wait_visibility(),
        # which can hang forever on Windows and left the window frozen before it was shown.
        self.after(100, self._claim_focus)

    def _claim_focus(self):
        try:
            self.grab_set()
        except tk.TclError:
            pass  # the window still works without a grab
        self.lift()
        self.focus_force()
        self.pw1.focus_set()

    def submit(self):
        master = self.pw1.get()
        if self.creating:
            if len(master) < MIN_MASTER_LENGTH:
                return self._fail(f"Use at least {MIN_MASTER_LENGTH} characters.")
            if master != self.pw2.get():
                return self._fail("The two passwords do not match.")
            try:
                self.result = Vault.create(VAULT_PATH, master)
            except OSError as exc:
                messagebox.showerror("Cannot create vault", str(exc), parent=self)
                return self.cancel()
            self.destroy()
            return

        try:
            self.result = Vault.open(VAULT_PATH, master)
            self.destroy()
        except WrongPassword:
            self.attempts += 1
            left = self.MAX_ATTEMPTS - self.attempts
            if left <= 0:
                messagebox.showerror("Locked", "Too many failed attempts.", parent=self)
                self.cancel()
            else:
                self._fail(f"Wrong master password. {left} attempt(s) left.")
        except VaultFormatError as exc:
            messagebox.showerror("Cannot open vault", str(exc), parent=self)
            self.cancel()

    def _fail(self, text):
        self.message.config(text=text)
        self.pw1.delete(0, "end")
        self.pw1.focus_set()

    def cancel(self):
        self.result = None
        self.destroy()


class AddDialog(tk.Toplevel):
    """Form for a new entry, with an option to generate a strong password."""

    FIELDS = [
        ("name", "Name (e.g. GitHub)"),
        ("username", "Username or email"),
        ("password", "Password"),
        ("tags", "Tags (comma separated)"),
        ("notes", "Notes"),
    ]

    def __init__(self, parent, vault, on_saved):
        super().__init__(parent)
        self.title("Add entry")
        self.resizable(False, False)
        self.vault = vault
        self.on_saved = on_saved
        self.show_var = tk.BooleanVar(value=False)

        frame = ttk.Frame(self, padding=20)
        frame.pack(fill="both", expand=True)
        self.inputs = {}
        for row, (key, label) in enumerate(self.FIELDS):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=4)
            entry = ttk.Entry(frame, width=34, show="•" if key == "password" else "")
            entry.grid(row=row, column=1, sticky="we", pady=4)
            self.inputs[key] = entry

        options = ttk.Frame(frame)
        options.grid(row=len(self.FIELDS), column=0, columnspan=2, sticky="we", pady=(10, 0))
        ttk.Button(options, text="Generate password", command=self._generate).pack(side="left")
        ttk.Checkbutton(options, text="Show password", variable=self.show_var,
                        command=self._toggle_show).pack(side="left", padx=12)

        self.message = ttk.Label(frame, foreground="#b00020", wraplength=360)
        self.message.grid(row=len(self.FIELDS) + 1, column=0, columnspan=2, sticky="w", pady=(8, 0))

        buttons = ttk.Frame(frame)
        buttons.grid(row=len(self.FIELDS) + 2, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(buttons, text="Save", command=self._save).pack(side="right")

        self.bind("<Return>", lambda _e: self._save())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.transient(parent)
        self.grab_set()
        self.inputs["name"].focus_set()

    def _generate(self):
        self.inputs["password"].delete(0, "end")
        self.inputs["password"].insert(0, generate_password())
        self.show_var.set(True)
        self._toggle_show()

    def _toggle_show(self):
        self.inputs["password"].config(show="" if self.show_var.get() else "•")

    def _save(self):
        values = {key: widget.get() for key, widget in self.inputs.items()}
        entry = Entry(
            name=values["name"],
            username=values["username"].strip(),
            password=values["password"],
            tags=[t.strip() for t in values["tags"].split(",") if t.strip()],
            notes=values["notes"].strip(),
        )
        try:
            self.vault.add(entry)
        except (DuplicateEntry, ValueError) as exc:
            self.message.config(text=str(exc))
            return
        except OSError as exc:
            messagebox.showerror("Save failed", str(exc), parent=self)
            return
        self.on_saved(entry.name)
        self.destroy()


class App(tk.Tk):
    """Main window. Pass a vault to skip the unlock prompt (used by the tests)."""

    def __init__(self, vault=None):
        super().__init__()
        self.title("Offline Password Manager")
        self.geometry("920x560")
        self.minsize(760, 460)

        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Heading.TLabel", font=("TkDefaultFont", 15, "bold"))
        style.configure("Caption.TLabel", foreground="#6b6b6b")

        self.vault = vault if vault is not None else self._unlock()
        if self.vault is None:
            return  # user cancelled or failed to unlock; main() handles the exit

        self.search_var = tk.StringVar()
        self.tag_var = tk.StringVar(value=ALL_TAGS)
        self.reveal_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar()
        self.selected = None
        self.current = None

        self._build()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        self.bind("<Control-n>", lambda _e: self.add_entry())
        self.bind("<Control-f>", lambda _e: self.search_box.focus_set())
        self.refresh()

    # ----- unlocking -----

    def _unlock(self):
        dialog = UnlockDialog(self, creating=not os.path.exists(VAULT_PATH))
        self.wait_window(dialog)
        return dialog.result

    # ----- layout -----

    def _build(self):
        top = ttk.Frame(self, padding=(12, 12, 12, 6))
        top.pack(fill="x")
        ttk.Label(top, text="Search").pack(side="left")
        self.search_box = ttk.Entry(top, textvariable=self.search_var, width=32)
        self.search_box.pack(side="left", padx=(6, 16))
        ttk.Label(top, text="Tag").pack(side="left")
        self.tag_box = ttk.Combobox(top, textvariable=self.tag_var, state="readonly", width=16)
        self.tag_box.pack(side="left", padx=(6, 0))
        self.tag_box.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        ttk.Button(top, text="Add", command=self.add_entry).pack(side="right")
        ttk.Button(top, text="Delete", command=self.delete_entry).pack(side="right", padx=6)

        body = ttk.Frame(self, padding=(12, 6))
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(0, weight=1)

        list_frame = ttk.Frame(body)
        list_frame.grid(row=0, column=0, sticky="nsew")
        self.tree = ttk.Treeview(list_frame, columns=("name", "username", "tags"),
                                 show="headings", selectmode="browse")
        for col, title, width in (("name", "Name", 150), ("username", "Username", 210), ("tags", "Tags", 120)):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor="w")
        scroll = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        panel = ttk.Frame(body, padding=(18, 0))
        panel.grid(row=0, column=1, sticky="nsew")
        panel.columnconfigure(0, weight=1)
        panel.columnconfigure(1, weight=0)
        self.name_lbl = ttk.Label(panel, style="Heading.TLabel", wraplength=300)
        self.name_lbl.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 14))

        self.user_lbl = self._caption_value(panel, 1, "Username")
        self.copy_user_btn = ttk.Button(panel, text="Copy", command=self._copy_username)
        self.copy_user_btn.grid(row=2, column=1, sticky="e")

        self.pass_lbl = self._caption_value(panel, 3, "Password")
        self.reveal_chk = ttk.Checkbutton(panel, text="Show password", variable=self.reveal_var,
                                          command=self._update_password_label)
        self.reveal_chk.grid(row=5, column=0, sticky="w", pady=(0, 10))
        self.copy_pass_btn = ttk.Button(panel, text="Copy", command=self._copy_password)
        self.copy_pass_btn.grid(row=5, column=1, sticky="e", pady=(0, 10))

        self.tags_lbl = self._caption_value(panel, 6, "Tags")
        self.notes_lbl = self._caption_value(panel, 8, "Notes")

        self.detail_widgets = [self.copy_user_btn, self.copy_pass_btn, self.reveal_chk]

        status = ttk.Label(self, textvariable=self.status_var, padding=(12, 4), foreground="#6b6b6b")
        status.pack(fill="x", side="bottom")

    def _caption_value(self, parent, row, caption):
        ttk.Label(parent, text=caption, style="Caption.TLabel").grid(row=row, column=0, sticky="w")
        value = ttk.Label(parent, wraplength=300, justify="left")
        value.grid(row=row + 1, column=0, sticky="w", pady=(0, 6))
        return value

    # ----- behaviour -----

    def refresh(self):
        """Rebuilds the list from the vault, applying the current search and tag filter."""
        tags = self.vault.all_tags()
        choices = [ALL_TAGS] + tags
        self.tag_box["values"] = choices
        if self.tag_var.get() not in choices:
            self.tag_var.set(ALL_TAGS)
        tag = self.tag_var.get()

        previous = self.selected
        entries = self.vault.filter_entries(self.search_var.get(), None if tag == ALL_TAGS else tag)
        self.tree.delete(*self.tree.get_children())
        for e in entries:
            self.tree.insert("", "end", iid=e.name.lower(),
                             values=(e.name, e.username, ", ".join(e.tags)))

        if previous and self.tree.exists(previous):
            self.tree.selection_set(previous)
        self._on_select()

        total = len(self.vault.entries)
        self.status_var.set(f"Showing {len(entries)} of {total} entries   |   Vault: {VAULT_PATH}")

    def _on_select(self, _event=None):
        sel = self.tree.selection()
        self.selected = sel[0] if sel else None
        self._show_details(self.vault.find(self.selected) if self.selected else None)

    def _show_details(self, entry):
        self.current = entry
        if entry is None:
            self.name_lbl.config(text="Select an entry")
            self.user_lbl.config(text="")
            self.tags_lbl.config(text="")
            self.notes_lbl.config(text="")
        else:
            self.name_lbl.config(text=entry.name)
            self.user_lbl.config(text=entry.username or "-")
            self.tags_lbl.config(text=", ".join(entry.tags) or "-")
            self.notes_lbl.config(text=entry.notes or "-")
        state = ["!disabled"] if entry else ["disabled"]
        for widget in self.detail_widgets:
            widget.state(state)
        self._update_password_label()

    def _update_password_label(self):
        if self.current is None:
            self.pass_lbl.config(text="")
        elif self.reveal_var.get():
            self.pass_lbl.config(text=self.current.password or "-")
        else:
            self.pass_lbl.config(text=MASK)

    def _copy_username(self):
        if self.current:
            self._copy(self.current.username, "Username")

    def _copy_password(self):
        if self.current:
            self._copy(self.current.password, "Password")

    def _copy(self, text, what):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status_var.set(f"{what} copied. It stays on the clipboard until something else is copied.")

    def add_entry(self):
        AddDialog(self, self.vault, on_saved=self._after_add)

    def _after_add(self, name):
        self.search_var.set("")
        self.tag_var.set(ALL_TAGS)
        self.selected = name.lower()
        self.refresh()
        self.status_var.set(f"Saved '{name}'.")

    def delete_entry(self):
        entry = self.current
        if entry is None:
            self.status_var.set("Select an entry to delete.")
            return
        if messagebox.askyesno("Delete entry", f"Delete '{entry.name}'? This cannot be undone.", parent=self):
            self.vault.delete(entry.name)
            self.selected = None
            self.refresh()
            self.status_var.set(f"Deleted '{entry.name}'.")


def main():
    app = App()
    if app.vault is None:
        app.destroy()
        return 1
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
