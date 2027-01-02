"""Ferma la pubblicazione se il codice della pagina non e' valido: l'app resta alla versione precedente."""
import re, subprocess, sys, tempfile
from pathlib import Path
s = '\n'.join(re.findall(r'<script[^>]*>(.*?)</script>', (Path(__file__).parent.parent/'sito/index.html').read_text(), re.S))
with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as f: f.write(s)
r = subprocess.run(['node', '--check', f.name], capture_output=True, text=True)
print('pagina valida' if not r.returncode else r.stderr[-600:]); sys.exit(r.returncode)
