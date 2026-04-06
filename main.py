"""
Nextech Fabricators - Backend Server (Groq - FREE)
==========================================================
Run: python main.py
Visit: http://localhost:5000

Requirements:
    pip install flask flask-cors openai groq

Set your API key:
    Get FREE API key: https://console.groq.com
    Windows:    set GROQ_API_KEY=your_key_here
    Mac/Linux:  export GROQ_API_KEY=your_key_here
"""

import os
import sqlite3
import datetime
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from groq import Groq
from dotenv import load_dotenv

app = Flask(__name__, static_folder=".")
CORS(app)

# ─────────────────────────────────────────────
#  Database Setup
# ─────────────────────────────────────────────
DB_FILE = "nextech.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS inquiries (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            email       TEXT NOT NULL,
            phone       TEXT NOT NULL,
            message     TEXT NOT NULL,
            type        TEXT DEFAULT 'contact',
            product     TEXT,
            status      TEXT DEFAULT 'new',
            created_at  TEXT NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS chat_logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id  TEXT,
            role        TEXT,
            message     TEXT,
            created_at  TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ─────────────────────────────────────────────
#  Company Knowledge Base (System Prompt)
# ─────────────────────────────────────────────
SYSTEM_PROMPT = """
You are a helpful sales assistant for Nextech Fabricators, an industrial fabrication company.
Answer every question professionally, helpfully, and concisely.
If you don't know a specific detail, ask the user to contact us directly.

=== COMPANY PROFILE ===
Name: Nextech Fabricators
Location: Plot No. 152, Road No. 06, NK-3, Industrial Park, Bakrol, Bujrang, Ahmedabad, Gujarat 382430
GSTIN: 24AAWFN1522C1ZI
Email: nextech5644@gmail.com
Phone: +91 9974768873 | +91 9924317102 | +91 9601780070
WhatsApp: +91 9974768873

=== ABOUT ===
Nextech Fabricators is a leading industrial fabrication company based in Ahmedabad, Gujarat.
We specialize in design, manufacturing, and installation of industrial equipment and fabricated structures.
We serve construction, manufacturing, food processing, and chemical industries.

=== PRODUCTS ===

SILOS:
- Storage Silo - High-capacity bulk material storage
- Self Supported Silo - Independent structure with integrated support
- Bolted Silo - Modular, easy-assembly design
- Cement Silo - Specialized for cement with optimal flow system
- Fly Ash Silo - Dust-free fly ash storage and handling
- Weighing Type Silo - Integrated weighing for inventory control

SILO ACCESSORIES:
- Screw Conveyor - Material transport with variable speed control
- Dust Collector - Advanced dust collection for clean operations
- Butterfly Valve - Heavy-duty flanged valve for flow control
- Level Indicator - Material level monitoring system

OTHER PRODUCTS:
- MS Storage Tank - Mild steel tanks for liquids and bulk materials
- Bulker Unloading System - Pneumatic conveying with twin roots blower
- Heavy Plant Structure - Custom large-scale curved steel structures and ducting
- Dual Feeding System - Twin-screw feeding with integrated hopper

=== WHY CHOOSE US ===
- Expert team with years of industry experience
- Fully customized solutions for each client
- Premium grade materials
- State-of-the-art manufacturing equipment
- On-time project delivery
- Dedicated after-sales support

=== ORDERING / QUOTES ===
- All products are made to order and fully customizable.
- To get a quote, ask the user to share: product name, capacity/size requirements, and contact details.
- Typical lead time is 2-8 weeks depending on project complexity.
- We serve clients across India.

Keep answers short and helpful. Always end with an offer to connect them with our team for a quote or site visit.
"""

# ─────────────────────────────────────────────
#  Static File Serving
# ─────────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory(".", "index.html")

@app.route("/product_images/<path:filename>")
def product_images(filename):
    return send_from_directory("product_images", filename)


# ─────────────────────────────────────────────
#  Route - AI Chatbot  POST /api/chat
# ─────────────────────────────────────────────
@app.route("/api/chat", methods=["POST"])
def chat():
    """
    Expects JSON: { "message": "user text", "history": [...], "session_id": "abc" }
    Returns JSON: { "reply": "assistant text" }
    """
    data         = request.get_json(silent=True) or {}
    user_message = data.get("message", "").strip()
    history      = data.get("history", [])
    session_id   = data.get("session_id", "anon")

    if not user_message:
        return jsonify({"error": "Empty message"}), 400

    # Build messages list for OpenAI
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for turn in history[-10:]:          # keep last 10 turns for context
        if turn.get("role") in ("user", "assistant"):
            messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": user_message})

    try:
        client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",   # FREE & fast — change to "gemma2-9b-it" for lighter model
            messages=messages,
            max_tokens=512,
            temperature=0.7,
        )
        reply = response.choices[0].message.content

        # Log to DB
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        now = datetime.datetime.now().isoformat()
        c.execute("INSERT INTO chat_logs (session_id, role, message, created_at) VALUES (?,?,?,?)",
                  (session_id, "user", user_message, now))
        c.execute("INSERT INTO chat_logs (session_id, role, message, created_at) VALUES (?,?,?,?)",
                  (session_id, "assistant", reply, now))
        conn.commit()
        conn.close()

        return jsonify({"reply": reply})

    except Exception as e:
        err = str(e).lower()
        print(f"Chat error: {e}")
        if "auth" in err or "api_key" in err or "invalid" in err or "incorrect" in err or "401" in err:
            return jsonify({"reply": "API key not configured. Please contact us at nextech5644@gmail.com or call +91 9974768873."}), 200
        return jsonify({"reply": "Sorry, I am having trouble right now. Please call us at +91 9974768873 or WhatsApp us for instant help!"}), 200


# ─────────────────────────────────────────────
#  Route - Contact Form  POST /api/contact
# ─────────────────────────────────────────────
@app.route("/api/contact", methods=["POST"])
def contact():
    data    = request.get_json(silent=True) or {}
    name    = data.get("name", "").strip()
    email   = data.get("email", "").strip()
    phone   = data.get("phone", "").strip()
    message = data.get("message", "").strip()

    if not all([name, email, phone, message]):
        return jsonify({"success": False, "error": "All fields are required."}), 400

    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        "INSERT INTO inquiries (name, email, phone, message, type, created_at) VALUES (?,?,?,?,?,?)",
        (name, email, phone, message, "contact", datetime.datetime.now().isoformat())
    )
    conn.commit()
    conn.close()

    return jsonify({"success": True, "message": "Thank you! We will contact you soon."})


# ─────────────────────────────────────────────
#  Route - Quote Request  POST /api/quote
# ─────────────────────────────────────────────
@app.route("/api/quote", methods=["POST"])
def quote():
    data    = request.get_json(silent=True) or {}
    name    = data.get("name", "").strip()
    email   = data.get("email", "").strip()
    phone   = data.get("phone", "").strip()
    product = data.get("product", "").strip()
    message = data.get("message", "").strip()

    if not all([name, email, phone]):
        return jsonify({"success": False, "error": "Name, email, and phone are required."}), 400

    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        "INSERT INTO inquiries (name, email, phone, message, type, product, created_at) VALUES (?,?,?,?,?,?,?)",
        (name, email, phone, message or "Quote request", "quote", product, datetime.datetime.now().isoformat())
    )
    conn.commit()
    conn.close()

    return jsonify({"success": True, "message": "Quote request received! We will send you a detailed quote within 24 hours."})


# ─────────────────────────────────────────────
#  Route - Admin: View Inquiries
# ─────────────────────────────────────────────
@app.route("/api/admin/inquiries", methods=["GET"])
def admin_inquiries():
    secret = request.args.get("secret", "")
    if secret != "nextech2024":         # Change this password before going live!
        return jsonify({"error": "Unauthorized"}), 401

    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM inquiries ORDER BY created_at DESC")
    rows = [dict(row) for row in c.fetchall()]
    conn.close()

    return jsonify({"total": len(rows), "inquiries": rows})


# ─────────────────────────────────────────────
#  Route - Admin: Update Inquiry Status
# ─────────────────────────────────────────────
@app.route("/api/admin/inquiries/<int:inquiry_id>", methods=["PATCH"])
def update_inquiry(inquiry_id):
    secret = request.args.get("secret", "")
    if secret != "nextech2024":
        return jsonify({"error": "Unauthorized"}), 401

    data   = request.get_json(silent=True) or {}
    status = data.get("status")
    if status not in ("new", "in-progress", "closed"):
        return jsonify({"error": "Invalid status. Use: new / in-progress / closed"}), 400

    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("UPDATE inquiries SET status=? WHERE id=?", (status, inquiry_id))
    conn.commit()
    conn.close()

    return jsonify({"success": True})


# ─────────────────────────────────────────────
#  Route - Health Check
# ─────────────────────────────────────────────
@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({
        "status": "running",
        "model": "llama-3.3-70b-versatile (Groq)",
        "groq_key_set": bool(os.environ.get("GROQ_API_KEY")),
        "database": DB_FILE,
    })


# ─────────────────────────────────────────────
#  Entry Point
# ─────────────────────────────────────────────
if __name__ == "__main__":
    print("\n" + "="*55)
    print("  Nextech Fabricators Backend  -  Groq FREE Edition")
    print("="*55)
    print(f"  Website:  http://localhost:5000")
    print(f"  Health:   http://localhost:5000/api/health")
    print(f"  Admin:    http://localhost:5000/api/admin/inquiries?secret=nextech2024")
    print("="*55 + "\n")
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
