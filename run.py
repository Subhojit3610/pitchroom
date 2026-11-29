import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    # Debug mode (auto-reload, error pages) is for local development only.
    # Set FLASK_DEBUG=0 in .env to turn it off.
    app.run(debug=os.getenv("FLASK_DEBUG", "1") == "1", port=5000)
