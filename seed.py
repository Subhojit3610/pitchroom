"""Reset the database and fill it with demo data.

Run:  python seed.py
All brands and people below are fictional. Demo passwords are listed in the README.
"""
from datetime import date, timedelta

from app import create_app, db
from app.models import AdRequest, Campaign, Influencer, Sponsor, User

ADMIN_PASSWORD = "Admin@1234"
DEMO_PASSWORD = "Demo@1234"


def day(offset):
    return date.today() + timedelta(days=offset)


def make_user(username, role, password=DEMO_PASSWORD):
    user = User(username=username, role=role)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    return user


def seed():
    db.drop_all()
    db.create_all()

    make_user("admin", "admin", ADMIN_PASSWORD)

    sponsors = {}
    for username, company, industry, budget, flagged in [
        ("urbanloom", "Urban Loom", "Apparel", 2_500_000, False),
        ("masalabox", "Masala Box", "Packaged food", 1_200_000, False),
        ("trailhead", "Trailhead Travel Co.", "Travel", 1_800_000, False),
        ("quickrich", "QuickRich Fintech", "Finance", 300_000, True),
    ]:
        user = make_user(username, "sponsor")
        sponsors[username] = Sponsor(user_id=user.id, company_name=company, industry=industry, budget=budget, flagged=flagged)
        db.session.add(sponsors[username])

    influencers = {}
    for username, name, platform, niche, category, reach, bio, flagged in [
        ("ananya", "Ananya Rao", "Instagram", "Fashion", "Everyday street style", 184_000,
         "Mumbai-based. Affordable outfits, styling reels and honest try-on hauls.", False),
        ("riya", "Riya Styles", "Instagram", "Fashion", "Ethnic and festive wear", 42_000,
         "Saree drapes, festive looks and small Indian labels.", False),
        ("kabir", "Kabir Eats", "YouTube", "Food", "Home cooking and street food", 412_000,
         "Quick recipes for busy weeknights and street-food walks across India.", False),
        ("meera", "Wander with Meera", "Instagram", "Travel", "Budget weekend trips", 96_000,
         "Weekend trips from Bengaluru on a budget, with itineraries in every post.", False),
        ("arjun", "Fit with Arjun", "YouTube", "Fitness", "Home workouts", 58_000,
         "No-equipment workouts and trek preparation plans.", False),
        ("tanmay", "Tanmay Plays", "YouTube", "Gaming", "Mobile gaming", 230_000,
         "Daily BGMI and indie game streams.", False),
        ("followers4u", "Followers4U", "Instagram", "Lifestyle", "Giveaways", 900_000,
         "Mega giveaways every day!!", True),
    ]:
        user = make_user(username, "influencer")
        influencers[username] = Influencer(user_id=user.id, name=name, platform=platform, niche=niche, category=category,
                                           reach=reach, bio=bio, flagged=flagged)
        db.session.add(influencers[username])
    db.session.flush()

    campaigns = {}
    for key, sponsor, title, niche, visibility, start, end, budget, description, goals in [
        ("sneakers", "urbanloom", "Monsoon sneaker drop", "Fashion", "public", -10, 20, 300_000,
         "Launch of our water-resistant canvas sneakers. We want styling reels that show the shoes in real monsoon commutes.",
         "1.5M impressions, 3,000 site visits, code redemptions"),
        ("festive", "urbanloom", "Festive ethnic edit", "Fashion", "private", 15, 45, 500_000,
         "Our festive kurta and saree collection. Looking for creators who style ethnic wear for weddings and Diwali.",
         "Awareness among 22–35 urban women, 2% engagement"),
        ("linen", "urbanloom", "Summer linen launch", "Fashion", "public", -120, -90, 150_000,
         "Breathable linen shirts for summer, styled for office and weekends.", "Launch awareness, 1,000 orders"),
        ("dinner", "masalabox", "30-minute dinner kits", "Food", "public", -5, 25, 200_000,
         "Meal kits with pre-measured spices. Show a full cook-along from box to plate in under 30 minutes.",
         "500K views, 2,000 first orders with creator code"),
        ("thali", "masalabox", "Regional thali series", "Food", "public", 7, 37, 120_000,
         "A four-week series on regional thalis made with our spice blends.", "Weekly episodes, 300K views in total"),
        ("getaways", "trailhead", "Weekend getaways from Bengaluru", "Travel", "public", -3, 40, 250_000,
         "Two-day trips within 300 km of Bengaluru. Itinerary-style posts with costs.", "Bookings for 150 travellers"),
        ("treks", "trailhead", "Himalayan treks 2027", "Travel", "private", 30, 90, 400_000,
         "Promote our guided treks for next summer. Creators join a trek and document it.", "Pre-bookings for 80 trekkers"),
        ("trekfit", "trailhead", "Get trek-ready in 6 weeks", "Fitness", "public", -2, 40, 80_000,
         "A six-week training plan for first-time trekkers, built with our guides.", "10K plan downloads"),
        ("scam", "quickrich", "Double your money in 30 days", "Finance", "public", -1, 30, 99_000,
         "Guaranteed returns on our new app. Tell your followers to invest now!", "Sign-ups"),
    ]:
        campaigns[key] = Campaign(sponsor_id=sponsors[sponsor].id, title=title, niche=niche, visibility=visibility,
                                  start_date=day(start), end_date=day(end), budget=budget,
                                  description=description, goals=goals, flagged=(key == "scam"))
        db.session.add(campaigns[key])
    db.session.flush()

    for campaign, influencer, by, amount, counter, status, awaiting, requirements, message in [
        ("sneakers", "ananya", "sponsor", 45_000, None, "accepted", "influencer",
         "1 reel + 3 stories with link sticker, posted in week 2",
         "Hi Ananya, your commute styling reels are exactly the vibe for this launch. Would love to have you on board."),
        ("sneakers", "riya", "influencer", 15_000, None, "pending", "sponsor",
         "1 reel styling the sneakers with ethnic wear",
         "I'd style the sneakers with kurtas: a combination my audience keeps asking about."),
        ("festive", "ananya", "sponsor", 80_000, None, "pending", "influencer",
         "2 reels + 1 carousel across Diwali week",
         "We're building a festive edit and would love two looks from you."),
        ("linen", "riya", "sponsor", 12_000, None, "accepted", "influencer",
         "1 carousel post", "Linen for summer weddings: would you style three looks?"),
        ("dinner", "kabir", "sponsor", 60_000, 75_000, "negotiating", "sponsor",
         "1 YouTube cook-along (8–12 min) + 1 short",
         "Kabir, a full cook-along with our kit would be perfect for your weeknight series."),
        ("thali", "kabir", "influencer", 50_000, None, "pending", "sponsor",
         "4 weekly episodes",
         "I can make this a 4-part series on my channel, one region per week."),
        ("getaways", "meera", "sponsor", 35_000, None, "accepted", "influencer",
         "2 itinerary carousels + stories during the trip",
         "Your budget itineraries are a perfect fit for our weekend trips."),
        ("treks", "meera", "sponsor", 90_000, None, "rejected", "influencer",
         "Join a 7-day trek and post daily stories",
         "Would you join our Hampta Pass trek in June?"),
        ("trekfit", "arjun", "sponsor", 20_000, None, "pending", "influencer",
         "3 workout videos from the 6-week plan",
         "Arjun, we'd love you to lead three sessions of our trek-prep plan."),
    ]:
        db.session.add(AdRequest(campaign_id=campaigns[campaign].id, influencer_id=influencers[influencer].id,
                                 created_by=by, payment_amount=amount, counter_amount=counter, status=status,
                                 awaiting=awaiting, requirements=requirements, message=message))
    db.session.commit()


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        seed()
    print("Database reset with demo data.")
    print(f"  admin        / {ADMIN_PASSWORD}   (admin login page)")
    print(f"  urbanloom    / {DEMO_PASSWORD}    (sponsor)")
    print(f"  ananya       / {DEMO_PASSWORD}    (influencer)")
    print("  See README for all demo accounts.")
