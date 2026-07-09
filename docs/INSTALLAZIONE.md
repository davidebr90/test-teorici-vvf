# Installazione e pubblicazione

La piattaforma è un **sito completamente statico**: HTML, CSS, JavaScript e un
file dati (`web/data/banks.js`). Non servono database, backend, PHP o processi
di build. Pubblicare significa semplicemente **servire il contenuto della
cartella `web/`** con un qualsiasi web server.

## 1. GitHub Pages (gratuito, consigliato)

Il repository include già il workflow
[`.github/workflows/pages.yml`](../.github/workflows/pages.yml): a ogni push
su `main` la cartella `web/` viene pubblicata automaticamente su

```
https://davidebr90.github.io/test-teorici-vvf/
```

Se fai un fork, attiva Pages così: **Settings → Pages → Source: GitHub
Actions**. Nessun'altra configurazione: i percorsi dell'app sono tutti
relativi, quindi funziona anche sotto sotto-cartella.

## 2. Hosting condiviso (Aruba, Netsons, SiteGround, hosting PHP…)

Qualsiasi hosting che serva file statici va bene, incluso un normale hosting
PHP/Linux:

1. carica **il contenuto della cartella `web/`** nella document root
   (`public_html/`, `www/` o una sottocartella);
2. fine. Nessuna configurazione necessaria.

Consiglio: servi il sito in **HTTPS** (oggi è gratis con Let's Encrypt su
quasi tutti gli hosting) — è richiesto per il funzionamento offline (service
worker) e per l'installazione come app.

## 3. VPS con nginx

```bash
# copia i file
sudo mkdir -p /var/www/test-teorici-vvf
sudo rsync -a web/ /var/www/test-teorici-vvf/

# /etc/nginx/sites-available/test-teorici-vvf
server {
    listen 80;
    server_name quiz.tuodominio.it;
    root /var/www/test-teorici-vvf;
    index index.html;

    # cache lunga per dati e immagini, breve per l'app shell
    location ~* \.(js|webp|jpg|png)$ { expires 7d; }
    location / { try_files $uri $uri/ =404; }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/test-teorici-vvf /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
# HTTPS con certbot
sudo certbot --nginx -d quiz.tuodominio.it
```

## 4. VPS con Apache

```bash
sudo rsync -a web/ /var/www/html/quiz/
# raggiungibile su http://server/quiz/ — nessun .htaccess necessario
```

## 5. Altri servizi gratuiti

- **Cloudflare Pages** / **Netlify** / **Vercel**: collega il repository e
  imposta come directory di pubblicazione `web` (nessun comando di build).

## Test locale

```bash
python -m http.server 8641 --directory web
# oppure: npx serve web
```

Aprire `web/index.html` con doppio click funziona per studiare, ma il service
worker (offline/PWA) richiede il protocollo HTTP/HTTPS.

## Aggiornare i quesiti

I dati dell'app sono generati dagli script in `scraper/` — vedi
[ARCHITETTURA.md](ARCHITETTURA.md). Dopo una rigenerazione basta ricaricare
`web/data/banks.js` sul server (o fare push su `main` con GitHub Pages).
