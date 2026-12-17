import base64
import hashlib
import hmac
import json
import os
import urllib.request
import uuid

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from core.responses import fail, ok

ESEWA_TEST_URL = "https://rc-epay.esewa.com.np/api/epay/main/v2/form"
ESEWA_TEST_SECRET = os.getenv("ESEWA_SECRET_KEY", "8gBm/:&EnhH.1/q")
ESEWA_PRODUCT_CODE = os.getenv("ESEWA_PRODUCT_CODE", "EPAYTEST")

KHALTI_INITIATE_URL = "https://a.khalti.com/api/v2/epayment/initiate/"
KHALTI_SECRET_KEY = os.getenv("KHALTI_SECRET_KEY", "live_secret_key_68791341fdd94846a146f0457ff7b455")


def _esewa_signature(total_amount: str, transaction_uuid: str, product_code: str) -> str:
    msg = f"total_amount={total_amount},transaction_uuid={transaction_uuid},product_code={product_code}"
    digest = hmac.new(ESEWA_TEST_SECRET.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def esewa_initiate_view(request):
    amount = str(request.data.get("amount") or "").strip()
    if not amount:
        return fail("amount is required")
    tx_uuid = str(uuid.uuid4())
    frontend_url = request.data.get("returnUrl") or "http://localhost:8080/parent-fees"
    sig = _esewa_signature(amount, tx_uuid, ESEWA_PRODUCT_CODE)
    fields = {
        "amount": amount,
        "tax_amount": "0",
        "total_amount": amount,
        "transaction_uuid": tx_uuid,
        "product_code": ESEWA_PRODUCT_CODE,
        "product_service_charge": "0",
        "product_delivery_charge": "0",
        "success_url": f"{frontend_url}?gateway=esewa&status=success&tx={tx_uuid}",
        "failure_url": f"{frontend_url}?gateway=esewa&status=failed&tx={tx_uuid}",
        "signed_field_names": "total_amount,transaction_uuid,product_code",
        "signature": sig,
    }
    return ok({"formUrl": ESEWA_TEST_URL, "fields": fields})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def khalti_initiate_view(request):
    amount_npr = float(request.data.get("amount") or 0)
    if amount_npr <= 0:
        return fail("amount must be > 0")
    frontend_url = request.data.get("returnUrl") or "http://localhost:8080/parent-fees"
    order_id = str(uuid.uuid4())[:12]
    payload = json.dumps({
        "return_url": f"{frontend_url}?gateway=khalti&status=success&order={order_id}",
        "website_url": "http://localhost:8080",
        "amount": int(amount_npr * 100),  # Khalti expects paisa
        "purchase_order_id": order_id,
        "purchase_order_name": request.data.get("title") or "School Fee Payment",
    }).encode("utf-8")

    try:
        req = urllib.request.Request(
            KHALTI_INITIATE_URL,
            data=payload,
            headers={
                "Authorization": f"Key {KHALTI_SECRET_KEY}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return ok({"paymentUrl": data.get("payment_url"), "pidx": data.get("pidx")})
    except Exception as exc:
        # Sandbox fallback URL so dev UI can still demonstrate external redirect
        return ok({
            "paymentUrl": f"https://test-pay.khalti.com/?pidx=sandbox-{order_id}",
            "pidx": f"sandbox-{order_id}",
            "note": f"Sandbox fallback ({exc})",
        })
