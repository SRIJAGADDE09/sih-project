# Installation Guide

1. Install Python 3.11 or newer.
2. Create and activate a virtual environment.
3. Install requirements.txt.
4. Copy .env.example to .env.
5. Set strong JWT_SECRET and DEVICE_API_KEY.
6. Start Uvicorn.
7. Open /docs and /.

## Free-tier cloud deployment

The Streamlit app and FastAPI API are separate services. Deploy the API first by creating a Render Blueprint from this repository and selecting `render.yaml`. Provide `INITIAL_ADMIN_EMAIL` and a unique strong `INITIAL_ADMIN_PASSWORD` privately in Render; do not use the development credentials.

After `/api/health` succeeds, copy the Render service URL. Deploy `streamlit_app.py` from branch `main` on Streamlit Community Cloud and set this app secret:

```toml
AIRGUARD_API_URL = "https://YOUR-RENDER-SERVICE.onrender.com"
```

The deployed demo uses simulated readings. Render free services may sleep while idle and local SQLite data may reset after a restart or redeploy. Use a persistent managed database before relying on cloud data.
