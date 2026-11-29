# Pitchroom

Pitchroom is a platform where brands (sponsors) run influencer campaigns and creators (influencers) find paid work. Sponsors create public or private campaigns and send ad requests. Influencers browse campaigns and pitch, both sides can accept, decline or send a counter-offer, and an admin moderates users and campaigns.

Built with Flask, Flask-SQLAlchemy (SQLite), Flask-Login, Flask-WTF (CSRF protection), Jinja2 and Bootstrap 5.

> Work in progress: this README will be completed in the last stage (features, screenshots, architecture, tests, Docker).

## Run it locally

You need Python 3.12 or newer and [uv](https://docs.astral.sh/uv/).

```bash
cd pitchroom
uv sync                           # creates .venv and installs the locked dependencies
cp .env.example .env              # Windows: copy .env.example .env
uv run python -c "import secrets; print(secrets.token_hex(32))"   # paste the output as SECRET_KEY in .env
uv run python seed.py             # creates instance/pitchroom.db with demo data
uv run python run.py
```

The app won't start without a `SECRET_KEY` in `.env`.

Open http://127.0.0.1:5000. Stop the server with Ctrl+C. Run `uv run python seed.py` again whenever you want to reset the demo data.

### Without uv

`requirements.txt` is generated from `uv.lock`, so pip installs the same versions.

```bash
python -m venv .venv
source .venv/bin/activate         # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env              # then set SECRET_KEY as above
python seed.py
python run.py
```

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
| Influencer (flagged) | `followers4u` | `Demo@1234` | Shows the "account on hold" page. |

All brands and people in the demo data are fictional. The demo passwords are for local testing only.

## Known limitations

- No rate limiting on login, so passwords could be guessed by brute force.
- A restored influencer can't be re-invited to the same campaign: the request closed when they were flagged still counts as their one request for it.
- SQLite is fine for a demo but not for many concurrent users.
- No email notifications; users see new offers and replies only when they log in.


