# Line Signal

Production line analytics: a Python backend (FastAPI, port 8000), a plain frontend, and a Jupyter notebook. All three use the same Python package, so the numbers match everywhere.

Data: Multi-stage Continuous-flow Manufacturing Process (Kaggle). 14,088 rows at 1 Hz, 115 columns. Machines 1 to 3 side by side, a combiner, then Machines 4 and 5 in a row. Six outputs are used (3 per stage).

```
backend/linelab/    data.py (load + sort columns), analytics.py (on-target, efficiency, ridge model, influence, actions)
backend/app/main.py API under /api, and it serves the frontend too, so one port runs the whole site
backend/export_static.py   saves every API answer as JSON in frontend/data/ (for hosting with no server)
backend/tests/      9 tests (numbers match the browser dashboard)
frontend/           index.html, app.js, style.css (no build step)
notebooks/line_analytics.ipynb
data/continuous_factory_process.csv
run.py              starts the site
```

## Run the website on your computer (Python 3.10+)

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
python run.py                      # open http://localhost:8000
```

Another port: `PORT=9000 python run.py` (Windows PowerShell: `$env:PORT=9000; python run.py`). Another CSV path: set `LINE_DATA`.
API docs open at http://localhost:8000/docs.

## Run in Jupyter

```bash
pip install -r backend/requirements.txt     # same environment as above
jupyter lab                                  # open notebooks/line_analytics.ipynb, Run All
```

The notebook loads the data, shows on-target shares, the efficiency chart, which machine matters most, and what to do. One cell starts the same API on port 8000 inside Jupyter, calls it, and stops it. Stop `python run.py` first if it is running, because both use port 8000.

## API

| Call | Gives |
|---|---|
| `GET /api/health` | rows and columns loaded |
| `GET /api/summary?tol=0.1` | headline numbers, six outputs, model results, machine weights |
| `GET /api/efficiency?stage=1&k=1&tol=0.1` | share on target, every 10-minute block, best and worst block, R² |
| `GET /api/actions?tol=0.1` | issues and what to do |
| `GET /api/columns` | all 115 columns and their kind |
| `GET /api/series?column=NAME&step=60` | one column, averaged over `step` seconds |

`tol` is 0.05, 0.1 or 0.2. Stage 1 outputs are 1, 11, 12. Stage 2 outputs are 4, 12, 13.

## Put it on a website (GitHub Pages, analytics run on GitHub)

`.github/workflows/pages.yml` does this on every push to `main` (and on demand): installs `backend/requirements-site.txt`, runs the tests, runs `python backend/export_static.py` (the Python analytics, saved as JSON in `frontend/data/`), then publishes the `frontend` folder to GitHub Pages. The page shows when the numbers were worked out.

Setup:
1. Put the **whole project** in a repository (everything in this zip). If the `.github` folder does not upload, make it in the website: Add file → Create new file, type `.github/workflows/pages.yml` as the name (the slashes make the folders) and paste the file from this zip.
2. Settings → Pages → Source: **GitHub Actions**.
3. Open the Actions tab. "Build and deploy the site" should get a green tick. The address is shown on the deploy step: `https://USERNAME.github.io/REPO/`.

The numbers are worked out once per deploy, not on every visit. A live server per visit needs a host that runs Python (Render, Railway, Fly.io); `python run.py` is what you would run there.

## Method

- On target: |actual - target| <= tolerance x |target|. Rows where the setpoint is 0 (56 dropouts) are left out.
- Efficiency: the share of each 10-minute block that is on target.
- Model: ridge regression (lambda 1000). Trains on 3 of every 4 ten-minute blocks and tests on the 4th. Stage 1 uses Machines 1 to 3, combiner and ambient readings. Stage 2 uses Machines 4 and 5 plus the Stage 1 outputs.
- Machine weight: each reading's |weight| x R², added up per machine and shared out to 100%.
- Not covered: this is a read-only analysis of one saved run. There is no live feed from the line.

## Two pages

The site has two pages in the frontend folder: index.html (the dashboard) and pipeline.html (data handling). Each has a link to the other at the top. On GitHub Pages they are at https://YOUR-NAME.github.io/YOUR-REPO/ and https://YOUR-NAME.github.io/YOUR-REPO/pipeline.html. pipeline.html is a stand-alone page with its data inside, so it works without the Python part.
