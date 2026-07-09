import time

from flask import Blueprint, render_template, request, redirect, url_for, jsonify
from markupsafe import Markup

from auth import login_required, current_user
from firebase_client import db
from services.plants import suggest_plants
from services.light_analysis import analyze_light
from services.weather import fetch_citizen_weather, citizen_weather_message

bp = Blueprint("citizen", __name__, url_prefix="/citizen")


def _slots():
    slots = []
    for row in range(4):
        for col in range(6):
            x = 35 + col * 62 + (0 if row % 2 == 0 else 20)
            y = 30 + row * 52
            slots.append((x, y))
    return slots


def _load_state(uid):
    ref = db().collection("citizenStates").document(uid)
    snap = ref.get()
    if snap.exists:
        return snap.to_dict()
    initial = {"points": 0, "trees": []}
    ref.set(initial)
    return initial


def _save_state(uid, state):
    db().collection("citizenStates").document(uid).set(state)


def _render_map_svg(trees):
    slots = _slots()
    parts = []
    for x, y in slots:
        parts.append(
            f'<rect x="{x-16}" y="{y-14}" width="32" height="26" rx="5" '
            f'fill="#fff" stroke="#DED0AF" stroke-width="1.2"/>'
        )
    for i, tree in enumerate(trees):
        x, y = slots[i % len(slots)]
        parts.append(
            f'<g class="tree-marker">'
            f'<circle class="glow" cx="{x}" cy="{y}" r="9" fill="#55692F"/>'
            f'<circle cx="{x}" cy="{y}" r="5" />'
            f'<title>{tree["name"]} \U0001F333</title>'
            f'</g>'
        )
    return Markup("".join(parts))


@bp.route("")
@login_required("citizen")
def dashboard():
    user = current_user()
    state = _load_state(user["uid"])
    weather = fetch_citizen_weather()
    weather_message = citizen_weather_message(weather)
    recent_trees = list(reversed(state["trees"][-5:]))

    return render_template(
        "citizen.html",
        points=state["points"],
        trees_count=len(state["trees"]),
        map_svg=_render_map_svg(state["trees"]),
        recent_trees=recent_trees,
        weather_message=weather_message,
    )


@bp.route("/analyze-light", methods=["POST"])
@login_required("citizen")
def analyze_light_route():
    pixels = request.get_json(silent=True, force=True) or {}
    result = analyze_light(pixels.get("pixels", []))
    if result is None:
        return jsonify({"error": "no_pixels"}), 400
    return jsonify(result)


@bp.route("/suggest-plants", methods=["POST"])
@login_required("citizen")
def suggest_plants_route():
    body = request.get_json(silent=True, force=True) or {}
    plants = suggest_plants(body.get("light"), body.get("space"))
    return jsonify({"plants": plants})


@bp.route("/plant-tree", methods=["POST"])
@login_required("citizen")
def plant_tree():
    user = current_user()
    name = request.form.get("name", "").strip() or "مواطن مجهول"
    state = _load_state(user["uid"])
    state["trees"].append({"name": name, "ts": int(time.time() * 1000)})
    state["points"] += 10
    _save_state(user["uid"], state)
    return redirect(url_for("citizen.dashboard", planted=1))
