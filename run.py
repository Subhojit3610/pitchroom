import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    # Debug mode (auto-reload, error pages) is for local development only: off unless FLASK_DEBUG=1.
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1", port=5000)
