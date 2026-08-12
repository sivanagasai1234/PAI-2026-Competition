from django import template
from home.utils import convert_to_ist

register = template.Library()

@register.filter(name='to_ist')
def to_ist(value):
    """
    Django template filter to convert a datetime to IST.
    Usage: {{ value|to_ist|date:"Y-m-d H:i" }}
    """
    return convert_to_ist(value)
