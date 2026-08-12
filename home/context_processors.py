from home.models import Utilities

def site_settings_processor(request):
    """
    Exposes common settings like BRAND_NAME and the active registration fee to all templates.
    """
    try:
        util = Utilities.objects.order_by("-id").first()
        fee = util.amount if util else 1.00
        max_honours = util.max_honours if util else 3
    except Exception:
        fee = 1.00
        max_honours = 3

    return {
        'BRAND_NAME': "PAI",
        'REGISTRATION_FEE': fee,
        'REGISTRATION_CURRENCY': 'INR',
        'MAX_HONOURS': max_honours,
    }
