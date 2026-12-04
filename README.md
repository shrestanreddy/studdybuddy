# StudyBuddy

## Running Streamlit App

- **Local URL:** http://localhost:8501
- **Network URL:** http://192.168.1.29:8501
- **Start command:** `.\.venv\Scripts\python.exe -m streamlit run app.py`

StudyBuddy is a generative AI study assistant built with Python, Streamlit, and the Google Gemini API (`app.py`, `ai.py`, `utils.py`, `sample_data.py`, `styles.css`). It also includes a static web + Vercel serverless version under `public/` and `api/generate.js`.

## Project Structure

- `public/index.html` — Page structure and study controls
- `public/styles.css` — Cream background, rounded white cards, stat chips, and mobile-friendly layout
- `public/script.js` — Frontend logic, `localStorage` caching, interactive quiz scoring, written questions, per-part retry, sample fallback, and client-side PDF export (`jsPDF`)
- `api/generate.js` — Serverless function that reads `process.env.GEMINI_API_KEY`, handles retries/backoff (`503`, `429`, timeouts), model fallback, and JSON schema validation
- `vercel.json` — Vercel configuration for serverless function duration
- `.env.example` — Template for local environment variables
- `streamlit_version/` — Backup of the original Python/Streamlit app (`app.py`, `ai.py`, `utils.py`, `sample_data.py`, `requirements.txt`)

## Run Locally

1. Install Node.js (v18+) and the Vercel CLI (`npm i -g vercel`).
2. Copy `.env.example` to `.env` and add your Gemini API key:
   ```env
   GEMINI_API_KEY=your_real_gemini_api_key
   ```
3. Start the local dev server (serves `/public` and `/api/generate.js` together):
   ```bash
   vercel dev
   ```
4. Open the local URL printed by Vercel CLI (usually `http://localhost:3000`).

*(Note: A plain static server like `python -m http.server` can serve `/public`, but `/api/generate` requires `vercel dev` or a Node/Vercel runtime.)*

## Deploy on Vercel (Free)

1. Push this folder to a GitHub, GitLab, or Bitbucket repository (make sure `.env` is not committed—`.gitignore` excludes it).
2. Go to [vercel.com](https://vercel.com), click **Add New Project**, and import your repository.
3. In **Project Settings → Environment Variables**, add:
   - **Name:** `GEMINI_API_KEY`
   - **Value:** your Google Gemini API key
4. Click **Deploy**. Vercel automatically serves `public/` at the root URL and `api/generate.js` at `/api/generate`.

## Limitations

- **Vercel Hobby plan timeout:** On Vercel's free Hobby tier, serverless functions have a short execution timeout (10s default unless higher duration is enabled on your plan). Long 5-attempt exponential-backoff retry chains inside `/api/generate.js` may hit the platform timeout before exhausting all retries.
- **No mid-retry spinner text from server:** Because retries happen inside `/api/generate.js` on the server, the browser shows a waiting spinner until the serverless call finishes or fails rather than live per-attempt retry updates.
- **PDF Unicode font:** Client-side PDFs use `jsPDF` with built-in `helvetica`, so plain-text math/chemistry notation (`H2O`, `->`, `Kc = [C][D]/[A][B]`) renders cleanly, while exotic Unicode symbols may not.
- **Browser `localStorage` cache:** Cached results are stored per-browser (up to 30 entries) and are not shared across devices.
