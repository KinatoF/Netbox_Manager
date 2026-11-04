"""
Deterministic avatar initials/color for a user, used by the change request page to show
who has (or hasn't) approved each policy rule and who submitted each review, without
needing real profile pictures.
"""
import hashlib

__all__ = (
    'avatar_for',
)

# A small, deliberately limited palette (not NetBox's semantic status colors, which stay
# reserved for approved/pending/rejected) so avatars read as identity, not state.
_PALETTE = (
    '#0e7490', '#7c3aed', '#b45309', '#15803d',
    '#be185d', '#4338ca', '#0f766e', '#a16207',
)


def avatar_for(user):
    """
    Return {'initials': str, 'color': str} for a user, stable across calls/requests.
    """
    first, last = (user.first_name or '').strip(), (user.last_name or '').strip()
    if first and last:
        initials = (first[0] + last[0]).upper()
    elif first:
        initials = first[:2].upper()
    else:
        initials = (user.username or '?')[:2].upper()

    digest = hashlib.sha256(user.username.encode()).hexdigest()
    color = _PALETTE[int(digest, 16) % len(_PALETTE)]

    return {'initials': initials, 'color': color}
