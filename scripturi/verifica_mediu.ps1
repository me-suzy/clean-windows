# Verifica versiunea de Python si pachetele instalate
py -0p
python --version
python -c "import tkinter;print('tk',tkinter.TkVersion)"
python -m pip list 2>$null | Select-String 'psutil|customtkinter|PySide6|PyQt|send2trash|pytest|pyinstaller|pillow'
