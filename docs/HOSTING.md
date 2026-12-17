# Hosting, a clean public link, and installing PepScout as an app

The app runs on a Hugging Face Space. Three ways to give people a link, from least to most work. None needs a paid plan.

## 1. The direct app link (no Hugging Face page around it)
On the Space page, open the three dots, choose **Embed this Space**, and copy the **Direct URL**. It looks like
`https://<user>-<space>.hf.space`. It shows only the app: no Hugging Face header, no account name on the page.
The app's own footer (Gradio, API, Settings links) is switched off in v0.1.0; the About page credits Gradio and the host.

## 2. A PepScout site with its own link (recommended): GitHub Pages
The `docs/` folder holds a ready site: `index.html` (title bar, disclaimer, the app filling the screen, links to the example report
and source code), a web app manifest, a service worker, icons, and an offline page with the static example report.
1. Open `docs/index.html` and check the line `const APP_URL = "..."`: paste your Direct URL from step 1.
2. Replace `docs/icons/icon-192.png`, `icon-512.png`, `icon-maskable-512.png`, `apple-touch-icon.png` with your logo (same sizes) if you want it.
3. On GitHub: repository **Settings, Pages, Build and deployment**: Source "Deploy from a branch", branch `main`, folder `/docs`, Save.
4. After a minute the site is at `https://<github-user>.github.io/<repository>/`. That is your new link. It shows "PepScout", not Hugging Face.
Optional: buy a domain (for example pepscout.org), set it under Pages, **Custom domain**, and add the DNS record GitHub shows. HTTPS is automatic.
Hugging Face Spaces themselves cannot use a custom domain, which is why the site wraps the app.
Honesty: the footer of the site states that the app is hosted on Hugging Face Spaces. Keep that line.

## 3. Install it like an app (no APK needed)
Open the site from step 2 in Chrome on the phone: menu, **Add to Home screen / Install app**. The site is a progressive web app
(manifest + service worker + icons), so it installs from Chrome directly and opens full screen. A button "Install app" also appears in the header when Chrome offers it.
The live app needs a connection; offline, the installed app opens the saved example report.

### If you still want an APK
- Give **PWABuilder** (pwabuilder.com) the site address from step 2, not the huggingface.co page and not the Space's repository page. Those pages belong to Hugging Face and carry its manifest, so the scan fails or packages the wrong thing.
- PWABuilder needs a manifest, a service worker and a 512 px icon at the scanned address. The `docs/` site has all three.
- A project site on github.io lives under `/<repository>/`, so the "trusted web activity" check (assetlinks.json) cannot be hosted at the domain root. PWABuilder then offers a package that opens with a browser address bar, which still works. A custom domain, or a repository named `<github-user>.github.io`, removes the bar.
- If PWABuilder still fails, send its exact error text; it names the missing item.
The APK is optional (D11): leave it out if in doubt.

## Keeping the live app awake
A free Space sleeps after a period without visits and wakes in about a minute on the next one. Open it from a phone every few days and before every demonstration.
The wake message on the site tells visitors what is happening. The offline page and the static example report are the fallback (T6).
