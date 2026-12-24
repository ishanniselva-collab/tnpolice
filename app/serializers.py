"""Small output helpers shared by the routers."""


def nv(value):
    """Return 'not available' for a value the demo data does not hold."""
    if value is None:
        return "not available"
    if isinstance(value, str) and not value.strip():
        return "not available"
    return value


def yes_no(value):
    if value is None or value == "":
        return "not available"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return value


def to_int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default
