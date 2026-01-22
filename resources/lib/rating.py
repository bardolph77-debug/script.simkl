# -*- coding: utf-8 -*-
"""
Rating module for Simkl addon.

Note: Simkl rating support may be limited compared to Trakt.
This module provides the infrastructure for future rating integration.
"""
import logging
import xbmcgui

from resources.lib import kodiUtilities

logger = logging.getLogger(__name__)


def rate_media(media_type, items, rating=None, unrate=False):
    """
    Rate media items.
    
    Args:
        media_type: 'movie', 'episode', 'show', or 'season'
        items: list of media items to rate
        rating: Optional specific rating (1-10)
        unrate: If True, remove rating
    """
    if not items:
        return
    
    for item in items:
        if unrate:
            # TODO: Implement unrating when Simkl supports it
            logger.debug(f"Unrating not yet implemented for {media_type}")
        elif rating:
            _rate_item(media_type, item, rating)
        else:
            # Show rating dialog
            rating = _show_rating_dialog(item)
            if rating:
                _rate_item(media_type, item, rating)


def _show_rating_dialog(item):
    """
    Show a rating dialog.
    
    Args:
        item: Media item info
    
    Returns:
        Selected rating (1-10) or None if cancelled
    """
    title = item.get('title', 'Unknown')
    
    # Simple number selection for now
    dialog = xbmcgui.Dialog()
    ratings = ['1 - Awful', '2 - Poor', '3 - Bad', '4 - Below Average', '5 - Average',
               '6 - Above Average', '7 - Good', '8 - Great', '9 - Excellent', '10 - Perfect']
    
    result = dialog.select(f"Rate: {title}", ratings)
    
    if result >= 0:
        return result + 1
    return None


def _rate_item(media_type, item, rating):
    """
    Send rating to Simkl.
    
    Args:
        media_type: Type of media
        item: Media item info
        rating: Rating value (1-10)
    """
    logger.debug(f"Rating {media_type}: {item.get('title', 'Unknown')} = {rating}")
    
    # TODO: Implement actual Simkl rating API when available
    # For now, just log the action
    kodiUtilities.notification("Simkl", f"Rated: {rating}/10")


def rating_check(media_type, video_info, api):
    """
    Check if user wants to rate after watching.
    
    Args:
        media_type: Type of media
        video_info: Video information
        api: SimklAPI instance
    """
    # Check if rating is enabled
    if not kodiUtilities.get_setting_as_bool('rating_enabled'):
        return
    
    # Show rating prompt
    rate_media(media_type, [video_info])
