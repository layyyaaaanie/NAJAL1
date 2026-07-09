from flask import Blueprint, render_template, request, jsonify

from auth import login_required
from services.crop_diagnosis import average_frames, diagnose, diagnose_preset
from services.pest_alerts import alerts_for_location

bp = Blueprint("farmer", __name__, url_prefix="/farmer")


@bp.route("")
@login_required("farmer")
def dashboard():
    alerts = alerts_for_location()
    return render_template("farmer.html", alerts=alerts)


@bp.route("/diagnose-crop", methods=["POST"])
@login_required("farmer")
def diagnose_crop():
    body = request.get_json(silent=True, force=True) or {}
    if "sample" in body:
        result = diagnose_preset(body["sample"])
        if result is None:
            return jsonify({"error": "invalid_sample"}), 400
        return jsonify(result)

    frames = body.get("frames") or []
    if not frames:
        return jsonify({"error": "no_frames"}), 400
    ratios = average_frames(frames)
    return jsonify(diagnose(ratios))


@bp.route("/pest-alerts", methods=["POST"])
@login_required("farmer")
def pest_alerts():
    body = request.get_json(silent=True, force=True) or {}
    lat = body.get("lat")
    lon = body.get("lon")
    alerts = alerts_for_location(lat, lon)
    return jsonify({"alerts": alerts, "located": lat is not None and lon is not None})
