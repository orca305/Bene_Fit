"""Reads when to apply from a source's free-text deadline field, only when it is unambiguous."""
import datetime as dt
import re

DATE = r'(\d{4})\s*[.\-/]\s*(\d{1,2})\s*[.\-/]\s*(\d{1,2})\s*\.?'
# The whole text must be one start~end range; anything else (quarters, rounds, notes) is left alone.
RANGE = re.compile(rf'^\s*{DATE}\s*[~∼\-–]\s*{DATE}\s*$')
ALWAYS = re.compile(r'^\s*(상시|연중|수시)\s*(신청|접수|모집)?\s*(가능)?\s*$')
NONE = re.compile(r'^\s*(별도의?\s*)?(개인\s*)?신청\s*(절차)?\s*(불필요|불요|없음)\s*$|^\s*별도의 신청절차가 없음\s*$')
# A repeating season written in words ("매년 1월", "상반기"); shown as written, never turned into a date.
CYCLE = re.compile(r'매년|연초|연말|상반기|하반기|분기|\d{1,2}\s*월')
CYCLE_MAX = 20


def period(text):
    """(start, end) ISO dates of a single dated application period, or None."""
    found = RANGE.match(str(text or ''))
    if not found:
        return None
    try:
        start = dt.date(*map(int, found.groups()[:3]))
        end = dt.date(*map(int, found.groups()[3:]))
    except ValueError:
        return None
    return (start.isoformat(), end.isoformat()) if start <= end else None


def apply_end(text):
    """ISO end date of a single dated application period, or None."""
    found = period(text)
    return found[1] if found else None


def apply_timing(text):
    """How to show the application time: ('always'|'none'|'cycle', shown text) or None.

    A dated period is handled by period(); a text that fits none of the plain cases stays unread.
    """
    value = ' '.join(str(text or '').split())
    if not value or period(value):
        return None
    if ALWAYS.match(value):
        return ('always', '')
    if NONE.match(value):
        return ('none', '')
    if len(value) <= CYCLE_MAX and CYCLE.search(value) and not re.search(r'\d{4}', value):
        return ('cycle', value)
    return None


def catalog_fields(text):
    """Small keys the browser uses to tag a program card; empty when nothing is clear."""
    found = period(text)
    if found:
        return {'apply_start': found[0], 'apply_end': found[1]}
    timing = apply_timing(text)
    if not timing:
        return {}
    return {'apply_kind': timing[0]} | ({'apply_text': timing[1]} if timing[1] else {})
