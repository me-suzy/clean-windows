"""ARHIVA: bifele din Pornire automata merg si fara mod administrator (cere permisiune UAC). Deja aplicat."""
from pathlib import Path

ROOT = Path(__file__).parent.parent
if "def request_startup" in (ROOT / "core/system.py").read_text(encoding="utf-8"):
    raise SystemExit("Deja aplicat.")


def patch(name, pairs):
    p = ROOT / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert s.count(old) == 1, (name, s.count(old), old)
        s = s.replace(old, new)
    return p, s


out = [patch("core/system.py", [
    ("def startup_target(item):", '''def request_startup(item, enabled):
    """Cere permisiunea Windows doar pentru această schimbare. False dacă e refuzată."""
    main = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
    args = ["--startup", "on" if enabled else "off", item.approved_key.rsplit("\\\\", 1)[1], item.name]
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    exe = pythonw if os.path.exists(pythonw) else sys.executable
    if not getattr(sys, "frozen", False):
        args.insert(0, main)
    return _shell_execute("runas", exe, subprocess.list2cmdline(args))


def apply_startup_request(args):
    """Partea rulată cu drepturi de administrator; acceptă doar intrări existente."""
    if len(args) != 3 or args[0] not in ("on", "off"):
        return 2
    for item in list_startup():
        if item.hive == HKLM and item.name == args[2] and item.approved_key == f"{APPROVED}\\\\{args[1]}":
            try:
                set_startup(item, args[0] == "on")
                return 0
            except OSError:
                return 1
    return 1


def startup_enabled(item):
    return _is_enabled(item.hive, item.approved_key, item.name)


def startup_target(item):'''),
    ("import struct\nimport sys\n", "import struct\nimport subprocess\nimport sys\n"),
]), patch("main.py", [
    ('if __name__ == "__main__":\n', '''if __name__ == "__main__":
    if sys.argv[1:2] == ["--startup"]:
        from core.system import apply_startup_request
        sys.exit(apply_startup_request(sys.argv[2:]))
'''),
]), patch("ui/window.py", [
    ('''                row.setFlags(row.flags() & ~Qt.ItemIsUserCheckable)
                row.setToolTip(0, "Necesită pornire ca administrator")
''', '''                row.setToolTip(0, "La bifare, Windows îți cere permisiunea")
'''),
    (" Cele pentru toți utilizatorii se modifică doar ca administrator.",
     " Pentru „Toți utilizatorii”, Windows îți cere permisiunea."),
    ("        self.remove_btn.setEnabled(bool(item) and self.allowed(item))\n",
     '''        self.remove_btn.setEnabled(bool(item) and self.allowed(item))
        self.remove_btn.setToolTip("Necesită Mod administrator" if item and not self.allowed(item) else "")
'''),
    ('''        try:
            system.set_startup(item, want)
''', '''        if not self.allowed(item):
            if system.request_startup(item, want):
                self.status.setText(f"{item.name}: se aplică…")
                self.confirm_toggle(item, want, 50)
            else:
                self.activated()
                self.status.setText(f"{item.name}: permisiunea a fost refuzată, nimic nu s-a schimbat.")
            return
        try:
            system.set_startup(item, want)
'''),
    ("    def toggle(self, row):", '''    def confirm_toggle(self, item, want, tries):
        """Procesul cu drepturi de administrator durează puțin; citim rezultatul din registru."""
        ok = system.startup_enabled(item) == want
        if not ok and tries:
            QTimer.singleShot(200, lambda: self.confirm_toggle(item, want, tries - 1))
            return
        self.activated()
        self.status.setText(f"{item.name}: {'activat' if want else 'dezactivat'}." if ok
                            else f"{item.name} nu a putut fi modificat.")

    def toggle(self, row):'''),
])]
for p, s in out:
    p.write_text(s, encoding="utf-8", newline="\n")
print("Aplicat.")
