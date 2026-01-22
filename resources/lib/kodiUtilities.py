# -*- coding: utf-8 -*-
"""Kodi utilities for JSON-RPC calls and settings management"""
import json
import logging
import xbmc
import xbmcaddon
import xbmcgui

logger = logging.getLogger(__name__)

__addon__ = xbmcaddon.Addon('script.simkl')


# =============================================================================
# Settings Management
# =============================================================================

def get_setting(setting_id):
    """Get addon setting value as string."""
    return __addon__.getSetting(setting_id)


def set_setting(setting_id, value):
    """Set addon setting value."""
    __addon__.setSetting(setting_id, str(value))


def get_setting_as_bool(setting_id):
    """Get addon setting as boolean."""
    return get_setting(setting_id).lower() == 'true'


def get_setting_as_int(setting_id):
    """Get addon setting as integer."""
    try:
        return int(get_setting(setting_id))
    except (ValueError, TypeError):
        return 0


def get_setting_as_float(setting_id):
    """Get addon setting as float."""
    try:
        return float(get_setting(setting_id))
    except (ValueError, TypeError):
        return 0.0


def get_string(string_id):
    """Get localized string."""
    return __addon__.getLocalizedString(string_id)


def show_settings():
    """Open addon settings dialog."""
    __addon__.openSettings()


# =============================================================================
# Notifications
# =============================================================================

def notification(header, message, time=5000, icon=None):
    """Show Kodi notification."""
    if icon is None:
        icon = __addon__.getAddonInfo('icon')
    xbmcgui.Dialog().notification(header, message, icon, time)


def show_ok_dialog(header, message):
    """Show OK dialog."""
    xbmcgui.Dialog().ok(header, message)


def show_yes_no_dialog(header, message):
    """Show Yes/No dialog, returns True if Yes was selected."""
    return xbmcgui.Dialog().yesno(header, message)


# =============================================================================
# JSON-RPC
# =============================================================================

def kodi_json_request(params):
    """
    Execute a Kodi JSON-RPC request.
    
    Args:
        params: dict with jsonrpc request parameters
    
    Returns:
        Response result or None on error
    """
    try:
        request = json.dumps(params)
        response = xbmc.executeJSONRPC(request)
        response = json.loads(response)
        
        if 'error' in response:
            logger.error("JSON-RPC error: %s" % response['error'])
            return None
        
        return response.get('result')
    except Exception as e:
        logger.error("JSON-RPC exception: %s" % str(e))
        return None


# =============================================================================
# Library Queries
# =============================================================================

def get_movies_from_kodi():
    """Get all movies from Kodi library."""
    result = kodi_json_request({
        "jsonrpc": "2.0",
        "method": "VideoLibrary.GetMovies",
        "params": {
            "properties": [
                "title", "year", "playcount", "lastplayed",
                "imdbnumber", "uniqueid", "file", "dateadded"
            ]
        },
        "id": 1
    })
    
    if result and 'movies' in result:
        return result['movies']
    return []


def get_tv_shows_from_kodi():
    """Get all TV shows from Kodi library."""
    result = kodi_json_request({
        "jsonrpc": "2.0",
        "method": "VideoLibrary.GetTVShows",
        "params": {
            "properties": [
                "title", "year", "playcount", "imdbnumber",
                "uniqueid", "dateadded"
            ]
        },
        "id": 1
    })
    
    if result and 'tvshows' in result:
        return result['tvshows']
    return []


def get_episodes_from_kodi(tvshow_id=None):
    """Get episodes from Kodi library."""
    params = {
        "jsonrpc": "2.0",
        "method": "VideoLibrary.GetEpisodes",
        "params": {
            "properties": [
                "title", "season", "episode", "playcount",
                "lastplayed", "showtitle", "tvshowid", "uniqueid",
                "file", "dateadded"
            ]
        },
        "id": 1
    }
    
    if tvshow_id:
        params["params"]["tvshowid"] = tvshow_id
    
    result = kodi_json_request(params)
    
    if result and 'episodes' in result:
        return result['episodes']
    return []


def get_movie_details(movie_id):
    """Get detailed movie info by ID."""
    result = kodi_json_request({
        "jsonrpc": "2.0",
        "method": "VideoLibrary.GetMovieDetails",
        "params": {
            "movieid": movie_id,
            "properties": [
                "title", "year", "playcount", "lastplayed",
                "imdbnumber", "uniqueid", "file", "runtime"
            ]
        },
        "id": 1
    })
    
    if result and 'moviedetails' in result:
        return result['moviedetails']
    return None


def get_episode_details(episode_id):
    """Get detailed episode info by ID."""
    result = kodi_json_request({
        "jsonrpc": "2.0",
        "method": "VideoLibrary.GetEpisodeDetails",
        "params": {
            "episodeid": episode_id,
            "properties": [
                "title", "season", "episode", "playcount",
                "lastplayed", "showtitle", "tvshowid", "uniqueid",
                "file", "runtime"
            ]
        },
        "id": 1
    })
    
    if result and 'episodedetails' in result:
        return result['episodedetails']
    return None


def get_show_details(show_id):
    """Get detailed show info by ID."""
    result = kodi_json_request({
        "jsonrpc": "2.0",
        "method": "VideoLibrary.GetTVShowDetails",
        "params": {
            "tvshowid": show_id,
            "properties": [
                "title", "year", "imdbnumber", "uniqueid"
            ]
        },
        "id": 1
    })
    
    if result and 'tvshowdetails' in result:
        return result['tvshowdetails']
    return None


# =============================================================================
# Playcount Updates
# =============================================================================

def set_movie_playcount(movie_id, playcount):
    """Set movie playcount."""
    return kodi_json_request({
        "jsonrpc": "2.0",
        "method": "VideoLibrary.SetMovieDetails",
        "params": {
            "movieid": movie_id,
            "playcount": playcount
        },
        "id": 1
    })


def set_episode_playcount(episode_id, playcount):
    """Set episode playcount."""
    return kodi_json_request({
        "jsonrpc": "2.0",
        "method": "VideoLibrary.SetEpisodeDetails",
        "params": {
            "episodeid": episode_id,
            "playcount": playcount
        },
        "id": 1
    })


# =============================================================================
# Player Info
# =============================================================================

def get_active_player():
    """Get the active video player ID."""
    result = kodi_json_request({
        "jsonrpc": "2.0",
        "method": "Player.GetActivePlayers",
        "id": 1
    })
    
    if result:
        for player in result:
            if player.get('type') == 'video':
                return player.get('playerid')
    return None


def get_player_item(player_id):
    """Get the currently playing item."""
    result = kodi_json_request({
        "jsonrpc": "2.0",
        "method": "Player.GetItem",
        "params": {
            "playerid": player_id,
            "properties": [
                "title", "year", "season", "episode", "showtitle",
                "tvshowid", "uniqueid", "imdbnumber", "file",
                "runtime", "playcount"
            ]
        },
        "id": 1
    })
    
    if result and 'item' in result:
        return result['item']
    return None


def kodi_rpc_to_simkl_media(media_type, item):
    """
    Convert Kodi JSON-RPC item to Simkl media object format.
    
    Args:
        media_type: 'movie' or 'episode'
        item: Kodi item dict
    
    Returns:
        dict formatted for Simkl API
    """
    from resources.lib.utilities import extract_ids_from_kodi
    
    ids = extract_ids_from_kodi(item)
    
    if media_type == 'movie':
        return {
            'movie': {
                'title': item.get('title', ''),
                'year': item.get('year'),
                'ids': ids
            }
        }
    elif media_type == 'episode':
        return {
            'show': {
                'title': item.get('showtitle', ''),
                'ids': ids
            },
            'episode': {
                'season': item.get('season'),
                'number': item.get('episode')
            }
        }
    
    return {}
