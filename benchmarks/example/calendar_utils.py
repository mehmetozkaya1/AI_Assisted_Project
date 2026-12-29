def is_valid_day(day: int, month: int) -> bool:
    days_in_month = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    if month < 1 or month > 12:
        return False
    return 1 <= day <= days_in_month[month - 1]