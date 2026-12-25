# Restaurant POS, online version

The till as a web app: sell, hold orders, print receipts and kitchen slips, sales report, menu, settings and staff logins. It works on computers, tablets and phones, and runs on Cloudflare's free plan (one Worker and one D1 database). One installation serves one restaurant. It needs internet to sell.

It has its own database. The Windows program in this repository keeps using MySQL, and the two don't share data.

## Put it online

1. Cloudflare dashboard → **Workers & Pages** → **Create** → import the `Point-of-Sale` repository.
2. Root directory: `web`. Leave the build command empty and keep the deploy command `npx wrangler deploy`. The first deploy creates the database.
3. In the Worker's **Settings → Variables and Secrets**, add a **Secret** named `SETUP_CODE` with a code of your own.
4. Open the site, type that code and create the administrator login. The code is only used once; nobody without it can claim a new site.

Every change to the production branch is then deployed automatically. Your data stays.

## Run it on your computer

```bash
cd web
npm install
echo 'SETUP_CODE=anything' > .dev.vars
npm run dev      # http://localhost:8787
npm test
```

## Good to know

- Prices and totals are calculated on the server from the menu, never taken from the browser.
- Passwords are turned into a key in the browser (PBKDF2, 600,000 rounds); only a salted hash of that key is stored.
- If the only administrator forgets their password, it can't be recovered from the app. Create a second administrator.
- Slips print through the browser on 80 mm paper. Set the receipt printer as the default printer.
- Cloudflare's D1 keeps point-in-time backups ("Time Travel"). Also download the daily report.
