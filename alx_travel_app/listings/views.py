import os, requests, uuid
from django.http import JsonResponse
from django.views import View
from django.conf import settings
from .models import Payment

CHAPA_API_URL = "https://api.chapa.co/v1/transaction/initialize"
CHAPA_VERIFY_URL = "https://api.chapa.co/v1/transaction/verify/{}"

class InitiatePaymentView(View):
    def post(self, request):
        data = request.POST
        booking_ref = str(uuid.uuid4())
        amount = data.get("amount")

        payload = {
            "amount": amount,
            "currency": "ETB",
            "email": data.get("email"),
            "tx_ref": booking_ref,
            "callback_url": "http://localhost:8000/listings/verify-payment/"
        }

        headers = {"Authorization": f"Bearer {settings.CHAPA_SECRET_KEY}"}
        response = requests.post(CHAPA_API_URL, json=payload, headers=headers).json()

        if response.get("status") == "success":
            Payment.objects.create(
                booking_reference=booking_ref,
                amount=amount,
                transaction_id=response["data"]["tx_ref"],
                status="Pending"
            )
            return JsonResponse({"checkout_url": response["data"]["checkout_url"]})

        return JsonResponse({"error": "Payment initiation failed"}, status=400)


class VerifyPaymentView(View):
    def get(self, request):
        tx_ref = request.GET.get("tx_ref")
        headers = {"Authorization": f"Bearer {settings.CHAPA_SECRET_KEY}"}
        response = requests.get(CHAPA_VERIFY_URL.format(tx_ref), headers=headers).json()

        try:
            payment = Payment.objects.get(transaction_id=tx_ref)
        except Payment.DoesNotExist:
            return JsonResponse({"error": "Invalid transaction reference"}, status=404)

        if response.get("status") == "success" and response["data"]["status"] == "success":
            payment.status = "Completed"
            payment.save()
            # TODO: enqueue Celery task to send confirmation email
            return JsonResponse({"message": "Payment verified successfully"})
        else:
            payment.status = "Failed"
            payment.save()
            return JsonResponse({"message": "Payment failed"}, status=400)

