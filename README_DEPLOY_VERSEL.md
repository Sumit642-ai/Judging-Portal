Deployment to Vercel (Docker)
=============================

Steps to push your project to GitHub and deploy to Vercel using the Docker build:

1. Create a GitHub repository and push the current project:

```powershell
git init
git add .
git commit -m "Prepare for Vercel deployment: Docker + prod settings"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

2. In Vercel dashboard, import the GitHub repository. When configuring the project set:
  - Framework Preset: Other
  - Build Command: (leave empty; Vercel will use Dockerfile)
  - Output Directory: (leave empty)

3. Set required Environment Variables in Vercel Project Settings (Environment):
  - `DJANGO_SECRET_KEY` — a secure random value
  - `DJANGO_DEBUG` — `False`
  - `ALLOWED_HOSTS` — comma-separated hostnames (example: `yourdomain.com,www.yourdomain.com`)
  - `DATABASE_URL` — your Postgres URL (e.g., `postgres://user:pass@host:5432/dbname`). You can use Supabase, Railway, or any hosted Postgres.
  - `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, etc, if email is needed.

4. Link a custom domain in Vercel (Project → Domains) and follow DNS instructions.

5. Optional: Configure static/media storage using S3/Cloud Storage for production if needed. By default this project uses `STATIC_ROOT` + WhiteNoise.

Notes and caveats:
- Vercel does not provide managed Postgres — use an external DB provider (Supabase, Railway, Render, Heroku Postgres).
- Large binary packages (scipy, scikit-learn) will increase Docker image size and build time.
- If you prefer a simpler deployment flow (no Docker), consider Render, Railway, or Heroku which have first-class Django support.
