# Scripturi

Python și PowerShell se rulează direct; fișierele `.sh` au nevoie de Git Bash.

## Verificare

| Script | Ce face |
|---|---|
| `verifica_tot.sh` | Rulează în paralel testele, `capturi.py`, `test_dezinstalare.py`, `test_bife.py`, `test_aplicatii.py`, `test_resturi.py` și `test_progres.py` |
| `ruleaza_teste.ps1` | Testele automate |
| `capturi.py` | Trece prin interfață și salvează capturi în `capturi/` |
| `test_dezinstalare.py` | Dezinstalează din interfață un program fals, creat de script |
| `test_bife.py` | Dă clicuri reale pe bifele din Pornire automată, cu intrări false |
| `test_aplicatii.py` | Trage coloanele și verifică locația programului în pagina Aplicații |
| `test_resturi.py` | Șterge liniile moarte și resturile unui program fals |
| `test_progres.py` | Urmărește dezinstalarea a trei programe false: fără dezinstalator, anulată, lentă |
| `test_disc.py` | Clic și dublu clic pe un disc din Stare sistem; doar scanează |
| `imbina_capturi.py` | Unește capturile într-o imagine |
| `test_lansator.ps1` | Pornește și închide aplicația prin `Porneste.bat` |

Verificările lasă fișiere mici de probă în Coșul de reciclare. Capturile arată programele și fișierele tale.

## Analiză (doar citesc)

| Script | Ce face |
|---|---|
| `raport_scanare.py C: D:` | Ce ar găsi pagina Curățare pe discurile date |
| `masoara_cache.py` | Cele mai mari foldere de date și cache; poate afișa nume de site-uri vizitate |
| `masoara_folder.py FOLDER` | Ce ocupă loc într-un folder |
| `cauta_program.ps1 NUME` | Dezinstalator, foldere, servicii și procese ale unui program |
| `verifica_mediu.ps1` | Versiunea de Python și pachetele |

## Refacere

`creeaza_fisiere_suport.ps1` rescrie `requirements.txt`, `Porneste.bat` și `pytest.ini`.

## Arhivă

Modificările făcute în cod, în ordine. Sunt deja aplicate, iar la o nouă rulare nu mai schimbă nimic:
`ajustari_aplicate.py`, `adauga_categorii.py`, `adauga_discuri.py`, `adauga_marimi.py`,
`adauga_dezinstalare.py`, `corectii_aplicate.py`, `repara_bife.py`, `adauga_locatie.py`,
`adauga_windows_appdata.py`, `lista_in_fundal.py`, `curata_pornirea.py`, `sterge_resturi.py`,
`selectie_multipla.py`, `dezinstalare_completa.py`, `scaneaza_un_disc.py`, `un_singur_clic.py`.
