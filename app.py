import os
import io
import uuid
import requests
import cv2
import numpy as np
from qrcode import make
from werkzeug.utils import secure_filename
from flask import (
    Flask, render_template, request, jsonify,
    send_file, url_for
)

# ---------------------------
# App setup
# ---------------------------
app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static",
    static_url_path="/static",
)
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # 25MB uploads

# ---------------------------
# Uploads / paths
# ---------------------------
UPLOAD_FOLDER = os.path.join(app.static_folder, "uploads")
OUTPUT_FOLDER = os.path.join(app.static_folder, "outputs")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)
ALLOWED_EXTS = {"png", "jpg", "jpeg", "webp"}

def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTS

# ---------------------------
# Local mock disease "model"
# ---------------------------
class SimpleColorStatsModel:
    """
    A mock classifier using simple color stats.
    Replace this with a real ML model later.
    """
    def predict(self, image_bgr):
        h, w = image_bgr.shape[:2]
        if h == 0 or w == 0:
            return {"label": "Unknown", "confidence": 0.0, "topk": []}

        # basic color stats
        mean_bgr = image_bgr.reshape(-1, 3).mean(axis=0)
        std_bgr = image_bgr.reshape(-1, 3).std(axis=0)

        red_mean = float(mean_bgr[2])
        overall_std = float(std_bgr.mean())

        # toy heuristic
        if red_mean > 140 and overall_std > 60:
            label = "Dermatitis"
            conf = min(0.95, 0.5 + (red_mean - 140) / 200 + overall_std / 300)
        else:
            label = "Healthy"
            conf = 0.75 - (overall_std / 500)
            conf = max(0.55, min(conf, 0.9))

        topk = [
            {"label": label, "confidence": float(conf)},
            {"label": "Mange", "confidence": 0.25},
            {"label": "Ringworm", "confidence": 0.20},
        ]
        return {"label": label, "confidence": float(conf), "topk": topk}

_MODEL = SimpleColorStatsModel()

def draw_label_on_image(img_bgr, text: str, origin=(20, 40)):
    """Draw a semi-opaque label box + white text."""
    overlay = img_bgr.copy()
    x, y = origin
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = 0.8
    thickness = 2

    (tw, th), _ = cv2.getTextSize(text, font, font_scale, thickness)
    pad = 10
    cv2.rectangle(
        overlay,
        (x - pad, y - th - pad),
        (x + tw + pad, y + pad),
        (0, 0, 0),
        -1,
    )
    cv2.addWeighted(overlay, 0.4, img_bgr, 0.6, 0, img_bgr)
    cv2.putText(img_bgr, text, (x, y), font, font_scale, (255, 255, 255), thickness, cv2.LINE_AA)
    return img_bgr

# ---------------------------
# Basic pages
# ---------------------------
@app.get("/")
def home():
    return render_template("index.html", active="home")

@app.get("/features")
def features():
    return render_template("features.html", active="features")

@app.get("/how")
def how():
    return render_template("how.html", active="how")

@app.get("/about")
def about():
    return render_template("about.html", active="about")

@app.get("/messenger")
def messenger():
    return render_template("messenger.html", active="messenger")

@app.get("/feeding")
def feeding_page():
    return render_template("feeding.html", active="feeding")

# ---------------------------
# Detect (Form + Submit) – local mock model
# ---------------------------
@app.get("/detect")
def detect_form():
    return render_template("detect.html", active="features")

@app.post("/detect")
def detect_submit():
    if "photo" not in request.files:
        return render_template("detect.html", active="features", error="No file part.")

    file = request.files["photo"]
    if not file or file.filename == "":
        return render_template("detect.html", active="features", error="No file selected.")

    if not allowed_file(file.filename):
        return render_template("detect.html", active="features", error="Unsupported file type. Use PNG/JPG/WEBP.")

    # Read bytes
    img_bytes = file.read()
    filename = secure_filename(file.filename)

    # Save original upload
    upload_path = os.path.join(UPLOAD_FOLDER, filename)
    with open(upload_path, "wb") as f:
        f.write(img_bytes)

    # Decode image via OpenCV
    try:
        nparr = np.frombuffer(img_bytes, dtype=np.uint8)
        image_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    except Exception as e:
        return render_template("detect.html", active="features", error=f"Failed to decode image: {e}")

    if image_bgr is None:
        return render_template("detect.html", active="features", error="Failed to decode image (None).")

    # Predict with local mock model
    pred = _MODEL.predict(image_bgr)  # {"label":..., "confidence":..., "topk":[...]}

    # Annotate & save
    annotated = draw_label_on_image(
        image_bgr.copy(),
        f"{pred['label']} ({pred['confidence']:.2f})"
    )
    name, ext = os.path.splitext(filename)
    out_name = f"{name}_disease{ext or '.jpg'}"
    out_path = os.path.join(OUTPUT_FOLDER, out_name)
    cv2.imwrite(out_path, annotated)

    annotated_url = url_for("static", filename=f"outputs/{out_name}")

    # Normalize items for the template
    items = pred.get("topk") or [{"label": pred["label"], "confidence": pred["confidence"]}]
    info = {"engine": "SimpleColorStatsModel (mock)", "note": "Replace with real model later"}
    raw_json = {"prediction": pred}

    return render_template(
        "detect_result.html",
        active="features",
        image_url=annotated_url,
        items=items,
        info=info,
        raw_json=raw_json
    )

# ---------------------------
# QR Code APIs / Page
# ---------------------------
@app.get("/api/qr-unique")
def api_qr_unique():
    tag = str(uuid.uuid4())
    img = make(tag)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")

@app.get("/api/qr")
def api_qr():
    text = (request.args.get("text") or "").strip()
    if not text:
        return jsonify({"ok": False, "error": "Missing ?text="}), 400
    img = make(text)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")

@app.get("/qr")
def qr_page():
    return render_template("qr.html", active="features")

# ---------------------------
# Feeding Advisor (server API)
# ---------------------------
@app.post("/api/feeding")
def api_feeding():
    data = request.get_json(force=True)
    animal = (data.get("animal") or "").strip()
    try:
        age = float(data.get("age", 0) or 0)
        weight = float(data.get("weight", 0) or 0)
    except ValueError:
        return jsonify({"ok": False, "error": "Age/weight must be numbers"}), 400
    activity = (data.get("activity") or "Low").strip()

    if not animal or weight <= 0:
        return jsonify({"ok": False, "error": "Invalid input"}), 400

    feed = weight * 0.03
    if activity == "Medium":
        feed *= 1.1
    elif activity == "High":
        feed *= 1.2
    if age < 1:
        feed *= 0.8

    return jsonify({"ok": True, "animal": animal, "recommended_kg": round(feed, 2)})

# ---------------------------
# VetGPT page + APIs
# ---------------------------
@app.get("/vetgpt")
def vetgpt_page():
    return render_template("vetgpt.html", active="vetgpt")

@app.get("/api/vetgpt-mode")
def vetgpt_mode():
    # Mirror your earlier behavior: returns {"mode": "ai"} if HF_TOKEN is set
    return jsonify({"mode": "ai" if os.environ.get("HF_TOKEN") else "rules"})

HF_CHAT_API = "https://router.huggingface.co/v1/chat/completions"
HF_MODEL = "Qwen/Qwen3-Coder-480B-A35B-Instruct:cerebras"

SYSTEM_PROMPT = (
    "You are VetGPT, a friendly and professional veterinary doctor. "
    "You answer questions about any animals — including pets, farm animals, birds, and wildlife. "
    "Provide helpful information about common diseases, symptoms, general care, and prevention. "
    "Keep answers short (under 60 words), clear, and reassuring. "
    "If the case sounds serious, recommend urgent veterinary care. "
    "Prefer replying in the same language as the question (English or Bengali). "
    "Never give harmful or unsafe instructions."
)

def rule_based_vet_reply(text: str) -> str:
    t = (text or "").lower()
    if any(w in t for w in ["hour", "open", "close"]):
        return "Sat–Thu 9:00–18:00 (closed Friday). For emergencies, contact your nearest ER vet."
    if any(w in t for w in ["price", "cost", "fee"]):
        return "General consults start at 500 BDT. Procedures vary; please call for a quote."
    if any(w in t for w in ["appointment", "book"]):
        return "You can book by phone or WhatsApp. Same-day slots are limited."
    if "vaccine" in t:
        return "We provide core vaccines for dogs/cats and seasonal livestock campaigns."
    if "deworm" in t:
        return "We offer deworming; frequency depends on age and risk—ask our staff."
    if any(w in t for w in ["species","dog","cat","goat","cow","sheep","horse","rabbit","camel","buffalo"]):
        return "We treat small animals and select livestock (dogs, cats, goats, cows, sheep)."
    if "emergency" in t:
        return "If urgent (bleeding, poisoning, breathing trouble), go to the nearest ER vet immediately."
    if any(w in t for w in ["location", "address"]):
        return "We’re near the city bazar, Road 12, Block B. Parking available."
    if any(w in t for w in ["contact", "phone", "whatsapp"]):
        return "Phone: 01234-567890 • WhatsApp: +8801XXXXXXXXX • Email: hello@dailyvet.example"
    return "I can help with hours, services, pricing, appointments, vaccinations, and emergencies. What do you need?"

@app.post("/api/vetgpt")
def api_vetgpt():
    data = request.get_json(force=True)
    user_msg = (data.get("message") or "").strip()
    if not user_msg:
        return jsonify({"ok": False, "error": "Empty message"}), 400

    hf_token = os.environ.get("HF_TOKEN")
    if not hf_token:
        return jsonify({"ok": True, "reply": rule_based_vet_reply(user_msg)})

    headers = {
        "Authorization": f"Bearer {hf_token}",
        "Accept": "application/json",
        "Accept-Encoding": "identity",
    }
    payload = {
        "model": HF_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        "temperature": 0.2,
        "max_tokens": 256,
        "top_p": 0.9,
        "stream": False,
    }

    try:
        r = requests.post(HF_CHAT_API, headers=headers, json=payload, timeout=60)
    except requests.Timeout:
        return jsonify({"ok": True, "reply": "The AI took too long to respond. Please try again."})
    except requests.RequestException:
        return jsonify({"ok": True, "reply": rule_based_vet_reply(user_msg)})

    if r.status_code == 200:
        try:
            resp = r.json()
            reply = resp["choices"][0]["message"]["content"].strip()
            if reply:
                return jsonify({"ok": True, "reply": reply})
        except Exception:
            pass
        return jsonify({"ok": True, "reply": rule_based_vet_reply(user_msg)})

    if r.status_code == 401:
        return jsonify({"ok": True, "reply": "Auth error with Hugging Face token. Check HF_TOKEN."})
    if r.status_code == 429:
        return jsonify({"ok": True, "reply": "Model rate-limited. Please try again shortly."})
    if r.status_code in (503, 524):
        return jsonify({"ok": True, "reply": "Model is warming up. Please try again in a few seconds."})

    return jsonify({"ok": True, "reply": rule_based_vet_reply(user_msg)})

# ---------------------------
# Simple messenger demo API
# ---------------------------
@app.post("/api/chat")
def api_chat():
    data = request.get_json(force=True)
    msg = (data.get("message") or "").strip().lower()
    if not msg:
        return jsonify({"ok": False, "error": "Empty message"}), 400

    if "hello" in msg or "hi" in msg:
        reply = "Hello! How can I help your animals today?"
    elif "feed" in msg or "diet" in msg:
        reply = "You can use the Smart Feeding Advisor on the Features page."
    elif "vet" in msg or "emergency" in msg:
        reply = "If this is urgent, please contact a local veterinarian immediately."
    else:
        reply = "Got it! I’m here to help."

    return jsonify({"ok": True, "reply": reply})

# ---------------------------
# Main
# ---------------------------
if __name__ == "__main__":
    # Make sure deps are installed:
    # pip install flask qrcode Pillow numpy opencv-python-headless requests
    app.run(debug=True)
