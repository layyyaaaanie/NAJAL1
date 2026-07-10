import re
from functools import wraps

from flask import session, redirect, url_for

PHONE_RE = re.compile(r"0?5[0-9]{8}")


def normalize_phone(value):
    return "".join(ch for ch in value.strip() if ch.isdigit())


def is_valid_saudi_phone(value):
    return bool(PHONE_RE.fullmatch(value))


def login_user(uid, role, name, phone):
    session["uid"] = uid
    session["role"] = role
    session["name"] = name
    session["phone"] = phone


def logout_user():
    session.clear()


def current_user():
    if "uid" not in session:
        return None
    return {
        "uid": session["uid"],
        "role": session["role"],
        "name": session["name"],
        "phone": session["phone"],
    }


def login_required(role):
    """Mirrors the onAuthStateChanged + Firestore role check that guarded
    each dashboard page in the JS version."""

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user or user["role"] != role:
                return redirect(url_for("index.role_screen", role=role))
            return view(*args, **kwargs)

        return wrapped

    return decorator
