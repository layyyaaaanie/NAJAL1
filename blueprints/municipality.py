from flask import Blueprint, render_template, request, redirect, url_for, jsonify

from auth import login_required
from firebase_client import db
from services.neighborhoods import (
    NEIGHBORHOODS, OTHER_NEIGHBORHOODS, NEED_TAG_LABEL, by_id, pick_recommendation,
)
from services.weather import fetch_municipality_weather, municipality_weather_strip

bp = Blueprint("municipality", __name__, url_prefix="/municipality")

REQUESTS_COLLECTION = "municipalityRequests"
TYPE_LABELS = {"tree": "طلب تشجير 🌳", "permit": "ترخيص قص شجرة ✂️", "report": "بلاغ ضرر ⚠️"}
STATUS_LABELS = {"pending": "قيد المراجعة", "approved": "مقبول", "rejected": "مرفوض"}

SEED_REQUESTS = [
    {"id": "r1", "name": "عبدالله الجهني", "districtId": "ulya", "type": "tree", "date": "قبل يومين", "status": "pending"},
    {"id": "r2", "name": "منيرة العتيبي", "districtId": "jumayana", "type": "tree", "date": "قبل 3 أيام", "status": "pending"},
    {"id": "r3", "name": "سعود القحطاني", "districtId": "naqeSharqi", "type": "permit", "date": "قبل يوم", "status": "pending"},
    {"id": "r4", "name": "هيا الدوسري", "districtId": "mishaal", "type": "report", "date": "اليوم", "status": "pending"},
    {"id": "r5", "name": "ماجد الشمري", "districtId": "subaikhiya", "type": "tree", "date": "قبل أسبوع", "status": "approved"},
    {"id": "r6", "name": "نورة السبيعي", "districtId": "bishrRawda", "type": "tree", "date": "قبل يومين", "status": "pending"},
    {"id": "r7", "name": "فهد المطيري", "districtId": "iskan", "type": "permit", "date": "قبل 4 أيام", "status": "rejected"},
]


def _ensure_seed_requests():
    existing = list(db().collection(REQUESTS_COLLECTION).limit(1).stream())
    if existing:
        return
    batch = db().batch()
    for req in SEED_REQUESTS:
        ref = db().collection(REQUESTS_COLLECTION).document(req["id"])
        batch.set(ref, {k: v for k, v in req.items() if k != "id"})
    batch.commit()


def _load_requests():
    docs = db().collection(REQUESTS_COLLECTION).stream()
    return [{"id": d.id, **d.to_dict()} for d in docs]


@bp.route("")
@login_required("municipality")
def dashboard():
    _ensure_seed_requests()
    weather = fetch_municipality_weather()

    counts = {"high": 0, "mid": 0, "low": 0}
    for n in NEIGHBORHOODS:
        counts[n["category"]] += 1

    requests_ = _load_requests()
    for r in requests_:
        district = by_id(r["districtId"])
        r["district_name"] = district["name"]
        r["type_label"] = TYPE_LABELS[r["type"]]
        r["status_label"] = STATUS_LABELS[r["status"]]
        if r["type"] == "tree" and r["status"] == "approved":
            r["recommendation"] = pick_recommendation(district, weather)
        else:
            r["recommendation"] = None

    return render_template(
        "municipality.html",
        neighborhoods=NEIGHBORHOODS,
        need_tag_label=NEED_TAG_LABEL,
        other_neighborhoods=OTHER_NEIGHBORHOODS,
        counts=counts,
        weather_strip=municipality_weather_strip(weather),
        requests=requests_,
    )


@bp.route("/recommendation/<district_id>")
@login_required("municipality")
def recommendation(district_id):
    district = by_id(district_id)
    if district is None:
        return jsonify({"error": "unknown_district"}), 404
    weather = fetch_municipality_weather()
    rec = pick_recommendation(district, weather)
    return jsonify({
        "district": {"id": district["id"], "name": district["name"], "category": district["category"],
                      "green_count": district["green_count"]},
        "need_tag_label": NEED_TAG_LABEL[district["category"]],
        "recommendation": rec,
    })


@bp.route("/requests/<request_id>/approve", methods=["POST"])
@login_required("municipality")
def approve_request(request_id):
    db().collection(REQUESTS_COLLECTION).document(request_id).update({"status": "approved"})
    return redirect(url_for("municipality.dashboard"))


@bp.route("/requests/<request_id>/reject", methods=["POST"])
@login_required("municipality")
def reject_request(request_id):
    db().collection(REQUESTS_COLLECTION).document(request_id).update({"status": "rejected"})
    return redirect(url_for("municipality.dashboard"))
