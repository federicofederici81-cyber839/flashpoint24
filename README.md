# Flashpoint24

Mappa mondiale di eventi, notizie urgenti e allerte. Funziona da sola su GitHub, senza chiavi e senza servizi a pagamento.

- `raccogli.py` legge le fonti di `fonti.json`, riconosce tipo di evento, luogo e vittime dai titoli, unisce le notizie uguali e corregge quelle già presenti.
- `.github/workflows/aggiorna.yml` lo esegue circa ogni 15 minuti e pubblica la cartella `sito`.
- `prove/prova.py` controlla unione, conferme e correzioni senza usare la rete.

Per aggiungere una fonte basta una riga in `fonti.json`: nome, lingua, indirizzo RSS.

Classificazione automatica, non ufficiale. Non usare come sistema di emergenza. Confini: Natural Earth. Città: GeoNames (CC BY 4.0). Paesi: world-countries (ODbL).
