import os
import subprocess
import time

import psutil
from PyQt5.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
                             QHeaderView, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QProgressBar,
                             QPushButton, QStackedWidget, QToolTip, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                             QWidget)

from core import files, junk, leftovers, system
from core.system import human
from ui.style import QSS


ROLE = Qt.UserRole
SORT = Qt.UserRole + 1


class Worker(QThread):
    progress = pyqtSignal(str)
    done = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, fn, parent):
        super().__init__(parent)
        self.fn = fn
        self._last = 0

    def report(self, text):
        now = time.monotonic()
        if now - self._last > 0.08:  # nu inundăm interfața cu mesaje
            self._last = now
            self.progress.emit(text)

    def run(self):
        try:
            self.done.emit(self.fn(self.report, self.isInterruptionRequested))
        except Exception as e:
            self.failed.emit(f"{type(e).__name__}: {e}")


class Row(QTreeWidgetItem):
    """Rând care sortează după valoarea numerică, nu după textul afișat."""

    def __lt__(self, other):
        col = self.treeWidget().sortColumn()
        blank, other_blank = not self.text(col), not other.text(col)
        if blank != other_blank:  # necunoscutele stau la sfârșit în ambele sensuri
            return blank == (self.treeWidget().header().sortIndicatorOrder() == Qt.DescendingOrder)
        a, b = self.data(col, SORT), other.data(col, SORT)
        if a is not None and b is not None:
            return a < b
        return self.text(col).lower() < other.text(col).lower()


def label(text, name=None, wrap=False):
    w = QLabel(text)
    if name:
        w.setObjectName(name)
    w.setWordWrap(wrap)
    return w


def button(text, slot, primary=False):
    b = QPushButton(text)
    if primary:
        b.setObjectName("primary")
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda: slot())
    return b


class Tree(QTreeWidget):
    """Tabel cu coloane care se pot trage. O coloană umple spațiul liber până când tragi tu de ele."""
    held = pyqtSignal(object, object)  # rând, poziție: clic ținut apăsat
    HOLD_MS = 3000

    def __init__(self, stretch):
        super().__init__()
        self.stretch, self.fitting, self.manual = stretch, False, False
        self.header().sectionResized.connect(self._resized)
        self.pressed_item = self.pressed_at = None
        self.hold = QTimer(self)
        self.hold.setSingleShot(True)
        self.hold.timeout.connect(lambda: self.held.emit(self.pressed_item, self.pressed_at))

    def _resized(self, *_):
        if not self.fitting:
            self.manual = True

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self.manual:
            others = sum(self.columnWidth(i) for i in range(self.columnCount()) if i != self.stretch)
            self.fitting = True
            self.setColumnWidth(self.stretch, max(120, self.viewport().width() - others))
            self.fitting = False

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        self.pressed_item = self.itemAt(event.pos()) if event.button() == Qt.LeftButton else None
        if self.pressed_item:
            self.pressed_at = event.globalPos()
            self.hold.start(self.HOLD_MS)

    def mouseMoveEvent(self, event):
        if self.itemAt(event.pos()) is not self.pressed_item:
            self.hold.stop()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.hold.stop()
        super().mouseReleaseEvent(event)

    def clear(self):
        self.hold.stop()
        self.pressed_item = None
        super().clear()


def make_tree(headers, widths, stretch=0):
    t = Tree(stretch)
    t.setHeaderLabels(headers)
    t.setAlternatingRowColors(True)
    t.setUniformRowHeights(True)
    t.header().setStretchLastSection(False)
    t.header().setSectionResizeMode(QHeaderView.Interactive)
    t.fitting = True
    for i, w in enumerate(widths):
        t.setColumnWidth(i, w)
    t.fitting = False
    return t


def ask(parent, title, text, action):
    box = QMessageBox(QMessageBox.Question, title, text, parent=parent)
    yes = box.addButton(action, QMessageBox.AcceptRole)
    no = box.addButton("Renunță", QMessageBox.RejectRole)
    box.setDefaultButton(no)
    box.exec_()
    return box.clickedButton() is yes


def choose_leftovers(parent, items, folders):
    """Arată liniile și resturile găsite. Întoarce folderele bifate sau None la renunțare."""
    box = QDialog(parent)
    box.setWindowTitle("Ștergere linii și resturi")
    box.resize(720, 420)
    layout = QVBoxLayout(box)
    names = ", ".join(i.name for i in items)
    layout.addWidget(label(f"Se scot din pornirea automată: {names}", wrap=True))
    tree = make_tree(["Folder rămas pe disc", "Dimensiune"], [540, 110])
    tree.setRootIsDecorated(False)
    for folder, size in folders:
        row = QTreeWidgetItem(tree, [folder, human(size)])
        row.setCheckState(0, Qt.Checked)
        row.setToolTip(0, folder)
    if folders:
        layout.addWidget(label("Folderele bifate se mută în Coș, cu tot cu setările programului:", wrap=True))
        layout.addWidget(tree)
    else:
        layout.addWidget(label("Nu a rămas niciun folder al lor pe disc."))
        box.resize(520, 150)
    buttons = QHBoxLayout()
    buttons.addStretch()
    no = button("Renunță", box.reject)
    buttons.addWidget(no)
    buttons.addWidget(button("Șterge", box.accept, True))
    layout.addLayout(buttons)
    no.setDefault(True)
    if box.exec_() != QDialog.Accepted:
        return None
    rows = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
    return [r.text(0) for r in rows if r.checkState(0) == Qt.Checked]


class DriveBar(QWidget):
    """Câte o bifă pentru fiecare disc. La pornire nu e bifat niciunul."""
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)
        layout.addWidget(label("Discuri:", "muted"))
        self.boxes = {}
        for dev, _, total, free in system.drives():
            box = QCheckBox(f"{dev} {human(total)}")
            box.setToolTip(f"{human(free)} liberi")
            box.clicked.connect(self._drive_clicked)
            self.boxes[dev] = box
            layout.addWidget(box)
        self.all = QCheckBox("Toate")
        self.all.clicked.connect(self.select_all)
        layout.addWidget(self.all)
        layout.addStretch()

    def _drive_clicked(self):
        self.all.setChecked(all(b.isChecked() for b in self.boxes.values()))
        self.changed.emit()

    def select_all(self, on):
        self.all.setChecked(on)
        for b in self.boxes.values():
            b.setChecked(on)
        self.changed.emit()

    def clear(self):
        for b in [self.all, *self.boxes.values()]:
            b.setChecked(False)

    def selected(self):
        return [d for d, b in self.boxes.items() if b.isChecked()]


class Page(QWidget):
    def __init__(self, title, subtitle):
        super().__init__()
        self.setObjectName("page")
        self.setAttribute(Qt.WA_StyledBackground)
        self.worker = None
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(28, 24, 28, 24)
        self.box.setSpacing(12)
        self.box.addWidget(label(title, "title"))
        self.box.addWidget(label(subtitle, "muted", True))
        self.status = label("", "muted")
        self.status.setMinimumWidth(1)

    def row(self, *widgets):
        r = QHBoxLayout()
        r.setSpacing(10)
        for w in widgets:
            r.addStretch() if w is None else r.addWidget(w)
        self.box.addLayout(r)

    def set_busy(self, busy):
        pass

    def run(self, fn, done):
        if self.worker:
            return
        self.worker = Worker(fn, self)
        self.worker.progress.connect(self.show_progress)
        self.worker.done.connect(lambda result: self._finish(done, result))
        self.worker.failed.connect(lambda msg: self._finish(self.status.setText, f"Eroare: {msg}"))
        self.set_busy(True)
        self.worker.start()

    def show_progress(self, text):
        width = max(200, self.width() - 120)
        self.status.setText(self.status.fontMetrics().elidedText(text, Qt.ElideMiddle, width))

    def _finish(self, callback, value):
        worker, self.worker = self.worker, None
        worker.wait()
        worker.deleteLater()
        self.set_busy(False)
        callback(value)

    def stop(self):
        if self.worker:
            self.worker.requestInterruption()
            self.status.setText("Se oprește…")

    def activated(self):
        pass


class UninstallPage(Page):
    """Pornește dezinstalatorul, așteaptă să termine, apoi se ocupă de resturi."""

    def __init__(self, title, subtitle):
        super().__init__(title, subtitle)
        self.pending = None
        self.poll = QTimer(self)
        self.poll.setInterval(2000)
        self.poll.timeout.connect(self.check_uninstalled)

    def begin_uninstall(self, app):
        if not ask(self, "Dezinstalare", f"Pornești dezinstalarea pentru {app.name}?\n\n"
                   "Se deschide dezinstalatorul oficial al programului.", "Dezinstalează"):
            return
        folder = system.app_folder(app, climb=False)
        # după dezinstalare legătura dintre program și intrare nu se mai poate afla
        entries = system.startup_of(app)
        if not system.run_uninstaller(app):
            self.status.setText("Dezinstalatorul nu a putut fi pornit.")
            return
        self.pending = (app, folder, entries, time.monotonic() + 1800)
        self.poll.start()
        self.status.setText(f"Se așteaptă dezinstalarea pentru {app.name}…")

    def check_uninstalled(self):
        app, folder, entries, deadline = self.pending
        if not system.is_installed(app):
            self.poll.stop()
            # unele dezinstalatoare mai șterg fișiere câteva secunde după ce dispar din registru
            QTimer.singleShot(3000, lambda: self.after_uninstall(app, folder, entries))
        elif time.monotonic() > deadline:
            self.poll.stop()

    def drop_startup(self, item, done, tries=50):
        """Scoate intrarea din pornirea automată, la nevoie cu permisiunea Windows; done(eroare)."""
        if junk.is_admin() or not item.needs_admin:
            try:
                system.remove_startup(item, system.BACKUPS)
                done(None)
            except OSError as e:
                done(e.strerror or "eroare")
            return
        if not system.request_startup(item, "remove"):
            done("permisiunea a fost refuzată")
            return

        def check(left):
            if not system.startup_exists(item):
                done(None)
            elif left:
                QTimer.singleShot(200, lambda: check(left - 1))
            else:
                done("intrarea e tot acolo")
        check(tries)

    def after_uninstall(self, app, folder, entries):
        note = f"{app.name} a fost dezinstalat."
        if folder and os.path.isdir(folder) and system.leftover_folder(app) == folder:
            size = system.folder_size(folder)
            if ask(self, "Resturi", f"{app.name} a fost dezinstalat, dar folderul lui a rămas:\n\n"
                   f"{folder}\n{human(size)}\n\nÎl muți în Coș?", "Mută în Coș"):
                files.trash_path(folder)
                note += (" Folderul rămas nu a putut fi mutat complet; reîncearcă după repornire."
                         if os.path.isdir(folder) else " Folderul rămas e în Coș.")
        left = [i for i in entries if system.startup_exists(i) and system.startup_orphan(i)]
        if left:
            self.delete_dead(left, note + " ")
            return
        self.activated()
        self.status.setText(note)

    def delete_dead(self, items, note=""):
        """Scoate liniile programelor dispărute și mută în Coș folderele rămase de la ele."""
        def work(progress, cancelled):
            progress("Caut resturi pe disc…")
            return [(f, system.folder_size(f, cancelled)) for f in leftovers.find_for(items)]

        def found(folders):
            chosen = choose_leftovers(self, items, folders)
            if chosen is None:
                self.activated()
                self.status.setText(note + "Nu s-a șters nimic din listă.")
                return
            self.status.setText("Se șterge…")
            self.run(lambda p, c: leftovers.purge(items, chosen), lambda left: finished(chosen, *left))

        def finished(chosen, entries, folders, refused):
            text = note + f"Linii scoase: {len(items) - len(entries)} din {len(items)}."
            if chosen:
                text += f" Foldere mutate în Coș: {len(chosen) - len(folders)} din {len(chosen)}."
            if refused:
                text += " Permisiunea a fost refuzată."
            elif folders:
                text += " Rămase: " + ", ".join(folders)
            self.activated()
            self.status.setText(text)
        self.run(work, found)


class HomePage(Page):
    def __init__(self, go_clean):
        super().__init__("Stare sistem", "Spațiul de pe discuri și încărcarea calculatorului.")
        self.grid = QGridLayout()
        self.grid.setSpacing(12)
        self.box.addLayout(self.grid)
        self.cards = {}
        self.row(button("Caută fișiere inutile", go_clean, True), None)
        self.box.addStretch()
        psutil.cpu_percent()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(2000)
        self.refresh()

    def card(self, key, title, percent, detail):
        if key not in self.cards:
            frame = QFrame()
            frame.setObjectName("card")
            v = QVBoxLayout(frame)
            v.setContentsMargins(18, 16, 18, 16)
            bar = QProgressBar()
            bar.setTextVisible(False)
            info = label("", "muted")
            v.addWidget(label(title, "cardTitle"))
            v.addWidget(bar)
            v.addWidget(info)
            n = len(self.cards)
            self.grid.addWidget(frame, n // 2, n % 2)
            self.cards[key] = (bar, info)
        bar, info = self.cards[key]
        bar.setValue(int(percent))
        level = "high" if percent >= 90 else "normal"
        if bar.property("level") != level:
            bar.setProperty("level", level)
            bar.style().unpolish(bar)
            bar.style().polish(bar)
        info.setText(detail)

    def refresh(self):
        if self.cards and not self.isVisible():
            return
        cpu, mem = psutil.cpu_percent(), psutil.virtual_memory()
        self.card("cpu", "Procesor", cpu, f"{cpu:.0f}% folosit")
        self.card("ram", "Memorie", mem.percent, f"{human(mem.total - mem.available)} din {human(mem.total)}")
        for dev, used, total, free in system.drives():
            self.card(dev, f"Disc {dev}", used * 100 / total if total else 0,
                      f"{human(free)} liberi din {human(total)}")


class JunkPage(Page):
    def __init__(self):
        super().__init__("Curățare", "Bifează discurile și scanează. Scanarea nu șterge nimic: alegi din listă, apoi confirmi.")
        self.admin = junk.is_admin()
        self.total = label("Nescanat", "total")
        self.scan_btn = button("Scanează", self.scan, True)
        self.stop_btn = button("Oprește", self.stop)
        self.clean_btn = button("Curăță", self.clean, True)
        self.drives = DriveBar()
        self.drives.changed.connect(self.drives_changed)
        self.row(self.total, None, self.stop_btn, self.scan_btn, self.clean_btn)
        self.box.addWidget(self.drives)
        self.tree = make_tree(["Categorie", "Detalii", "Fișiere", "Dimensiune"], [290, 200, 80, 110], 1)
        self.tree.itemChanged.connect(self.update_total)
        self.tree.itemDoubleClicked.connect(self.open_folder)
        self.box.addWidget(self.tree)
        self.box.addWidget(self.status)
        self.results = {}
        self.choices = {}
        self.categories = self.all_categories = junk.build_categories()
        self.fill()
        self.set_busy(False)
        self.status.setText("Alege cel puțin un disc.")

    def drives_changed(self):
        """Rezultatele vechi nu mai corespund selecției, deci se golesc."""
        self.results = {}
        self.categories = self.all_categories
        self.fill()
        self.total.setText("Nescanat")
        self.set_busy(False)
        chosen = self.drives.selected()
        self.status.setText(f"Apasă Scanează pentru {', '.join(chosen)}" if chosen
                            else "Alege cel puțin un disc.")

    def fill(self):
        self.tree.blockSignals(True)
        self.tree.clear()
        groups = {}
        for cat in self.categories:
            if cat.group not in groups:
                g = QTreeWidgetItem(self.tree, [cat.group])
                f = g.font(0)
                f.setBold(True)
                g.setFont(0, f)
                g.setExpanded(True)
                groups[cat.group] = g
            res = self.results.get(cat.key)
            item = QTreeWidgetItem(groups[cat.group], [
                cat.name, cat.description,
                f"{res.count:,}".replace(",", ".") if res else "–", human(res.size) if res else "–"])
            item.setData(0, ROLE, cat.key)
            item.setToolTip(0, cat.name)
            item.setToolTip(1, cat.description)
            for col in (2, 3):
                item.setTextAlignment(col, Qt.AlignRight | Qt.AlignVCenter)
            if cat.needs_admin and not self.admin:
                item.setText(1, "Necesită pornire ca administrator")
                item.setCheckState(0, Qt.Unchecked)
                item.setDisabled(True)
            else:
                on = self.choices.get(cat.key, cat.selected)
                item.setCheckState(0, Qt.Checked if on else Qt.Unchecked)
        self.tree.blockSignals(False)
        self.update_total()

    def items(self):
        for i in range(self.tree.topLevelItemCount()):
            g = self.tree.topLevelItem(i)
            for j in range(g.childCount()):
                yield g.child(j)

    def chosen(self):
        keys = [i.data(0, ROLE) for i in self.items() if i.checkState(0) == Qt.Checked]
        return [self.results[k] for k in keys if k in self.results and self.results[k].count]

    def update_total(self, *_):
        for i in self.items():
            if not i.isDisabled():
                self.choices[i.data(0, ROLE)] = i.checkState(0) == Qt.Checked
        chosen = self.chosen()
        if self.results:
            self.total.setText(f"{human(sum(r.size for r in chosen))} de eliberat")
        self.clean_btn.setEnabled(bool(chosen) and self.worker is None)

    def set_busy(self, busy):
        self.scan_btn.setEnabled(not busy and bool(self.drives.selected()))
        self.drives.setEnabled(not busy)
        self.stop_btn.setVisible(busy)
        self.tree.setEnabled(not busy)
        self.clean_btn.setEnabled(not busy and bool(self.chosen()))

    def open_folder(self, item):
        cat = next((c for c in self.categories if c.key == item.data(0, ROLE)), None)
        for root in cat.roots if cat else []:
            if os.path.isdir(root.path):
                os.startfile(root.path)
                return

    def scan(self, message=None):
        drives = self.drives.selected()
        if not drives:
            self.status.setText("Alege cel puțin un disc.")
            return

        def work(progress, cancelled):
            progress("Caut foldere")
            every = junk.build_categories()
            cats = junk.for_drives(every, drives)
            return every, cats, junk.scan([c for c in cats if self.admin or not c.needs_admin],
                                          progress, cancelled)

        def done(found):
            self.all_categories, self.categories, results = found
            self.results = {r.category.key: r for r in results}
            self.fill()
            self.status.setText(message or f"Găsite {human(sum(r.size for r in results))} pe {', '.join(drives)}")

        self.run(work, done)

    def clean(self):
        chosen = self.chosen()
        if not chosen:
            return
        names = "\n".join(f"  •  {r.category.name}: {human(r.size)}" for r in chosen)
        if not ask(self, "Curățare", f"Se șterg definitiv, fără trecere prin Coș:\n\n{names}\n\n"
                   "Fișierele aflate în uz sunt sărite.", "Șterge definitiv"):
            return

        def done(out):
            text = f"Eliberat {human(out.freed)} ({out.deleted} fișiere). Sărite: {out.skipped}."
            self.scan(" ".join([text] + out.notes))

        self.run(lambda p, c: junk.clean(chosen, p, c), done)


class FilePage(Page):
    """Bază comună pentru fișiere mari și duplicate."""

    def __init__(self, title, subtitle, sizes, default):
        super().__init__(title, subtitle)
        self.drives = DriveBar()
        self.drives.changed.connect(self.drives_changed)
        self.folder = QLineEdit()
        self.folder.setPlaceholderText("Sau caută doar într-un folder")
        self.folder.textChanged.connect(self.folder_changed)
        self.size = QComboBox()
        for mb in sizes:
            self.size.addItem(f"peste {mb} MB", mb << 20)
        self.size.setCurrentIndex(sizes.index(default))
        self.scan_btn = button("Scanează", self.scan, True)
        self.stop_btn = button("Oprește", self.stop)
        self.trash_btn = button("Mută în Coș", self.trash)
        self.browse_btn = button("Alege folder…", self.browse)
        self.box.addWidget(self.drives)
        self.row(self.folder, self.browse_btn, self.size, self.scan_btn, self.stop_btn)
        self.tree = make_tree(["Fișier", "Dimensiune", "Modificat"], [400, 110, 120])
        self.tree.itemChanged.connect(self.update_selection)
        self.tree.itemDoubleClicked.connect(self.reveal)
        self.box.addWidget(self.tree)
        self.row(self.status, None, self.trash_btn)
        self.set_busy(False)
        self.status.setText("Alege discuri sau un folder. Folderele de sistem și AppData sunt excluse.")

    def drives_changed(self):
        if self.drives.selected():
            self.folder.clear()
        self.set_busy(False)

    def folder_changed(self, text):
        if text.strip():
            self.drives.clear()
        self.set_busy(False)

    def targets(self):
        folder = self.folder.text().strip()
        return [folder] if folder else [d + "\\" for d in self.drives.selected()]

    def browse(self):
        path = QFileDialog.getExistingDirectory(self, "Alege folderul", self.folder.text())
        if path:
            self.folder.setText(os.path.normpath(path))

    def set_busy(self, busy):
        for w in (self.drives, self.folder, self.browse_btn, self.size, self.tree):
            w.setEnabled(not busy)
        self.scan_btn.setEnabled(not busy and bool(self.targets()))
        self.stop_btn.setVisible(busy)
        self.trash_btn.setEnabled(not busy and bool(self.checked()))

    def file_item(self, parent, f):
        item = Row(parent, [f.path, human(f.size), time.strftime("%d.%m.%Y", time.localtime(f.mtime))])
        item.setData(0, ROLE, f)
        item.setData(1, SORT, f.size)
        item.setData(2, SORT, f.mtime)
        item.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
        item.setToolTip(0, f.path)
        item.setCheckState(0, Qt.Unchecked)
        return item

    def file_items(self):
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            if top.data(0, ROLE):
                yield top
            for j in range(top.childCount()):
                yield top.child(j)

    def checked(self):
        return [i.data(0, ROLE) for i in self.file_items() if i.checkState(0) == Qt.Checked]

    def update_selection(self, *_):
        chosen = self.checked()
        self.trash_btn.setEnabled(bool(chosen) and self.worker is None)
        self.status.setText(f"{len(chosen)} selectate, {human(sum(f.size for f in chosen))}")

    def reveal(self, item):
        f = item.data(0, ROLE)
        if f:
            subprocess.Popen(f'explorer /select,"{f.path}"')

    def scan(self):
        folders = self.targets()
        if not folders:
            self.status.setText("Alege cel puțin un disc sau un folder.")
            return
        if not all(os.path.isdir(f) for f in folders):
            self.status.setText("Folderul nu există.")
            return
        size = self.size.currentData()
        self.run(lambda p, c: self.search(folders, size, p, c), self.show_results)

    def to_delete(self):
        return self.checked()

    def trash(self):
        chosen = self.to_delete()
        if not chosen:
            self.status.setText("Nimic de mutat: în fiecare grup trebuie să rămână o copie neschimbată.")
            return
        if not ask(self, "Mută în Coș", f"Muți în Coș {len(chosen)} fișiere "
                   f"({human(sum(f.size for f in chosen))})?", "Mută în Coș"):
            return

        def done(out):
            freed, moved, failed = out
            self.remove_missing()
            self.status.setText(f"Mutate în Coș: {moved} ({human(freed)}). Rămase: {failed}. "
                                "Spațiul se eliberează când golești Coșul.")

        self.run(lambda p, c: files.move_to_trash(chosen), done)

    def remove_missing(self):
        self.tree.blockSignals(True)
        for item in list(self.file_items()):
            if not os.path.exists(item.data(0, ROLE).path):
                parent = item.parent() or self.tree.invisibleRootItem()
                parent.removeChild(item)
        self.tree.blockSignals(False)
        self.trash_btn.setEnabled(bool(self.checked()))


class LargePage(FilePage):
    def __init__(self):
        super().__init__("Fișiere mari", "Cele mai mari 500 de fișiere de pe discurile alese.",
                         [50, 100, 500, 1000], 100)
        self.tree.setRootIsDecorated(False)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(1, Qt.DescendingOrder)

    def search(self, folders, size, progress, cancelled):
        return files.find_large(folders, size, progress=progress, cancelled=cancelled)

    def show_results(self, found):
        self.tree.blockSignals(True)
        self.tree.setSortingEnabled(False)
        self.tree.clear()
        for f in found:
            self.file_item(self.tree, f)
        self.tree.setSortingEnabled(True)
        self.tree.blockSignals(False)
        self.status.setText(f"{len(found)} fișiere, {human(sum(f.size for f in found))} în total."
                            if found else "Niciun fișier peste limita aleasă.")


class DuplicatePage(FilePage):
    def __init__(self):
        super().__init__("Duplicate", "Fișiere cu conținut identic. Din fiecare grup rămâne mereu o copie.",
                         [1, 10, 100], 1)
        self.groups = []
        self.pick_btn = button("Bifează copiile mai noi", self.pick)
        self.box.itemAt(self.box.count() - 1).layout().insertWidget(2, self.pick_btn)

    def search(self, folders, size, progress, cancelled):
        return files.find_duplicates(folders, size, progress, cancelled)

    def show_results(self, groups):
        self.groups = groups
        self.tree.blockSignals(True)
        self.tree.clear()
        for g in groups:
            top = QTreeWidgetItem(self.tree, [f"{os.path.basename(g[0].path)}  ({len(g)} copii)",
                                              human(g[0].size)])
            top.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
            for f in g:
                self.file_item(top, f)
            top.setExpanded(True)
        self.tree.blockSignals(False)
        waste = sum(g[0].size * (len(g) - 1) for g in groups)
        self.status.setText(f"{len(groups)} grupuri, {human(waste)} recuperabili."
                            if groups else "Niciun duplicat găsit.")

    def pick(self):
        self.tree.blockSignals(True)
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            for j in range(top.childCount()):
                top.child(j).setCheckState(0, Qt.Checked if j else Qt.Unchecked)
        self.tree.blockSignals(False)
        self.update_selection()

    def to_delete(self):
        return files.safe_duplicates(self.groups, {f.path for f in self.checked()})


class StartupPage(UninstallPage):
    def __init__(self):
        super().__init__("Pornire automată", "Debifează ce nu vrei să pornească odată cu Windows. "
                         "Click dreapta pentru dezinstalare.")
        self.tree = make_tree(["Program", "Comandă", "Sursă"], [240, 300, 190], 1)
        self.tree.setRootIsDecorated(False)
        self.tree.itemChanged.connect(self.toggle)
        self.tree.itemSelectionChanged.connect(self.update_buttons)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.menu)
        self.dead_btn = button("Șterge liniile moarte", lambda: self.delete_dead(self.dead))
        self.dead = []
        self.row(self.dead_btn, None, button("Reîncarcă", self.activated))
        self.box.addWidget(self.tree)
        self.uninstall_btn = button("Dezinstalează", self.uninstall, True)
        self.remove_btn = button("Scoate din listă", self.remove)
        self.folder_btn = button("Deschide folderul", self.open_folder)
        self.row(self.uninstall_btn, self.remove_btn, self.folder_btn, None)
        self.box.addWidget(self.status)
        self.apps = []
        self.update_buttons()

    def current(self):
        rows = self.tree.selectedItems()
        return rows[0].data(0, ROLE) if rows else None

    def allowed(self, item):
        return junk.is_admin() or not item.needs_admin

    def update_buttons(self):
        item = self.current()
        app = system.find_app(item, self.apps) if item else None
        dead = bool(item) and system.startup_orphan(item)
        term = self.search_term(item) if item and not app and not dead else None
        self.uninstall_btn.setText("Șterge linia și resturile" if dead
                                   else "Caută în Aplicații" if term else "Dezinstalează")
        self.uninstall_btn.setEnabled(bool(app or dead or term))
        self.remove_btn.setEnabled(bool(item))
        self.remove_btn.setToolTip("Windows îți cere permisiunea" if item and not self.allowed(item) else "")
        self.folder_btn.setEnabled(bool(item) and os.path.exists(system.startup_target(item)))
        if item and app:
            self.status.setText(f"{item.name} aparține de: {app.name}")
        elif dead:
            self.status.setText(f"{item.name}: programul nu mai există pe disc. Poți șterge linia și resturile.")
        elif term:
            self.status.setText(f"{item.name} nu are dezinstalator propriu; ține probabil de un program {term}.")
        elif item:
            self.status.setText(f"{item.name}: nu i-am găsit dezinstalatorul. "
                                "Caută programul în Aplicații sau scoate-l doar din listă.")

    def search_term(self, item):
        """Producătorul din cale, dacă are aplicații instalate (Adobe, Java)."""
        parts = system.startup_target(item).split("\\")
        for i, part in enumerate(parts[:-2]):
            if part.lower() in ("common files", "program files", "program files (x86)"):
                term = parts[i + 1]
                if term.lower() != "common files" and any(
                        term.lower() in f"{a.name} {a.publisher}".lower() for a in self.apps):
                    return term
        return None

    def set_busy(self, busy):
        for w in (self.tree, self.uninstall_btn, self.remove_btn, self.folder_btn, self.dead_btn):
            w.setEnabled(not busy)

    def menu(self, pos):
        row = self.tree.itemAt(pos)
        if not row:
            return
        self.tree.setCurrentItem(row)
        m = QMenu(self)
        for b in (self.uninstall_btn, self.remove_btn, self.folder_btn):
            m.addAction(b.text(), b.click).setEnabled(b.isEnabled())
        m.exec_(self.tree.viewport().mapToGlobal(pos))

    def uninstall(self):
        item = self.current()
        app = system.find_app(item, self.apps) if item else None
        if app:
            self.begin_uninstall(app)
        elif item and system.startup_orphan(item):
            self.delete_dead([item])
        elif item and (term := self.search_term(item)):
            window = self.window()
            window.pages[5].filter.setText(term)
            window.go(5)

    def remove(self):
        item = self.current()
        if not item or not ask(self, "Scoate din listă", f"Scoți {item.name} din pornirea automată?\n\n"
                               + ("Programul nu mai există pe disc. " if system.startup_orphan(item)
                                  else "Programul rămâne pe disc. ") +
                               ("O copie a intrării se salvează în folderul copii_pornire."
                                if item.kind else "Scurtătura se mută în Coș."), "Scoate"):
            return

        def done(error):
            self.activated()
            self.status.setText(f"{item.name} nu a putut fi scos: {error}." if error
                                else f"{item.name} a fost scos din pornirea automată.")
        self.status.setText(f"{item.name}: se scoate…")
        self.drop_startup(item, done)

    def open_folder(self):
        item = self.current()
        if item:
            subprocess.Popen(f'explorer /select,"{system.startup_target(item)}"')

    def activated(self):
        self.tree.blockSignals(True)
        self.tree.clear()
        items = system.list_startup()
        self.apps = system.list_apps()
        admin = junk.is_admin()
        for it in items:
            row = QTreeWidgetItem(self.tree, [it.name, it.command, it.source])
            row.setData(0, ROLE, it)
            row.setToolTip(1, it.command)
            if system.startup_orphan(it):
                row.setText(1, "Programul nu mai există: " + it.command)
                row.setForeground(1, QColor("#b3402a"))
            row.setCheckState(0, Qt.Checked if it.enabled else Qt.Unchecked)
            if it.needs_admin and not admin:
                row.setToolTip(0, "La bifare, Windows îți cere permisiunea")
        self.dead = [i for i in items if system.startup_orphan(i)]
        self.dead_btn.setText(f"Șterge toate liniile moarte ({len(self.dead)})")
        self.dead_btn.setVisible(bool(self.dead))
        self.tree.setEnabled(True)
        self.dead_btn.setEnabled(True)
        self.tree.blockSignals(False)
        self.update_buttons()
        text = f"{sum(i.enabled for i in items)} active din {len(items)}."
        if not admin:
            text += " Pentru „Toți utilizatorii”, Windows îți cere permisiunea."
        self.status.setText(text)

    def confirm_toggle(self, item, want, tries):
        """Procesul cu drepturi de administrator durează puțin; citim rezultatul din registru."""
        ok = system.startup_enabled(item) == want
        if not ok and tries:
            QTimer.singleShot(200, lambda: self.confirm_toggle(item, want, tries - 1))
            return
        self.activated()
        self.status.setText(f"{item.name}: {'activat' if want else 'dezactivat'}." if ok
                            else f"{item.name} nu a putut fi modificat.")

    def toggle(self, row):
        item = row.data(0, ROLE)
        want = row.checkState(0) == Qt.Checked
        if want == item.enabled:
            return
        if not self.allowed(item):
            if system.request_startup(item, want):
                self.status.setText(f"{item.name}: se aplică…")
                self.confirm_toggle(item, want, 50)
            else:
                self.activated()
                self.status.setText(f"{item.name}: permisiunea a fost refuzată, nimic nu s-a schimbat.")
            return
        try:
            system.set_startup(item, want)
            self.status.setText(f"{item.name}: {'activat' if want else 'dezactivat'}.")
        except OSError as e:
            self.activated()
            self.status.setText(f"{item.name} nu a putut fi modificat: {e.strerror}")


class AppsPage(UninstallPage):
    def __init__(self):
        super().__init__("Aplicații", "Pornește dezinstalatorul oficial al aplicației selectate. Mărimile cu ≈ sunt calculate din folderul programului.")
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Caută aplicație sau producător")
        self.filter.textChanged.connect(self.apply_filter)
        self.remove_btn = button("Dezinstalează", self.uninstall, True)
        self.remove_btn.setEnabled(False)
        self.row(self.filter, button("Reîncarcă", self.activated), self.remove_btn)
        self.tree = make_tree(["Nume", "Versiune", "Producător", "Dimensiune", "Instalat"],
                              [300, 120, 170, 115, 100])
        self.tree.setRootIsDecorated(False)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(0, Qt.AscendingOrder)
        self.tree.itemSelectionChanged.connect(
            lambda: self.remove_btn.setEnabled(bool(self.tree.selectedItems())))
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.menu)
        self.tree.held.connect(self.show_location)
        self.box.addWidget(self.tree)
        self.box.addWidget(self.status)

    def show_location(self, row, pos):
        text = system.app_location(row.data(0, ROLE)) or "Locația nu este cunoscută"
        self.status.setText(text)
        QToolTip.showText(pos, text, self.tree, self.tree.rect(), 15000)

    def copy_location(self, folder):
        QApplication.clipboard().setText(folder)
        self.status.setText(f"Copiat: {folder}")

    def activated(self):
        apps = system.list_apps()
        self.tree.setSortingEnabled(False)
        self.tree.clear()
        for a in apps:
            row = Row(self.tree, [a.name, a.version, a.publisher, human(a.size) if a.size else "", a.installed])
            row.setData(0, ROLE, a)
            row.setData(3, SORT, a.size)
            row.setToolTip(0, a.name)
            row.setTextAlignment(3, Qt.AlignRight | Qt.AlignVCenter)
        self.tree.setSortingEnabled(True)
        self.apply_filter()
        self.status.setText(f"{len(apps)} aplicații instalate. Se calculează mărimile lipsă…")
        self.run(lambda p, c: system.missing_sizes(apps, c), self.show_sizes)

    def show_sizes(self, sizes):
        self.tree.setSortingEnabled(False)
        unknown = 0
        for i in range(self.tree.topLevelItemCount()):
            row = self.tree.topLevelItem(i)
            app = row.data(0, ROLE)
            size = sizes.get((app.name, app.version))
            if size:
                row.setText(3, "≈ " + human(size))
                row.setData(3, SORT, size)
                row.setToolTip(3, system.app_folder(app))
            elif not app.size:
                unknown += 1
                row.setToolTip(3, "Programul nu declară mărimea, iar folderul lui nu e cunoscut")
        self.tree.setSortingEnabled(True)
        self.status.setText(f"{self.tree.topLevelItemCount()} aplicații instalate, "
                            f"{unknown} cu mărime necunoscută.")

    def menu(self, pos):
        row = self.tree.itemAt(pos)
        if not row:
            return
        self.tree.setCurrentItem(row)
        self.build_menu(row).exec_(self.tree.viewport().mapToGlobal(pos))

    def build_menu(self, row):
        folder = system.app_location(row.data(0, ROLE))
        m = QMenu(self)
        m.addAction("Deschide locația" if folder else "Locație necunoscută",
                    lambda: os.startfile(folder)).setEnabled(bool(folder))
        m.addAction("Copiază locația", lambda: self.copy_location(folder)).setEnabled(bool(folder))
        m.addSeparator()
        m.addAction("Dezinstalează", self.uninstall)
        return m

    def apply_filter(self, *_):
        q = self.filter.text().lower()
        for i in range(self.tree.topLevelItemCount()):
            row = self.tree.topLevelItem(i)
            hide = q not in (row.text(0) + " " + row.text(2)).lower()
            row.setHidden(hide)
            if hide:
                row.setSelected(False)

    def uninstall(self):
        rows = self.tree.selectedItems()
        if not rows:
            return
        self.begin_uninstall(rows[0].data(0, ROLE))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Clean")
        self.resize(1180, 740)
        self.setMinimumSize(900, 560)
        self.setStyleSheet(QSS)

        side = QWidget()
        side.setObjectName("sidebar")
        side.setAttribute(Qt.WA_StyledBackground)
        side.setFixedWidth(210)
        nav = QVBoxLayout(side)
        nav.setContentsMargins(0, 0, 0, 14)
        nav.setSpacing(0)
        nav.addWidget(label("Clean", "brand"))

        self.stack = QStackedWidget()
        self.buttons = QButtonGroup(self)
        pages = [("Stare sistem", HomePage(lambda: self.start_scan())), ("Curățare", JunkPage()),
                 ("Fișiere mari", LargePage()), ("Duplicate", DuplicatePage()),
                 ("Pornire automată", StartupPage()), ("Aplicații", AppsPage())]
        self.pages = [p for _, p in pages]
        for i, (name, page) in enumerate(pages):
            self.stack.addWidget(page)
            b = QPushButton(name)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.buttons.addButton(b, i)
            nav.addWidget(b)
        self.buttons.buttonClicked[int].connect(self.go)
        nav.addStretch()
        if junk.is_admin():
            nav.addWidget(label("Rulează ca administrator", "adminNote"))
        else:
            nav.addWidget(button("Mod administrator", self.elevate))

        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(side)
        layout.addWidget(self.stack)
        self.setCentralWidget(central)
        self.go(0)

    def go(self, index):
        self.buttons.button(index).setChecked(True)
        self.stack.setCurrentIndex(index)
        self.pages[index].activated()

    def start_scan(self):
        """Deschide Curățare; scanează direct doar dacă sunt deja bifate discuri."""
        self.go(1)
        self.pages[1].scan()

    def elevate(self):
        if system.restart_as_admin():
            self.close()

    def closeEvent(self, event):
        for p in self.pages:
            if p.worker:
                p.worker.requestInterruption()
                p.worker.wait()
        event.accept()
