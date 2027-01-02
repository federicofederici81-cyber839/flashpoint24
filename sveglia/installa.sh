#!/usr/bin/env bash
# Sveglia di WorldVector: ogni 30 minuti chiede a GitHub di avviare l'aggiornamento.
# Usa un utente separato e una chiave che vale solo per questo progetto. Non tocca altro sul server.
# Per toglierla:  sudo bash installa.sh togli
set -euo pipefail
U=worldvector; B=/opt/worldvector; C=/etc/cron.d/worldvector
[ "$(id -u)" = 0 ] || { echo "Serve l'utente root: rilancia con sudo."; exit 1; }
if [ "${1:-}" = togli ]; then
  rm -f "$C" "$B/chiave" "$B/sveglia.sh" "$B/registro.txt"; rmdir "$B" 2>/dev/null || true; userdel "$U" 2>/dev/null || true
  echo "Sveglia rimossa. Ricorda di cancellare anche la chiave su GitHub."; exit 0
fi
for p in curl crontab; do command -v $p >/dev/null || { echo "Manca $p: fermo qui, non ho cambiato nulla."; exit 1; }; done
echo "Incolla la chiave GitHub e premi Invio (per sicurezza non vedrai comparire nulla):"
read -rs K < /dev/tty; echo; K=$(printf %s "$K" | tr -d '[:space:]')
[[ "$K" =~ ^github_pat_[A-Za-z0-9_]{30,}$ ]] || { echo "Non sembra la chiave giusta: deve iniziare con github_pat_. Non ho cambiato nulla: rilancia il comando."; exit 1; }
id "$U" >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin "$U"
install -d -o "$U" -g "$U" -m 700 "$B"
cat > "$B/sveglia.sh" <<'S'
#!/usr/bin/env bash
# la chiave passa a curl da un file riservato, cosi' non compare nell'elenco dei processi
cd /opt/worldvector || exit 1
r=$(curl -sS -m 40 --retry 2 -o /dev/null -w '%{http_code}' -X POST -H @chiave -H 'Accept: application/vnd.github+json' \
  -d '{"ref":"main"}' https://api.github.com/repos/federicofederici81-cyber839/flashpoint24/actions/workflows/aggiorna.yml/dispatches 2>/dev/null)
case "$r" in 2??) e="ok";; 401) e="ERRORE: chiave scaduta o sbagliata";; 403|404) e="ERRORE: la chiave non ha il permesso Actions su flashpoint24";; *) e="ERRORE: GitHub non raggiungibile (codice $r)";; esac
echo "$(date '+%F %T %Z') $e" >> registro.txt; tail -n 300 registro.txt > registro.tmp && mv registro.tmp registro.txt
echo "$e"; [ "$e" = ok ]
S
chmod 755 "$B/sveglia.sh"
( umask 077; printf 'Authorization: Bearer %s\n' "$K" > "$B/chiave" ); chown "$U:$U" "$B/chiave"; unset K
echo "Provo ad avviare un aggiornamento..."
if ! su -s /bin/bash "$U" -c "$B/sveglia.sh"; then
  rm -f "$B/chiave"; echo "Prova non riuscita: ho cancellato la chiave e non ho attivato la sveglia. Mandami la riga qui sopra."; exit 1
fi
printf 'SHELL=/bin/bash\nPATH=/usr/local/bin:/usr/bin:/bin\n0,30 * * * * %s %s/sveglia.sh >/dev/null 2>&1\n' "$U" "$B" > "$C"; chmod 644 "$C"
pgrep -x cron >/dev/null 2>&1 || pgrep -x crond >/dev/null 2>&1 || echo "ATTENZIONE: il servizio cron non risulta acceso. Dimmelo."
echo "FATTO: la sveglia e' attiva, ogni ora ai minuti 00 e 30."
