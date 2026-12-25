# PhishTell

**See the tell before you click.** PhishTell inspects links, whole messages and QR codes for signs of phishing, shows where they really lead, and explains every warning. It never opens the link.

**[Try it live](https://phishtell.vercel.app)**

![A fake bank link rated high risk, with the real site name highlighted](docs/screenshot.png)

## Features

- **Finds copied brands:** swapped characters (`paypa1`), letters from other alphabets (`аpple`), one-letter typos and names added to unrelated sites, for 69 brands including Indian banks, UPI apps and government services
- **Shows the real site:** highlights the part of the address that counts, using the public suffix list
- **Checks whole messages:** finds each link and spots pressure tactics such as KYC threats, prize claims and OTP requests
- **Reads QR codes in the browser:** the picture never leaves the device, and UPI payment codes are explained
- **Combines rules with machine learning:** rules give the reasons, and a model catches patterns they miss
- **Teaches:** a short quiz on telling real links from fake ones
- **Includes a browser extension:** right-click any link to check it

## Results

Measured on 11,078 links from website owners that were kept out of training. "Flagged" means "Be careful" or "High risk".

| | Rules only | Rules + model |
| --- | ---: | ---: |
| Phishing links flagged | 17.8% | **90.3%** |
| Ordinary links flagged by mistake | 0.4% | **1.3%** |
| Homepages flagged by mistake | 0.2% | **1.0%** |

**How to read these numbers.** The dataset is from 2019, so expect lower results on today's phishing. Most of its phishing links were hacked or throwaway sites with no brand in the address, which is why rules alone catch few of them. Only 17.7% of the phishing links reach "High risk", because the model can't do that without a rule agreeing.

Three choices keep the test fair:

1. **Split by owner.** Every link from one website goes to either training or testing, never both.
2. **No shortcuts.** `http` and `www` are hidden from the model. In 2019 they gave phishing away, but scam sites use `https` now.
3. **Cut-offs set on separate data.** The test set was not used to choose them.

## Run it

You need Python 3.10 or newer.

```bash
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS and Linux
pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000>.

If PowerShell blocks the activate step, use Command Prompt instead.

## Browser extension

1. Start PhishTell as above.
2. In Chrome or Edge, open the extensions page and turn on **Developer mode**.
3. Choose **Load unpacked** and pick the `extension` folder.

Right-click a link and choose **Check this link with PhishTell**, or click the icon to check the page you're on. After deploying your own copy, set its address in the extension's options.

## API

```bash
curl -X POST http://127.0.0.1:5000/api/scan \
  -H "Content-Type: application/json" \
  -d '{"url": "https://paypa1.com"}'
```

| Endpoint | Body | Returns |
| --- | --- | --- |
| `POST /api/scan` | `{"url": "..."}` | Score, level, reasons and the real site |
| `POST /api/scan-message` | `{"text": "..."}` | The same for every link, plus warnings about the wording |
| `GET /api/health` | | `{"status": "ok"}` |

## How it works

```text
link → parser → rules ─┐
          │            ├→ score and explanation
          └→ model ────┘
```

- **Parser:** finds the registered domain and decodes punycode, disguised IP addresses, backslashes and text before an `@`.
- **Rules:** 18 checks, each returning points, a plain-English reason and the exact text to highlight.
- **Model:** logistic regression over short letter patterns. Its weights are saved as JSON and run in plain Python, so the server needs no machine learning library and never loads a pickle file.
- **Trust:** a brand's own domain is recognised first, so long sign-in links on real sites aren't penalised. Pages anyone can publish, such as `sites.google.com`, don't inherit that trust.

## Security and privacy

- Links and messages are checked in memory and not saved
- Results are inserted as text, never HTML, with a strict content security policy
- Requests are limited in size and rate, and debug mode is off by default
- Recent checks are stored only in the visitor's browser

## Settings

All are optional environment variables.

| Name | Default | Purpose |
| --- | --- | --- |
| `PHISHTELL_CHECK_AGE` | off | Set to `1` to look up when a domain was registered. Sends only the domain name to rdap.org |
| `PHISHTELL_BLOCKLIST` | `blocklist.txt` | Known phishing domains, created by `python -m tools.update_blocklist` |
| `PHISHTELL_SCANS_PER_MINUTE` | `40` | Limit for each visitor |
| `PHISHTELL_BEHIND_PROXY` | off | Set to `1` on hosts such as Vercel, so limits apply to each visitor |
| `PHISHTELL_DEBUG` | off | Set to `1` for local development only |

## Deploy

The live site runs on Vercel, which redeploys on every push to `main`. Set `PHISHTELL_BEHIND_PROXY` to `1` there. The `Dockerfile` works on any container host.

## Development

```bash
pip install -r requirements-dev.txt
pytest -q
ruff check .
```

To retrain and measure the model:

```bash
git clone --depth 1 https://github.com/ebubekirbbr/pdd dataset
python -m tools.train_model dataset
python -m tools.evaluate dataset
```

```text
app.py                    Starts the app
phishtell/
  routes.py, limits.py    Pages, API and rate limiting
  scanner/                Parser, brand matching, rules, scoring, messages, online checks
  ml/                     Features, model and saved weights
  data/                   Brand list, quiz and test results
  templates/, static/     Web pages, styles and scripts
extension/                Browser extension
tools/                    Training, evaluation and blocklist download
tests/                    Automated tests
```

## Limits

- It can't see what a page contains or where a short link ends.
- A clean-looking address can still be a scam, especially on a hacked site.
- Some real sites are flagged, mostly smaller ones with sign-in pages.
- The brand list is kept by hand in `phishtell/data/brands.json` and needs updating as companies change addresses.

## Credits

- Training data: [ebubekirbbr/pdd](https://github.com/ebubekirbbr/pdd). It has no licence file, so the links are not included here.
- QR reader: [jsQR](https://github.com/cozmo/jsQR), Apache 2.0
- Fonts: Libre Franklin and IBM Plex Mono, SIL Open Font License
- Optional blocklist: [Phishing.Database](https://github.com/Phishing-Database/Phishing.Database), MIT

## Licence

[MIT](LICENSE)
