import logging
import razorpay
from django.conf import settings
from django.core.exceptions import ValidationError

logger = logging.getLogger('payments')

class PaymentService:
    @staticmethod
    def get_razorpay_client():
        """
        Initializes and returns the Razorpay Client.
        If keys are missing, returns None for mock fallback.
        """
        key_id = getattr(settings, 'RAZORPAY_KEY', None)
        key_secret = getattr(settings, 'RAZORPAY_SECRET', None)
        
        # Check if keys are placeholders or missing
        if not key_id or not key_secret or "YOUR_" in key_id or "YOUR_" in key_secret:
            logger.warning("Razorpay credentials missing or placeholder. Running in Mock/Sandbox Sandbox mode.")
            return None
        
        try:
            return razorpay.Client(auth=(key_id, key_secret))
        except Exception as e:
            logger.error(f"Error initializing Razorpay Client: {str(e)}")
            return None

    @classmethod
    def create_order(cls, amount_in_inr, currency='INR', receipt_id=None):
        """
        Creates a Razorpay Order.
        If client is mock, returns dummy order_id.
        """
        # Convert INR to paise
        amount_in_paise = int(amount_in_inr * 100)
        
        client = cls.get_razorpay_client()
        if client is None:
            # Mock behavior
            import uuid
            mock_order_id = f"order_mock_{uuid.uuid4().hex[:12]}"
            logger.info(f"Mock Razorpay order created: {mock_order_id} for amount {amount_in_inr}")
            return {
                'id': mock_order_id,
                'amount': amount_in_paise,
                'currency': currency,
                'is_mock': True
            }
        
        try:
            order_data = {
                'amount': amount_in_paise,
                'currency': currency,
                'receipt': receipt_id or f"receipt_{uuid.uuid4().hex[:8]}",
                'payment_capture': 1  # Auto capture
            }
            order = client.order.create(data=order_data)
            logger.info(f"Razorpay order created successfully: {order['id']}")
            order['is_mock'] = False
            return order
        except Exception as e:
            logger.error(f"Failed to create Razorpay order: {str(e)}")
            raise ValidationError(f"Razorpay order creation failed: {str(e)}")

    @classmethod
    def verify_signature(cls, razorpay_order_id, razorpay_payment_id, razorpay_signature):
        """
        Verifies the Razorpay payment signature.
        If order is mock (starts with order_mock_), returns True.
        """
        if razorpay_order_id.startswith("order_mock_"):
            logger.info("Bypassing signature verification for mock order.")
            return True
            
        client = cls.get_razorpay_client()
        if client is None:
            raise ValidationError("Razorpay client not configured, cannot verify live payment signature.")
            
        try:
            params_dict = {
                'razorpay_order_id': razorpay_order_id,
                'razorpay_payment_id': razorpay_payment_id,
                'razorpay_signature': razorpay_signature
            }
            client.utility.verify_payment_signature(params_dict)
            logger.info(f"Razorpay payment signature verified for order {razorpay_order_id}")
            return True
        except Exception as e:
            logger.error(f"Razorpay payment verification failed for order {razorpay_order_id}. Error: {str(e)}")
            return False
