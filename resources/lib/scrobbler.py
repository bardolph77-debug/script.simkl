# -*- coding: utf-8 -*-
"""
Scrobbler module for Simkl addon

Tracks playback state and sends scrobble events to Simkl API.
"""
import logging
import time
import xbmc

from resources.lib import utilities
from resources.lib import kodiUtilities

logger = logging.getLogger(__name__)


class Scrobbler:
    """
    Manages scrobbling state and API calls.
    
    Tracks what the user is watching and sends updates to Simkl.
    """
    
    # Minimum watch time in seconds for scrobble (15 minutes)
    MIN_WATCH_TIME = 15 * 60
    
    # Percentage threshold for scrobble
    WATCH_PERCENT_THRESHOLD = 80
    
    # Interval for periodic scrobble updates (10 minutes)
    SCROBBLE_UPDATE_INTERVAL = 10 * 60
    
    def __init__(self, api):
        """
        Initialize the scrobbler.
        
        Args:
            api: SimklAPI instance
        """
        self.api = api
        
        # Playback state
        self.is_playing = False
        self.is_paused = False
        self.video_duration = 1
        self.watched_time = 0
        self.paused_at = 0
        
        # Current media info
        self.current_video = None
        self.current_media_object = None
        self.media_type = None
        
        # Multi-episode handling
        self.is_multi_episode = False
        self.current_episode_index = 0
        
        # Transition check timing
        self.last_transition_check = 0
        
        # Periodic scrobble update timing
        self.last_scrobble_update = 0
        
        # Rating queue
        self.videos_to_rate = []
    
    def _get_media_type(self, kodi_type):
        """Convert Kodi type to our media type."""
        kodi_type = kodi_type.lower() if kodi_type else ''
        if kodi_type in ('movie', 'movies'):
            return 'movie'
        elif kodi_type in ('episode', 'episodes'):
            return 'episode'
        return None
    
    def _calculate_progress(self):
        """Calculate current watch progress percentage."""
        return utilities.calculate_watched_percent(self.watched_time, self.video_duration)
    
    def _build_media_object(self, video_info, media_type):
        """
        Build Simkl media object from Kodi video info.
        
        Args:
            video_info: dict from Kodi with video details
            media_type: 'movie' or 'episode'
        
        Returns:
            dict formatted for Simkl API
        """
        ids = utilities.extract_ids_from_kodi(video_info)
        
        # Fallback: Try Simkl search if no IDs found but we have title
        if not ids:
            title = video_info.get('title') or video_info.get('showtitle')
            if title:
                logger.debug(f"No IDs found, trying Simkl search for: {title}")
                ids = self._lookup_ids_from_simkl(video_info, media_type)
        
        if not ids:
            logger.warning("No IDs found for media, cannot scrobble")
            return None
        
        if media_type == 'movie':
            return {
                'movie': {
                    'title': video_info.get('title', ''),
                    'year': video_info.get('year'),
                    'ids': ids
                }
            }
        elif media_type == 'episode':
            return {
                'show': {
                    'title': video_info.get('showtitle', ''),
                    'ids': ids
                },
                'episode': {
                    'season': video_info.get('season'),
                    'number': video_info.get('episode')
                }
            }
        
        return None
    
    def _lookup_ids_from_simkl(self, video_info, media_type):
        """
        Lookup IDs from Simkl search API using title and year.
        
        Args:
            video_info: dict with 'title' and optionally 'year' or 'showtitle'
            media_type: 'movie' or 'episode'
        
        Returns:
            dict with IDs or empty dict
        """
        try:
            if media_type == 'movie':
                query = video_info.get('title', '')
                search_type = 'movie'
            else:
                query = video_info.get('showtitle', '') or video_info.get('title', '')
                search_type = 'tv'
            
            if not query:
                return {}
            
            # Add year to query for better matching
            year = video_info.get('year')
            if year:
                query = f"{query} {year}"
            
            results = self.api.search(query, media_type=search_type)
            
            if results and len(results) > 0:
                # Take the first result
                first_result = results[0]
                ids = first_result.get('ids', {})
                if ids:
                    logger.debug(f"Found Simkl match: {first_result.get('title')} - ids={ids}")
                    return ids
            
            return {}
            
        except Exception as e:
            logger.debug(f"Simkl search failed: {e}")
            return {}
    
    def _scrobble(self, action):
        """
        Send scrobble action to Simkl.
        
        Args:
            action: 'start', 'pause', or 'stop'
        
        Returns:
            API response or None
        """
        if not self.api.is_authenticated():
            logger.debug("Not authenticated, skipping scrobble")
            return None
        
        if not self.current_media_object:
            logger.debug("No media object, skipping scrobble")
            return None
        
        progress = self._calculate_progress()
        
        logger.debug(f"Scrobble {action}: progress={progress}%")
        
        if action == 'start':
            return self.api.scrobble_start(self.current_media_object, progress)
        elif action == 'pause':
            return self.api.scrobble_pause(self.current_media_object, progress)
        elif action == 'stop':
            return self.api.scrobble_stop(self.current_media_object, progress)
        
        return None
    
    # =========================================================================
    # Playback Event Handlers
    # =========================================================================
    
    def playback_started(self, data):
        """
        Handle playback started event.
        
        Args:
            data: dict with video info
        """
        logger.debug(f"Playback started: {data}")
        
        # Reset state
        self.is_playing = True
        self.is_paused = False
        self.watched_time = 0
        self.paused_at = 0
        self.last_transition_check = time.time()
        self.last_scrobble_update = time.time()  # Reset periodic update timer
        
        # Extract video info
        self.current_video = data
        self.media_type = self._get_media_type(data.get('type'))
        
        if not self.media_type:
            logger.debug("Unknown media type, not scrobbling")
            return
        
        # Get video duration
        self.video_duration = data.get('runtime', 0)
        if self.video_duration <= 0:
            try:
                self.video_duration = int(xbmc.Player().getTotalTime())
            except:
                self.video_duration = 1
        
        # Build media object for API
        self.current_media_object = self._build_media_object(data, self.media_type)
        
        if self.current_media_object:
            # Send start scrobble
            response = self._scrobble('start')
            if response:
                logger.debug(f"Scrobble start response: {response}")
        else:
            logger.warning("Could not build media object for scrobbling")
    
    def playback_ended(self):
        """Handle playback stopped/ended event."""
        logger.debug("Playback ended")
        
        if self.is_playing and self.current_media_object:
            # Update final watched time
            try:
                self.watched_time = xbmc.Player().getTime()
            except:
                pass
            
            # Send stop scrobble
            response = self._scrobble('stop')
            if response:
                logger.debug(f"Scrobble stop response: {response}")
                
                # Queue for rating if watched enough
                # Allow scrobble if >= 80% OR >= 15 min watched
                progress = self._calculate_progress()
                if progress >= self.WATCH_PERCENT_THRESHOLD or self.watched_time >= self.MIN_WATCH_TIME:
                    self.videos_to_rate.append({
                        'type': self.media_type,
                        'video': self.current_video,
                        'media_object': self.current_media_object
                    })
        
        # Reset state
        self.is_playing = False
        self.is_paused = False
        self.current_video = None
        self.current_media_object = None
        self.media_type = None
    
    def playback_paused(self):
        """Handle playback paused event."""
        logger.debug("Playback paused")
        
        if self.is_playing and not self.is_paused:
            self.is_paused = True
            self.paused_at = time.time()
            
            # Update watched time
            try:
                self.watched_time = xbmc.Player().getTime()
            except:
                pass
            
            # Send pause scrobble
            self._scrobble('pause')
    
    def playback_resumed(self):
        """Handle playback resumed event."""
        logger.debug("Playback resumed")
        
        if self.is_playing and self.is_paused:
            self.is_paused = False
            
            # Send start scrobble to resume
            self._scrobble('start')
    
    def playback_seek(self):
        """Handle seek event."""
        logger.debug("Playback seek")
        
        if self.is_playing:
            # Update watched time after seek
            try:
                self.watched_time = xbmc.Player().getTime()
            except:
                pass
            
            # Check for transitions
            self.transition_check(is_seek=True)
    
    # =========================================================================
    # Periodic Checks
    # =========================================================================
    
    def transition_check(self, is_seek=False):
        """
        Check for playback transitions (multi-episode, PVR, etc.)
        Called periodically during playback.
        """
        if not xbmc.Player().isPlayingVideo():
            return
        
        if not self.is_playing:
            return
        
        # Update watched time
        try:
            self.watched_time = xbmc.Player().getTime()
        except:
            pass
        
        # Periodic transition check (every 60 seconds)
        current_time = time.time()
        if (current_time - self.last_transition_check) >= 60 or is_seek:
            self.last_transition_check = current_time
            
            progress = self._calculate_progress()
            logger.debug(f"Transition check: progress={progress}%")
        
        # Periodic scrobble update to keep "Now Watching" active
        if (current_time - self.last_scrobble_update) >= self.SCROBBLE_UPDATE_INTERVAL:
            self.last_scrobble_update = current_time
            if self.current_media_object and not self.is_paused:
                logger.debug("Sending periodic scrobble update")
                self._scrobble('start')
    
    def get_videos_to_rate(self):
        """Get and clear the list of videos queued for rating."""
        videos = self.videos_to_rate
        self.videos_to_rate = []
        return videos
