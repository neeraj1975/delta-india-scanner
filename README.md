# Delta Exchange India — Crypto Scanner (Streamlit)

Tracks all Delta Exchange India markets using public endpoints and assigns a simple trend label (Strong Uptrend / Uptrend / Sideways / Downtrend / Strong Downtrend).

## 👟 Quick Start (Local)
```bash
pip install -r requirements.txt
streamlit run delta_india_scanner.py
```

## ☁️ Deploy on Streamlit Community Cloud
1. Push this repo to GitHub.
2. Go to https://share.streamlit.io/
3. Click **New app** → Select this repo and branch → Set main file to `delta_india_scanner.py`.
4. Click **Deploy**.
5. Your app link will look like `https://<your-username>-<repo-name>.streamlit.app`.

## Notes
- Uses India cluster by default: `https://api.india.delta.exchange` (no API key required).
- You can change to global cluster by setting environment variable `DELTA_BASE_URL=https://api.delta.exchange`.
