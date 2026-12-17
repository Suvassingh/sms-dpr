from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated
from rest_framework.response import Response
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return Response(
            {"success": False, "message": str(exc) or "Internal server error"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    if isinstance(exc, NotAuthenticated):
        return Response(
            {"success": False, "message": "Not authorized. No token."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    if isinstance(exc, AuthenticationFailed):
        detail = exc.detail
        msg = str(detail) if not isinstance(detail, (list, dict)) else "Invalid token."
        return Response(
            {"success": False, "message": msg},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    data = response.data
    if isinstance(data, dict):
        if "message" in data:
            msg = data["message"]
        elif "detail" in data:
            msg = str(data["detail"])
        else:
            # Flatten first validation error cleanly
            first_key = next(iter(data))
            first_val = data[first_key]
            if isinstance(first_val, list) and first_val:
                msg = f"{first_key}: {first_val[0]}"
            else:
                msg = f"{first_key}: {first_val}"
    elif isinstance(data, list) and data:
        msg = str(data[0])
    else:
        msg = "Request failed."

    return Response({"success": False, "message": msg}, status=response.status_code)
