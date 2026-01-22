# -*- coding: utf-8 -*-
"""General utilities for Simkl addon"""
import re
import traceback


def create_error(exception):
    """Create a formatted error message from an exception."""
    return "".join(traceback.format_exception(type(exception), exception, exception.__traceback__))


def is_movie(media_type):
    """Check if media type is a movie."""
    return media_type in ('movie', 'movies')


def is_episode(media_type):
    """Check if media type is an episode."""
    return media_type in ('episode', 'episodes')


def is_show(media_type):
    """Check if media type is a show."""
    return media_type in ('show', 'shows', 'tvshow', 'tvshows')


def is_season(media_type):
    """Check if media type is a season."""
    return media_type in ('season', 'seasons')


def is_valid_media_type(media_type):
    """Check if media type is valid for scrobbling."""
    return is_movie(media_type) or is_episode(media_type) or is_show(media_type) or is_season(media_type)


def regex_year(title):
    """Extract year from title string like 'Show Name (2015)'."""
    match = re.search(r'^(.+?)\s*\((\d{4})\)\s*$', title)
    if match:
        return match.group(1).strip(), int(match.group(2))
    return title, None


def to_seconds(time_str):
    """Convert time string (hh:mm:ss) to seconds."""
    if not time_str:
        return 0
    parts = time_str.split(':')
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
        elif len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
        else:
            return int(parts[0])
    except (ValueError, IndexError):
        return 0


def best_id(ids, media_type=None):
    """
    Select the best ID for Simkl lookup.
    Priority: imdb > tmdb > tvdb
    
    Args:
        ids: dict with id types as keys
        media_type: optional media type for context
    
    Returns:
        tuple (id_value, id_type) or (None, None)
    """
    if not ids:
        return None, None
    
    # Normalize keys to lowercase
    ids_lower = {k.lower(): v for k, v in ids.items() if v}
    
    # Priority order for Simkl
    priority = ['imdb', 'tmdb', 'tvdb', 'mal', 'anidb']
    
    for id_type in priority:
        if id_type in ids_lower and ids_lower[id_type]:
            return str(ids_lower[id_type]), id_type
    
    return None, None


def extract_ids_from_kodi(item):
    """
    Extract external IDs from Kodi item metadata.
    
    Args:
        item: dict from Kodi JSON-RPC with 'uniqueid' or 'imdbnumber' fields
    
    Returns:
        dict with normalized ID types
    """
    ids = {}
    
    # Check uniqueid dict (Kodi 18+)
    if 'uniqueid' in item and isinstance(item['uniqueid'], dict):
        for key, value in item['uniqueid'].items():
            if value:
                ids[key.lower()] = str(value)
    
    # Fallback to imdbnumber field
    if 'imdbnumber' in item and item['imdbnumber']:
        imdb = str(item['imdbnumber'])
        if imdb.startswith('tt'):
            ids['imdb'] = imdb
        elif imdb.isdigit():
            # Could be TVDB or TMDB - context dependent
            if 'tvshowid' in item or is_episode(item.get('type', '')):
                ids['tvdb'] = imdb
            else:
                ids['tmdb'] = imdb
    
    return ids


def find_movie_match(local_movie, remote_movies):
    """Find a matching movie in remote list by IDs."""
    local_ids = extract_ids_from_kodi(local_movie)
    
    for remote in remote_movies:
        remote_ids = remote.get('ids', {})
        if not remote_ids:
            continue
        
        # Check for ID matches
        for id_type in ['imdb', 'tmdb', 'tvdb']:
            if id_type in local_ids and id_type in remote_ids:
                if str(local_ids[id_type]) == str(remote_ids[id_type]):
                    return remote
    
    return None


def find_episode_match(local_episode, remote_episodes):
    """Find a matching episode in remote list."""
    season = local_episode.get('season')
    episode = local_episode.get('episode')
    
    if season is None or episode is None:
        return None
    
    for remote in remote_episodes:
        if remote.get('season') == season and remote.get('number') == episode:
            return remote
    
    return None


def calculate_watched_percent(watched_time, total_time):
    """Calculate percentage watched."""
    if total_time <= 0:
        return 0
    percent = (watched_time / total_time) * 100
    return min(100, max(0, int(percent)))
