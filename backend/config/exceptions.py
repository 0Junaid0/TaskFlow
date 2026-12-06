from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """Wrap DRF errors in a consistent envelope."""
    response = exception_handler(exc, context)
    if response is None:
        return None

    code = getattr(exc, "default_code", "error")
    if isinstance(response.data, dict) and "detail" in response.data:
        message = str(response.data["detail"])
        details = {k: v for k, v in response.data.items() if k != "detail"}
    else:
        message = "Request failed."
        details = response.data

    response.data = {
        "error": {
            "code": str(code),
            "message": message,
            "details": details,
        }
    }
    return response
