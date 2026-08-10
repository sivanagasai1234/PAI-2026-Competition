from home.models import Utilities

def site_settings_processor(request):
    """
    Exposes common settings like BRAND_NAME and the active registration fee to all templates.
    """
    try:
        util = Utilities.objects.order_by("-id").first()
        fee = util.amount if util else 1.00
    except Exception:
        fee = 1.00

    return {
        'BRAND_NAME': "PAI Academy",
        'REGISTRATION_FEE': fee,
        'REGISTRATION_CURRENCY': 'INR',
    }
