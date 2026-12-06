from rest_framework import exceptions

from config.exceptions import custom_exception_handler


def test_detail_errors_are_wrapped_in_envelope():
    response = custom_exception_handler(exceptions.NotAuthenticated(), {})
    assert response.status_code == 401
    assert response.data == {
        "error": {
            "code": "not_authenticated",
            "message": "Authentication credentials were not provided.",
            "details": {},
        }
    }


def test_validation_errors_are_wrapped_with_field_details():
    exc = exceptions.ValidationError({"email": ["This field is required."]})
    response = custom_exception_handler(exc, {})
    assert response.status_code == 400
    assert response.data["error"]["code"] == "invalid"
    assert response.data["error"]["message"] == "Request failed."
    assert response.data["error"]["details"] == {"email": ["This field is required."]}


def test_non_drf_exceptions_are_left_to_django():
    assert custom_exception_handler(RuntimeError("boom"), {}) is None
