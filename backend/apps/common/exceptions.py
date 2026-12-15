from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """Normalize DRF error responses while preserving field validation errors."""
    response = exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(response.data, dict) and "detail" not in response.data:
        response.data = {
            "detail": "Validation failed. Please check the highlighted fields.",
            "errors": response.data,
        }
    return response
