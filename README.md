# Clean

Curățare și întreținere pentru Windows 10/11, scrisă în Python (3.12+) cu PyQt5.

## Pornire

    pip install -r requirements.txt
    python main.py

Sau dublu clic pe `Porneste.bat`.

## Structură

- `core/junk.py`: categoriile de fișiere inutile, scanare, ștergere
- `core/files.py`: fișiere mari, duplicate, mutare în Coș
- `core/system.py`: pornire automată, aplicații instalate, discuri
- `core/leftovers.py`: resturile programelor dispărute
- `ui/`: interfața
- `tests/`: teste (`python -m pytest`)
- `scripturi/`: scripturile folosite la dezvoltare și verificare

O categorie nouă se adaugă în `build_categories()` din `core/junk.py`.

## Ce se șterge și cum

- Se scanează doar discurile bifate; la pornire nu e bifat niciunul.
- În **Stare sistem**, dublu clic pe un disc deschide **Curățare** și îl scanează doar pe el.
- **Curățare** șterge definitiv, doar din folderele din `build_categories()`, după confirmare.
- Categoriile din `C:\Windows` cer pornirea ca administrator.
- Nu se ating intenționat `Windows\Installer`, `WinSxS`, `Prefetch`, `Windows.old` și atașamentele Outlook.
- **Fișiere mari** și **Duplicate** mută în Coșul de reciclare.
- **Pornire automată** dezactivează intrarea ca Task Manager, fără să o șteargă.
- Dezinstalarea arată o fereastră de progres, verifică dacă programul chiar a dispărut și caută ce a lăsat în Program Files, ProgramData, AppData și pornirea automată.
- Un program al cărui dezinstalator nu mai există apare cu roșu; Clean îi scoate linia și resturile, cu o copie `.reg` în `copii_pornire`.
- **Șterge linia și resturile** scoate intrările programelor dispărute și mută în Coș folderele lor, după confirmare.
- În **Pornire automată**, Ctrl+clic și Shift+clic selectează mai multe linii pentru ștergere; dezinstalarea merge pe rând.
- **Scoate din listă** salvează intrarea ca fișier `.reg` în `copii_pornire`; dublu clic pe el o pune la loc.
