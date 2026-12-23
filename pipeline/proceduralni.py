"""Procedurální usnesení (program, ověřovatelé, komise). Společné pro pipeline i web.

Bez dalších importů: nasazení webu (`web.yml`) neinstaluje závislosti z requirements.txt."""
import re

PROCEDURALNI = re.compile(
    r"program\w* jednání|ověřovatel|zapisovatel|návrhov\w* komis|volba \w*\s*komis|volba členů \w*\s*komis", re.I)
