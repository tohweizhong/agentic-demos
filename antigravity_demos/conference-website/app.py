import os
import secrets
from flask import Flask, render_template, request, jsonify, make_response
from data import CONFERENCE_INFO, EVENTS, CATEGORIES

app = Flask(__name__)

# Secure Ephemeral Session Key Generation (Resolves Environment -> Ephemeral Fallback)
app.secret_key = os.environ.get("FLASK_SECRET_KEY")
if not app.secret_key:
    # Safe ephemeral key for local/testing
    app.secret_key = secrets.token_hex(32)

@app.route("/")
def index():
    query = request.args.get("q", "").strip().lower()
    cat_filter = request.args.get("category", "").strip()

    filtered_events = []
    
    for event in EVENTS:
        if event["type"] != "talk":
            # Always include registration, lunch, and coffee breaks in the timetable structure
            filtered_events.append(event)
            continue
            
        # Match checks for talks
        match_query = False
        match_cat = False
        
        # 1. Match search query
        if not query:
            match_query = True
        else:
            # Match Title
            if query in event["title"].lower():
                match_query = True
            # Match Description
            elif query in event["description"].lower():
                match_query = True
            # Match Speakers
            else:
                for speaker in event["speakers"]:
                    full_name = f"{speaker['first_name']} {speaker['last_name']}".lower()
                    if query in full_name or query in speaker["role"].lower() or query in speaker["company"].lower():
                        match_query = True
                        break

        # 2. Match Category Filter
        if not cat_filter or cat_filter == "all":
            match_cat = True
        else:
            if str(event["category_id"]) == cat_filter:
                match_cat = True
                
        # Include talk only if both filters match
        if match_query and match_cat:
            filtered_events.append(event)

    # Return template with data
    return render_template(
        "index.html",
        conference=CONFERENCE_INFO,
        events=filtered_events,
        categories=CATEGORIES,
        current_query=request.args.get("q", ""),
        current_category=cat_filter
    )

@app.route("/api/talks")
def api_talks():
    """API endpoint to fetch raw event data securely. Used by Javascript live filter."""
    return jsonify({
        "conference": CONFERENCE_INFO,
        "events": EVENTS,
        "categories": CATEGORIES
    })

@app.after_request
def add_security_headers(response):
    """Enforces essential security headers to prevent XSS, Clickjacking, and Sniffing."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    
    # Strict Content Security Policy
    # Allows stylesheets from google fonts, fonts from gstatic, and self assets
    csp_directives = [
        "default-src 'self';",
        "script-src 'self' 'unsafe-inline';",  # 'unsafe-inline' permitted for our countdown/setup inline handlers safely
        "style-src 'self' https://fonts.googleapis.com 'unsafe-inline';",
        "font-src https://fonts.gstatic.com;",
        "img-src 'self' data:;",
        "object-src 'none';",
        "frame-ancestors 'self';"
    ]
    response.headers["Content-Security-Policy"] = " ".join(csp_directives)
    
    # Anti-tracking and performance caching control
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response

if __name__ == "__main__":
    # MANDATORY: Serve ONLY on local interface for secure local testing
    # Using Port 5001 to prevent conflict with Apple AirPlay Receiver on Port 5000 in macOS
    port = int(os.environ.get("PORT", 5001))
    app.run(host="127.0.0.1", port=port, debug=True)
