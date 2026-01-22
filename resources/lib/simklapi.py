# -*- coding: utf-8 -*-
"""
Simkl API Client

Implements the Simkl API for authentication, scrobbling, and sync operations.
API Documentation: https://simkl.docs.apiary.io/
"""
import json
import logging
import time
import urllib.request
import urllib.parse
import urllib.error

from resources.lib.kodiUtilities import get_setting, set_setting, notification, get_string

logger = logging.getLogger(__name__)


class SimklAPI:
    """
    Simkl API client for Kodi addon.
    
    Implements OAuth PIN device flow, scrobbling, and sync endpoints.
    """
    
    BASE_URL = "https://api.simkl.com"
    
    # TODO: Replace with actual credentials from simkl.com/apps
    CLIENT_ID = "YOUR_CLIENT_ID_HERE"
    CLIENT_SECRET = "YOUR_CLIENT_SECRET_HERE"
    
    def __init__(self, force_auth=False):
        """
        Initialize the API client.
        
        Args:
            force_auth: If True, trigger authentication flow even if token exists
        """
        logger.debug("Initializing Simkl API client")
        self.access_token = None
        
        # Load saved token
        saved_token = get_setting('access_token')
        if saved_token and not force_auth:
            self.access_token = saved_token
            logger.debug("Loaded saved access token")
        elif force_auth or not saved_token:
            self._should_auth = True
    
    # =========================================================================
    # HTTP Request Helpers
    # =========================================================================
    
    def _get_headers(self, include_auth=True):
        """Get standard headers for API requests."""
        headers = {
            'Content-Type': 'application/json',
            'simkl-api-key': self.CLIENT_ID,
        }
        if include_auth and self.access_token:
            headers['Authorization'] = f'Bearer {self.access_token}'
        return headers
    
    def _request(self, method, endpoint, data=None, include_auth=True):
        """
        Make an HTTP request to the Simkl API.
        
        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint path
            data: Optional dict to send as JSON body
            include_auth: Whether to include Authorization header
        
        Returns:
            Response data as dict, or None on error
        """
        url = f"{self.BASE_URL}{endpoint}"
        headers = self._get_headers(include_auth)
        
        try:
            if data:
                body = json.dumps(data).encode('utf-8')
            else:
                body = None
            
            request = urllib.request.Request(url, data=body, headers=headers, method=method)
            
            with urllib.request.urlopen(request, timeout=30) as response:
                response_data = response.read().decode('utf-8')
                if response_data:
                    return json.loads(response_data)
                return {}
                
        except urllib.error.HTTPError as e:
            logger.error(f"HTTP Error {e.code}: {e.reason} for {endpoint}")
            try:
                error_body = e.read().decode('utf-8')
                logger.debug(f"Error response: {error_body}")
            except:
                pass
            return None
        except urllib.error.URLError as e:
            logger.error(f"URL Error: {e.reason} for {endpoint}")
            return None
        except Exception as e:
            logger.error(f"Request error: {str(e)} for {endpoint}")
            return None
    
    def _get(self, endpoint, params=None, include_auth=True):
        """Make a GET request."""
        if params:
            query = urllib.parse.urlencode(params)
            endpoint = f"{endpoint}?{query}"
        return self._request('GET', endpoint, include_auth=include_auth)
    
    def _post(self, endpoint, data=None, include_auth=True):
        """Make a POST request."""
        return self._request('POST', endpoint, data=data, include_auth=include_auth)
    
    # =========================================================================
    # OAuth PIN Device Flow
    # =========================================================================
    
    def request_device_code(self):
        """
        Request a device code for PIN authentication.
        
        POST /oauth/pin
        
        Returns:
            dict with 'user_code', 'verification_url', 'expires_in', 'interval'
            or None on error
        """
        data = {'client_id': self.CLIENT_ID}
        result = self._post('/oauth/pin', data=data, include_auth=False)
        
        if result:
            logger.debug(f"Got device code: {result.get('user_code')}")
        return result
    
    def poll_for_token(self, user_code):
        """
        Poll for the access token after user authorizes.
        
        GET /oauth/pin/{user_code}?client_id=...
        
        Args:
            user_code: The user_code from request_device_code()
        
        Returns:
            dict with 'access_token' if authorized, or status dict if pending
        """
        endpoint = f"/oauth/pin/{user_code}"
        params = {'client_id': self.CLIENT_ID}
        
        result = self._get(endpoint, params=params, include_auth=False)
        
        if result and 'access_token' in result:
            self.access_token = result['access_token']
            set_setting('access_token', self.access_token)
            logger.debug("Successfully obtained access token")
            
            # Update user info
            self._update_user()
        
        return result
    
    def _update_user(self):
        """Fetch and save current user info."""
        user = self.get_user_settings()
        if user and 'user' in user:
            username = user['user'].get('name', '')
            set_setting('username', username)
            logger.debug(f"Updated username: {username}")
    
    def is_authenticated(self):
        """Check if we have a valid access token."""
        return bool(self.access_token)
    
    def logout(self):
        """Clear stored authentication."""
        self.access_token = None
        set_setting('access_token', '')
        set_setting('username', '')
        logger.debug("Logged out")
    
    # =========================================================================
    # User Info
    # =========================================================================
    
    def get_user_settings(self):
        """
        Get current user settings.
        
        GET /users/settings
        """
        return self._get('/users/settings')
    
    # =========================================================================
    # Scrobbling
    # =========================================================================
    
    def scrobble_start(self, media_object, progress):
        """
        Start scrobbling (mark as "watching now").
        
        POST /scrobble/start
        
        Args:
            media_object: dict with 'movie' or 'show'/'episode' keys
            progress: Watch progress percentage (0-100)
        
        Returns:
            API response or None
        """
        data = {**media_object, 'progress': progress}
        logger.debug(f"Scrobble start: {data}")
        return self._post('/scrobble/start', data=data)
    
    def scrobble_pause(self, media_object, progress):
        """
        Pause scrobbling.
        
        POST /scrobble/pause
        """
        data = {**media_object, 'progress': progress}
        logger.debug(f"Scrobble pause: {data}")
        return self._post('/scrobble/pause', data=data)
    
    def scrobble_stop(self, media_object, progress):
        """
        Stop scrobbling (will mark as watched if progress >= threshold).
        
        POST /scrobble/stop
        """
        data = {**media_object, 'progress': progress}
        logger.debug(f"Scrobble stop: {data}")
        return self._post('/scrobble/stop', data=data)
    
    # =========================================================================
    # Sync
    # =========================================================================
    
    def get_activities(self):
        """
        Get last activity timestamps for efficient syncing.
        
        GET /sync/activities
        
        Returns:
            dict with activity timestamps for different types
        """
        return self._get('/sync/activities')
    
    def get_all_items(self, media_type, status='watching'):
        """
        Get all items in user's watchlist/library.
        
        GET /sync/all-items/{type}/{status}
        
        Args:
            media_type: 'anime', 'shows', or 'movies'
            status: 'watching', 'plantowatch', 'hold', 'completed', 'dropped'
        
        Returns:
            list of items or None
        """
        endpoint = f"/sync/all-items/{media_type}/{status}"
        params = {'extended': 'full'}
        return self._get(endpoint, params=params)
    
    def get_watched_shows(self):
        """Get all watched/completed shows."""
        return self.get_all_items('shows', 'completed')
    
    def get_watching_shows(self):
        """Get shows currently being watched."""
        return self.get_all_items('shows', 'watching')
    
    def get_watched_movies(self):
        """Get all watched movies."""
        return self.get_all_items('movies', 'completed')
    
    def add_to_history(self, items):
        """
        Add items to watched history.
        
        POST /sync/history
        
        Args:
            items: dict with 'movies' and/or 'shows' lists
                   Each item needs 'ids' and optionally 'watched_at'
        
        Example:
            {
                "movies": [{"ids": {"imdb": "tt1234567"}}],
                "shows": [{
                    "ids": {"tvdb": 12345},
                    "seasons": [{"number": 1, "episodes": [{"number": 1}]}]
                }]
            }
        """
        logger.debug(f"Adding to history: {items}")
        return self._post('/sync/history', data=items)
    
    def add_movie_to_history(self, ids, watched_at=None):
        """Add a single movie to history."""
        movie = {'ids': ids}
        if watched_at:
            movie['watched_at'] = watched_at
        return self.add_to_history({'movies': [movie]})
    
    def add_episode_to_history(self, show_ids, season, episode, watched_at=None):
        """Add a single episode to history."""
        show = {
            'ids': show_ids,
            'seasons': [{
                'number': season,
                'episodes': [{'number': episode}]
            }]
        }
        if watched_at:
            show['seasons'][0]['episodes'][0]['watched_at'] = watched_at
        return self.add_to_history({'shows': [show]})
    
    # =========================================================================
    # Search / ID Lookup
    # =========================================================================
    
    def lookup_by_id(self, imdb=None, tvdb=None, tmdb=None, mal=None):
        """
        Lookup item by external ID.
        
        GET /search/id?imdb=...&client_id=...
        
        Args:
            imdb: IMDB ID (e.g., 'tt1234567')
            tvdb: TVDB ID
            tmdb: TMDB ID
            mal: MyAnimeList ID
        
        Returns:
            list of matching items or None
        """
        params = {'client_id': self.CLIENT_ID}
        
        if imdb:
            params['imdb'] = imdb
        if tvdb:
            params['tvdb'] = tvdb
        if tmdb:
            params['tmdb'] = tmdb
        if mal:
            params['mal'] = mal
        
        if len(params) == 1:  # Only client_id
            logger.warning("lookup_by_id called without any ID")
            return None
        
        return self._get('/search/id', params=params, include_auth=False)
    
    def search(self, query, media_type=None):
        """
        Search for items by text.
        
        GET /search/{type}?q=...
        
        Args:
            query: Search query
            media_type: Optional 'movie', 'tv', or 'anime'
        
        Returns:
            list of search results
        """
        if media_type:
            endpoint = f'/search/{media_type}'
        else:
            endpoint = '/search'
        
        params = {'q': query, 'client_id': self.CLIENT_ID}
        return self._get(endpoint, params=params, include_auth=False)
