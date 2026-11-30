# Pitchroom

Pitchroom is a web app where brands run influencer campaigns and creators find paid work. Sponsors post campaigns and send offers, influencers pitch, both sides negotiate with counter-offers, and an admin moderates, with optional AI help from Google Gemini.

**Tech stack:** Python 3.12 · Flask · Flask-SQLAlchemy (SQLite) · Flask-Login · Flask-WTF (CSRF) · Jinja2 · Bootstrap 5 · Google Gemini (`google-genai`) + Pydantic · pytest · Docker + gunicorn · uv

<p>
  <img src="docs/screenshots/sponsor-home.png" alt="Sponsor home: replies needed, campaigns and request pipeline" width="49%">
  <img src="docs/screenshots/admin-ai-check.png" alt="Admin campaign page with the AI moderation check showing High risk" width="49%">
</p>

## Features

### Sponsors
- Create, edit and delete campaigns (public or private, budget, dates, niche). A campaign with accepted deals can't be deleted.
- Find influencers by niche and invite them with an offer.
- Accept, decline or counter pitches; edit or withdraw an offer while it's still pending.
- Home page shows what needs a reply, committed spend against budget, and the request pipeline.

![Campaign page: budget committed and ad requests with accept, counter and decline](docs/screenshots/campaign-detail.png)

### Influencers
- Browse open campaigns with search, niche, minimum-budget and sort filters.
- Pitch a campaign with a fee and deliverables (one request per campaign); withdraw a pitch while it's pending.
- Accept, decline or counter offers; see earnings, live deals and acceptance rate.

![Influencer home: earnings, offers waiting and accepted deals](docs/screenshots/influencer-home.png)

### Admin
- Platform overview: users, campaigns, requests and accepted deal value.
- Flag or restore sponsors, influencers and campaigns. Flagged users see an "account on hold" page, flagged campaigns are hidden from influencers, and flagging closes their open requests (accepted deals are kept).

### Across the app
- Passwords hashed (Werkzeug), CSRF protection on every form, role checks on every page, and ownership checks so a sponsor can only touch their own campaigns (403 otherwise).
- Server-side validation and length limits on all input, friendly error pages, and Indian rupee formatting (₹1,23,456); amount fields format as you type and show the amount in words (3,00,000 → 3 lakh).

## AI features

Both features use Google Gemini, are **optional** and only run when a user clicks the button. Without `GEMINI_API_KEY` in `.env` the buttons are disabled with a hint, and the rest of the app works normally.

**Campaign brief writer (sponsor).** On the new/edit campaign page, the sponsor types a product, audience and goal and clicks *Draft with AI*. Gemini returns a title, description, goals and niche, which fill the form. The sponsor edits and saves as usual; nothing is saved automatically.

![Draft with AI filling in the new campaign form](docs/screenshots/ai-brief.png)

**Moderation check (admin).** On a campaign's admin page, *Check with AI* returns a risk level (OK, Needs review, High risk) with 1–3 reasons, shown with the note "AI suggestion. The admin decides." The result isn't stored, and flagging stays a manual decision.

How it works (`app/ai.py`):
- Gemini is asked for JSON matching a **Pydantic** model. The reply is validated again on our side (allowed niche or risk value, length limits), so a malformed reply becomes a clear error instead of bad data.
- One shared helper handles the client, a 20-second timeout and errors: missing key, rate limit (HTTP 429), other API errors, network problems and unusable replies each get a plain message.
- **Prompt-injection precaution:** campaign text is written by sponsors, so the moderation prompt tells Gemini to treat it only as content to judge and to ignore instructions inside it. This lowers the risk but can't rule it out, which is one more reason the admin makes the final call. AI output is shown as plain text, never as HTML.
- The model is set by `GEMINI_MODEL` in `.env` (default `gemini-3.5-flash-lite`). Get a key at [Google AI Studio](https://aistudio.google.com).

## Architecture

```
run.py              entry point; config.py reads settings from .env
app/__init__.py     create_app(): database, CSRF, login manager, blueprints
app/models.py       User, Sponsor, Influencer, Campaign, AdRequest
app/auth.py         /           log in, admin log in, sign up as sponsor or influencer
app/sponsor.py      /sponsor    campaigns, invites, requests, profile, AI draft endpoint
app/influencer.py   /influencer browse and pitch, requests, profile
app/admin.py        /admin      overview, users, campaigns, flag/restore, AI check endpoint
app/ai.py           Gemini calls with Pydantic-validated JSON
app/utils.py        role_required decorator, template filters, input parsers, error pages
app/templates/      Jinja2 pages per role + shared macros (_ui.html)
tests/              pytest suite (in-memory database, Gemini mocked)
```

**Data model.** Each `User` has a role (admin, sponsor or influencer) and a matching `Sponsor` or `Influencer` profile. A sponsor has many `Campaign`s; an `AdRequest` links one campaign to one influencer (unique pair) and holds the offer and its negotiation state.

**Request negotiation.** An `AdRequest` records its `status` and `awaiting` (whose turn it is). `AdRequest.respond(side, action, amount)` is the only place that changes it, so the rules live in one tested method:

```
sponsor invites    ──►  pending, awaiting influencer
influencer pitches ──►  pending, awaiting sponsor

the side being awaited can:
  accept   ──►  accepted   (final)
  decline  ──►  rejected   (final)
  counter  ──►  negotiating, new amount, turn passes to the other side

admin flags the user or campaign ──►  open requests become closed
```

Replies are refused when it isn't that side's turn, or when the campaign has ended or is on hold.

## Run it locally

You need Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync                           # creates .venv with the locked dependencies
cp .env.example .env              # Windows: copy .env.example .env
uv run python -c "import secrets; print(secrets.token_hex(32))"   # paste as SECRET_KEY in .env
uv run python seed.py             # creates instance/pitchroom.db with demo data
uv run python run.py              # http://127.0.0.1:5000
```

Optional: add `GEMINI_API_KEY` to `.env` to turn on the AI features. Run `uv run python seed.py` again any time to reset the demo data.

<details>
<summary>Without uv (pip)</summary>

`requirements.txt` is generated from `uv.lock`, so pip installs the same versions.

```bash
python -m venv .venv
source .venv/bin/activate         # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env              # then set SECRET_KEY as above
python seed.py
python run.py
```
</details>

## Run with Docker

Create `.env` with a `SECRET_KEY` first (see above). It is passed in when the container starts and is never copied into the image.

```bash
docker compose build
docker compose run --rm web python seed.py    # fill the database once
docker compose up -d                          # http://127.0.0.1:5000
docker compose down                           # stop (add -v to also delete the database volume)
```

The image is based on `python:3.12-slim`, installs dependencies with uv from `uv.lock`, and runs gunicorn (2 workers) as a non-root user. The SQLite database lives in a named volume.

## Tests

```bash
uv run pytest -v
```

14 tests covering login and role checks, sponsor ownership (403), the negotiation turn rules and counter-offers, flagging rules, amount fields typed with Indian commas, and both AI features(good reply, rate limit, unusable reply). They use an in-memory database, need no `.env`, and never call Gemini: a fixture fails any test that tries.

## Demo accounts

| Role | Username | Password | What to try |
|---|---|---|---|
| Admin | `admin` | `Admin@1234` | Use the **Admin login** link. Run the AI check on "Double your money in 30 days"; flag or restore users and campaigns. |
| Sponsor | `urbanloom` | `Demo@1234` | Reply to Riya's pitch, create a campaign with *Draft with AI*, invite influencers. |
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

- Uses the Gemini API, whose free tier has rate limits; when the limit is reached the app shows a "try again in a minute" message. AI replies can vary between runs.
- No rate limiting on login, so passwords could be guessed by brute force.
- A restored influencer can't be re-invited to the same campaign: the request closed when they were flagged still counts as their one request for it.
- SQLite is fine for a demo but not for many concurrent users.
- No email notifications; users see new offers and replies only when they log in.
- The Docker image has been built and tested on ARM64; the base image also supports x86-64.

## Background

Pitchroom started as my course project for Modern Application Development 1 at IIT Madras; I later rebuilt and extended it (new design, security, negotiation flow, AI features, tests and Docker).
