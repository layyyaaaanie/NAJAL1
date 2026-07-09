import requests
import firebase_admin
from firebase_admin import credentials, firestore

from config import Config

_app = None
_db = None


def init_firebase():
    """Initialize the Firebase Admin SDK once, using the service account
    key the project owner must download from the Firebase console."""
    global _app, _db
    if _app is not None:
        return
    cred = credentials.Certificate(Config.FIREBASE_SERVICE_ACCOUNT_PATH)
    _app = firebase_admin.initialize_app(cred)
    _db = firestore.client()


def db():
    if _db is None:
        init_firebase()
    return _db


def synthetic_email(phone, role):
    """Same scheme as the JS syntheticEmail(): allows one phone number to
    hold separate accounts per role."""
    return f"{phone}.{role}@najal.local"


IDENTITY_TOOLKIT_URL = "https://identitytoolkit.googleapis.com/v1/accounts"


class AuthError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _call_identity_toolkit(endpoint, email, password):
    url = f"{IDENTITY_TOOLKIT_URL}:{endpoint}?key={Config.FIREBASE_WEB_API_KEY}"
    resp = requests.post(
        url,
        json={"email": email, "password": password, "returnSecureToken": True},
        timeout=10,
    )
    data = resp.json()
    if resp.status_code != 200:
        raise AuthError(data.get("error", {}).get("message", "UNKNOWN_ERROR"))
    return data


def sign_in_with_password(email, password):
    """Mirrors signInWithEmailAndPassword() via the Identity Toolkit REST API."""
    return _call_identity_toolkit("signInWithPassword", email, password)


def sign_up_with_password(email, password):
    """Mirrors createUserWithEmailAndPassword() via the Identity Toolkit REST API."""
    return _call_identity_toolkit("signUp", email, password)


AUTH_ERROR_MESSAGES = {
    "EMAIL_EXISTS": "رقم الجوال مسجّل مسبقًا لهذه الصفة، سجّل الدخول بدلًا من ذلك",
    "WEAK_PASSWORD : Password should be at least 6 characters": "كلمة المرور ضعيفة جدًا، اختر كلمة أقوى",
    "INVALID_LOGIN_CREDENTIALS": "رقم الجوال أو كلمة المرور غير صحيحة، أو لا يوجد حساب بهذا الرقم لهذه الصفة",
    "EMAIL_NOT_FOUND": "رقم الجوال أو كلمة المرور غير صحيحة، أو لا يوجد حساب بهذا الرقم لهذه الصفة",
    "INVALID_PASSWORD": "رقم الجوال أو كلمة المرور غير صحيحة، أو لا يوجد حساب بهذا الرقم لهذه الصفة",
    "TOO_MANY_ATTEMPTS_TRY_LATER": "محاولات كثيرة متتالية، حاول لاحقًا",
}


def auth_error_message(code):
    for prefix, message in AUTH_ERROR_MESSAGES.items():
        if code.startswith(prefix.split(" ")[0]):
            return message
    return "حدث خطأ غير متوقع، الرجاء المحاولة مرة أخرى"
