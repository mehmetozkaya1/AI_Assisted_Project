def is_valid_day(day: int, month: int) -> bool:
    """ Return True if 'day' is a valid day of the 'month'."""
    if month < 1 or month > 12:
        return False
    if month == 2:
        max_day = 28
    elif month in (4, 6, 9, 11):
        max_day = 30
    else:
        max_day = 31
    if day < 1:
        return False
    return day <= max_day