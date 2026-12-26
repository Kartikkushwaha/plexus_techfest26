# techFEST'26 certificate website

    backend/    FastAPI, goes on Render     layout.py = certificate positions, sizes and colours
    frontend/   plain HTML/CSS/JS, goes on Vercel     admin panel at /admin

## Run on your computer (Windows)
1. Double-click `run_local.bat`. The first time it opens `backend/.env`; fill it in and save.
2. Run it again. The website opens at http://localhost:8000 and the admin panel at http://localhost:8000/admin

By hand: `cd backend`, `pip install -r requirements.txt`, `uvicorn main:app --port 8000`.
No npm and no Live Server: the backend also shows the website on your computer.

## First setup in /admin
1. **Template**: upload your JPG/PNG. Keep the title and text area empty, down to Y = 990 on a 1240 px high image.
   You can use one design for all events, or a different one per event.
2. **Participants**: choose all the event .xlsx files together.
3. Look at the preview with a long name and a long college.

## Put it online
1. **GitHub**: upload this folder. `.env`, .xlsx and .csv files are ignored; do not add them by hand.
2. **Render**: New > Web Service, Root Directory `backend`,
   Build `pip install -r requirements.txt`, Start `uvicorn main:app --host 0.0.0.0 --port $PORT`.
   Add DATABASE_URL, SECRET_KEY, ADMIN_PASSWORD, FRONTEND_ORIGINS, and PYTHON_VERSION = 3.12.8.
3. **frontend/assets/config.js**: write your Render address in it.
4. **Vercel**: Root Directory `frontend`, Framework "Other", no build command.
5. Put the Vercel address in FRONTEND_ORIGINS on Render, without a slash at the end.

Render's free plan sleeps when nobody visits, so open the site once before you share the link.

## What is stored (Neon)
| Table | Holds |
|---|---|
| tf_participants | everyone who may download |
| tf_downloads | name and email of everyone who downloaded, with times |
| tf_access_requests | people who failed 3 times, with everything they typed |
| tf_thank_you | names of those who clicked Thank you |
| tf_templates | certificate designs |

Failed tries 1 and 2 are also kept in tf_access_requests so they can be counted; the admin panel shows a person from try 3.

Fonts: Inter and Saira, both under the SIL Open Font License.
