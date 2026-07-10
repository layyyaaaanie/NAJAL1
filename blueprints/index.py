import re

from flask import Blueprint, render_template, request, redirect, url_for
from firebase_admin import firestore as admin_firestore

from auth import login_user, logout_user
from firebase_client import (
    db, synthetic_email, sign_in_with_password, sign_up_with_password,
    auth_error_message, AuthError,
)

bp = Blueprint("index", __name__)

ROLE = "municipality"

PHONE_RE = re.compile(r"0?5[0-9]{8}")


def _normalize_phone(value):
    return "".join(ch for ch in value.strip() if ch.isdigit())


def _is_valid_saudi_phone(value):
    return bool(PHONE_RE.fullmatch(value))


def _render(active_tab, **overrides):
    ctx = {
        "active_tab": active_tab,
        "login_error": None, "login_phone": "",
        "signup_error": None, "signup_name": "", "signup_phone": "",
    }
    ctx.update(overrides)
    return render_template("index.html", **ctx)


@bp.route("/")
def role_screen():
    return _render("login")


@bp.route("/auth/login", methods=["POST"])
def login():
    phone = _normalize_phone(request.form.get("phone", ""))
    password = request.form.get("password", "")

    if not _is_valid_saudi_phone(phone):
        return _render("login", login_error="أدخل رقم جوال سعودي صحيح (05xxxxxxxx)", login_phone=phone)
    if len(password) < 4:
        return _render("login", login_error="أدخل كلمة المرور", login_phone=phone)

    email = synthetic_email(phone, ROLE)
    try:
        result = sign_in_with_password(email, password)
    except AuthError as e:
        return _render("login", login_error=auth_error_message(e.code), login_phone=phone)

    uid = result["localId"]
    profile_snap = db().collection("users").document(uid).get()
    if not profile_snap.exists or profile_snap.to_dict().get("role") != ROLE:
        return _render(
            "login",
            login_error=auth_error_message("INVALID_LOGIN_CREDENTIALS"),
            login_phone=phone,
        )

    profile = profile_snap.to_dict()
    login_user(uid, ROLE, profile["name"], profile["phone"])
    return redirect(url_for("municipality.dashboard"))


@bp.route("/auth/signup", methods=["POST"])
def signup():
    name = request.form.get("name", "").strip()
    phone = _normalize_phone(request.form.get("phone", ""))
    password = request.form.get("password", "")
    password2 = request.form.get("password2", "")

    def error(msg):
        return _render("signup", signup_error=msg, signup_name=name, signup_phone=phone)

    if len(name) < 3:
        return error("أدخل اسمك كاملًا")
    if not _is_valid_saudi_phone(phone):
        return error("أدخل رقم جوال سعودي صحيح (05xxxxxxxx)")
    if len(password) < 8:
        return error("كلمة المرور يجب ألا تقل عن 8 أحرف")
    if password != password2:
        return error("كلمتا المرور غير متطابقتين")

    email = synthetic_email(phone, ROLE)
    try:
        result = sign_up_with_password(email, password)
    except AuthError as e:
        return error(auth_error_message(e.code))

    uid = result["localId"]
    db().collection("users").document(uid).set({
        "name": name,
        "phone": phone,
        "role": ROLE,
        "createdAt": admin_firestore.SERVER_TIMESTAMP,
    })
    login_user(uid, ROLE, name, phone)
    return redirect(url_for("municipality.dashboard"))


@bp.route("/auth/logout", methods=["POST"])
def logout():
    logout_user()
    return redirect(url_for("index.role_screen"))
