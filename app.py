"""Starts PhishTell on your own computer. Run: python app.py"""

import os

from phishtell import create_app

app = create_app()

if __name__ == "__main__":
    # Debug mode lets visitors run code if it's ever left on, so it must be asked for.
    app.run(debug=os.environ.get("PHISHTELL_DEBUG") == "1", port=int(os.environ.get("PORT", 5000)))
