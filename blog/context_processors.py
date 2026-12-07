from .models import Category


def nav_categories(request):
    """Make all blog categories available in templates (e.g., the navbar)."""
    return {"nav_categories": Category.objects.order_by("name")}
