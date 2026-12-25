#!/bin/bash
# Toate verificarile, in paralel: teste, capturi, dezinstalarea unui program fals, bifele, pagina Aplicatii
cd "$(dirname "$0")/.." || exit 1
export PYTHONIOENCODING=utf-8
python -m pytest -q & a=$!
python scripturi/capturi.py & b=$!
python scripturi/test_dezinstalare.py & c=$!
python scripturi/test_bife.py & d=$!
python scripturi/test_aplicatii.py & e=$!
python scripturi/test_resturi.py & f=$!
python scripturi/test_progres.py & g=$!
python scripturi/test_disc.py & h=$!
r=0
for p in $a $b $c $d $e $f $g $h; do wait $p || r=1; done
[ $r = 0 ] && echo "TOTUL E IN REGULA" || echo "EXISTA ERORI"
exit $r
