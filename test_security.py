from security import (
    generate_otp_code,
    generate_session_token,
    hash_password,
    verify_password,
)


def test_hash_password_differs_from_plain():
    hashed = hash_password("mypassword123")
    assert hashed != "mypassword123"


def test_verify_password_accepts_correct_password():
    hashed = hash_password("mypassword123")
    assert verify_password("mypassword123", hashed) is True


def test_verify_password_rejects_wrong_password():
    hashed = hash_password("mypassword123")
    assert verify_password("wrongpassword", hashed) is False


def test_generate_session_token_is_unique():
    token_a = generate_session_token()
    token_b = generate_session_token()
    assert token_a != token_b
    assert len(token_a) > 0


def test_generate_otp_code_is_six_digits():
    otp = generate_otp_code()
    assert len(otp) == 6
    assert otp.isdigit()
