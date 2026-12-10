import hashlib
import hmac
import json
import os
import re
import secrets
import tempfile
import threading
from pathlib import Path
from typing import Dict, List, Optional, Tuple


_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_HASH_ITERATIONS = 310_000
_MAX_HASH_ITERATIONS = 2_000_000
_PBKDF2_ALGORITHM = "pbkdf2_sha256"
_LEGACY_ALGORITHM = "legacy_sha256"
_USERS_PATH = Path(__file__).with_name("users.json")
_USERS_LOCK = threading.RLock()


class LocalAuthError(Exception):
    """A safe, user-displayable local authentication error."""


def validate_email(email: str) -> None:
    if not isinstance(email, str) or not _EMAIL_PATTERN.fullmatch(email.strip()):
        raise LocalAuthError("Enter a valid email address.")


def validate_password(password: str) -> None:
    if not isinstance(password, str) or len(password) < 8:
        raise LocalAuthError("Your password must be at least 8 characters.")
    if len(password) > 128:
        raise LocalAuthError("Your password must be no more than 128 characters.")


def _read_users(users_path: Path) -> List[dict]:
    try:
        contents = users_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise LocalAuthError("Local account storage could not be read.") from exc

    try:
        users = json.loads(contents)
    except json.JSONDecodeError as exc:
        raise LocalAuthError("Local account storage is invalid JSON.") from exc

    if not isinstance(users, list):
        raise LocalAuthError("Local account storage has an invalid format.")

    for user in users:
        if (
            not isinstance(user, dict)
            or not isinstance(user.get("name"), str)
            or not isinstance(user.get("email"), str)
            or not isinstance(user.get("password_salt"), str)
            or not isinstance(user.get("password_hash"), str)
        ):
            raise LocalAuthError("Local account storage has an invalid account record.")
        if user.get("password_algorithm", _LEGACY_ALGORITHM) not in (
            _LEGACY_ALGORITHM,
            _PBKDF2_ALGORITHM,
        ):
            raise LocalAuthError("Local account storage uses an unsupported password hash.")
        if user.get("password_algorithm") == _PBKDF2_ALGORITHM:
            iterations = user.get("password_iterations")
            if (
                not isinstance(iterations, int)
                or not 1 <= iterations <= _MAX_HASH_ITERATIONS
            ):
                raise LocalAuthError("Local account storage has invalid password settings.")
    return users


def _write_users(users_path: Path, users: List[dict]) -> None:
    temporary_path: Optional[Path] = None
    try:
        users_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=users_path.parent,
            prefix=f".{users_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            json.dump(users, temporary_file, indent=2)
            temporary_file.write("\n")
        os.replace(temporary_path, users_path)
    except OSError as exc:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except OSError:
                pass
        raise LocalAuthError("Local account storage could not be saved.") from exc


def _set_password(user: dict, password: str) -> None:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, _HASH_ITERATIONS
    )
    user["password_salt"] = salt.hex()
    user["password_hash"] = digest.hex()
    user["password_algorithm"] = _PBKDF2_ALGORITHM
    user["password_iterations"] = _HASH_ITERATIONS


def _verify_password(user: dict, password: str) -> Tuple[bool, bool]:
    try:
        salt = bytes.fromhex(user["password_salt"])
        stored_hash = user["password_hash"]
    except ValueError as exc:
        raise LocalAuthError("Local account storage has an invalid password hash.") from exc

    if user.get("password_algorithm") == _PBKDF2_ALGORITHM:
        actual_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            user["password_iterations"],
        ).hex()
        return hmac.compare_digest(actual_hash, stored_hash), False

    password_bytes = password.encode("utf-8")
    salt_text = user["password_salt"]
    legacy_hashes = (
        hashlib.sha256(password_bytes + salt_text.encode("ascii")).hexdigest(),
        hashlib.sha256(salt_text.encode("ascii") + password_bytes).hexdigest(),
    )
    valid = any(hmac.compare_digest(candidate, stored_hash) for candidate in legacy_hashes)
    return valid, valid


def _public_user(user: dict) -> Dict[str, str]:
    return {"name": user["name"], "email": user["email"].strip().lower()}


def register_user(
    name: str, email: str, password: str, users_path: Path = _USERS_PATH
) -> Dict[str, str]:
    clean_name = name.strip() if isinstance(name, str) else ""
    normalized_email = email.strip().lower() if isinstance(email, str) else ""
    if not clean_name:
        raise LocalAuthError("Please enter your name.")
    validate_email(normalized_email)
    validate_password(password)

    with _USERS_LOCK:
        users = _read_users(users_path)
        if any(user["email"].strip().lower() == normalized_email for user in users):
            raise LocalAuthError("An account with that email already exists.")

        user = {"name": clean_name, "email": normalized_email}
        _set_password(user, password)
        users.append(user)
        _write_users(users_path, users)
    return _public_user(user)


def authenticate_user(
    email: str, password: str, users_path: Path = _USERS_PATH
) -> Dict[str, str]:
    normalized_email = email.strip().lower() if isinstance(email, str) else ""
    validate_email(normalized_email)
    if not isinstance(password, str) or not password:
        raise LocalAuthError("Enter your password.")

    with _USERS_LOCK:
        users = _read_users(users_path)
        for user in users:
            if user["email"].strip().lower() != normalized_email:
                continue
            valid, needs_rehash = _verify_password(user, password)
            if not valid:
                break
            if needs_rehash:
                _set_password(user, password)
                _write_users(users_path, users)
            return _public_user(user)

    raise LocalAuthError("Incorrect email or password.")
