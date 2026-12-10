import hashlib
import json

import pytest

from local_auth import (
    LocalAuthError,
    authenticate_user,
    register_user,
)


def test_register_and_authenticate_local_account(tmp_path):
    users_path = tmp_path / "users.json"

    created = register_user("Moviegoer", "MovieGoer@example.com", "correct-horse", users_path)
    signed_in = authenticate_user("moviegoer@example.com", "correct-horse", users_path)
    stored_users = json.loads(users_path.read_text(encoding="utf-8"))

    assert created == {"name": "Moviegoer", "email": "moviegoer@example.com"}
    assert signed_in == created
    assert stored_users[0]["password_algorithm"] == "pbkdf2_sha256"
    assert "correct-horse" not in users_path.read_text(encoding="utf-8")

    with pytest.raises(LocalAuthError, match="Incorrect email or password"):
        authenticate_user("moviegoer@example.com", "wrong-password", users_path)


def test_registration_rejects_duplicate_email_case_insensitively(tmp_path):
    users_path = tmp_path / "users.json"
    register_user("Moviegoer", "moviegoer@example.com", "correct-horse", users_path)

    with pytest.raises(LocalAuthError, match="already exists"):
        register_user("Another name", "MOVIEGOER@example.com", "another-password", users_path)


@pytest.mark.parametrize("reverse_salt_order", [False, True])
def test_legacy_sha256_account_is_upgraded_after_successful_login(
    tmp_path, reverse_salt_order
):
    users_path = tmp_path / "users.json"
    legacy_password = "correct-horse"
    salt = "0123456789abcdef0123456789abcdef"
    hash_input = (
        salt + legacy_password if reverse_salt_order else legacy_password + salt
    )
    digest = hashlib.sha256(hash_input.encode("utf-8")).hexdigest()
    users_path.write_text(
        json.dumps(
            [
                {
                    "name": "Legacy User",
                    "email": "legacy@example.com",
                    "password_salt": salt,
                    "password_hash": digest,
                }
            ]
        ),
        encoding="utf-8",
    )

    signed_in = authenticate_user("legacy@example.com", legacy_password, users_path)
    stored_user = json.loads(users_path.read_text(encoding="utf-8"))[0]

    assert signed_in == {"name": "Legacy User", "email": "legacy@example.com"}
    assert stored_user["password_algorithm"] == "pbkdf2_sha256"
    assert stored_user["password_hash"] != digest
    assert authenticate_user("legacy@example.com", legacy_password, users_path) == signed_in


def test_invalid_account_store_is_not_replaced(tmp_path):
    users_path = tmp_path / "users.json"
    invalid_contents = "{invalid json"
    users_path.write_text(invalid_contents, encoding="utf-8")

    with pytest.raises(LocalAuthError, match="invalid JSON"):
        register_user("Moviegoer", "moviegoer@example.com", "correct-horse", users_path)

    assert users_path.read_text(encoding="utf-8") == invalid_contents
