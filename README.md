# Pitchroom

Pitchroom is a platform where brands (sponsors) run influencer campaigns and creators (influencers) find paid work. Sponsors create public or private campaigns and send ad requests. Influencers browse campaigns and pitch, both sides can accept, decline or send a counter-offer, and an admin moderates users and campaigns.

Built with Flask, Flask-SQLAlchemy (SQLite), Flask-Login, Flask-WTF (CSRF protection), Jinja2 and Bootstrap 5.

> Work in progress: this README will be completed in the last stage (features, screenshots, architecture, tests, Docker).

## Run it locally

You need Python 3.10 or newer.

**Windows (PowerShell)**

```powershell
cd pitchroom
python -m venv .venv
.venv\Scripts\Activate.ps1        # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -r requirements.txt
copy .env.example .env            # then open .env and set SECRET_KEY to any long random text
python seed.py                    # creates instance/pitchroom.db with demo data
python run.py
```

**macOS / Linux**

```bash
cd pitchroom
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python seed.py
python run.py
```

The app won't start without a `SECRET_KEY` in `.env`. Generate one with `python -c "import secrets; print(secrets.token_hex(32))"`.

Open http://127.0.0.1:5000. Stop the server with Ctrl+C. Run `python seed.py` again whenever you want to reset the demo data.

## Demo accounts

| Role | Username | Password | What to try |
|---|---|---|---|
| Admin | `admin` | `Admin@1234` | Use the **Admin login** link. Flag or restore users and campaigns. |
| Sponsor | `urbanloom` | `Demo@1234` | Reply to Riya's pitch, create a campaign, invite influencers. |
| Sponsor | `masalabox` | `Demo@1234` | Kabir sent a counter-offer: accept it or counter back. |
| Sponsor | `trailhead` | `Demo@1234` | Travel and fitness campaigns. |
| Sponsor (flagged) | `quickrich` | `Demo@1234` | Shows the "account on hold" page. |
| Influencer | `ananya` | `Demo@1234` | An offer from Urban Loom is waiting. |
| Influencer | `kabir` | `Demo@1234` | Waiting for Masala Box to reply to his counter-offer. |
| Influencer | `arjun` | `Demo@1234` | Offer from Trailhead; pitch other campaigns. |
| Influencer | `meera`, `riya`, `tanmay` | `Demo@1234` | |

All brands and people in the demo data are fictional. The demo passwords are for local testing only.
