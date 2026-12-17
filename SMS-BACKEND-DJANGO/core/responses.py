from rest_framework.response import Response


def ok(data=None, message=None, status_code=200, **extra):
    payload = {"success": True}
    if message is not None:
        payload["message"] = message
    if data is not None:
        payload["data"] = data
    payload.update(extra)
    return Response(payload, status=status_code)


def fail(message, status_code=400, **extra):
    payload = {"success": False, "message": str(message)}
    payload.update(extra)
    return Response(payload, status=status_code)
