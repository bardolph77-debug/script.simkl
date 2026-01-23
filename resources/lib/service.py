# -*- coding: utf-8 -*-
"""
Simkl Service - Main background service

Handles playback events and dispatches scrobbling/sync operations.
"""
import logging
import threading
import time

import xbmc
import xbmcgui

from resources.lib import globals
from resources.lib import sqlitequeue
from resources.lib import utilities
from resources.lib import kodiUtilities
from resources.lib.scrobbler import Scrobbler
from resources.lib.simklapi import SimklAPI
from resources.lib.sync import Sync

logger = logging.getLogger(__name__)


class SimklPlayer(xbmc.Player):
    """
    Custom xbmc.Player to capture playback events.
    """
    
    def __init__(self, action=None):
        super().__init__()
        self._action = action
    
    def onAVStarted(self):
        """Called when audio/video playback starts."""
        logger.debug("onAVStarted")
        self._on_playback_started()
    
    def onPlayBackStarted(self):
        """Fallback for older Kodi versions."""
        pass  # Using onAVStarted instead
    
    def onPlayBackStopped(self):
        """Called when playback is stopped."""
        logger.debug("onPlayBackStopped")
        self._dispatch({'action': 'stopped'})
    
    def onPlayBackEnded(self):
        """Called when playback ends naturally."""
        logger.debug("onPlayBackEnded")
        self._dispatch({'action': 'ended'})
    
    def onPlayBackPaused(self):
        """Called when playback is paused."""
        logger.debug("onPlayBackPaused")
        self._dispatch({'action': 'paused'})
    
    def onPlayBackResumed(self):
        """Called when playback is resumed."""
        logger.debug("onPlayBackResumed")
        self._dispatch({'action': 'resumed'})
    
    def onPlayBackSeek(self, time, seekOffset):
        """Called when user seeks."""
        logger.debug(f"onPlayBackSeek: time={time}, offset={seekOffset}")
        self._dispatch({'action': 'seek'})
    
    def onPlayBackSeekChapter(self, chapter):
        """Called when user seeks to chapter."""
        logger.debug(f"onPlayBackSeekChapter: chapter={chapter}")
        self._dispatch({'action': 'seekchapter'})
    
    def _dispatch(self, data):
        """Dispatch action to queue."""
        if self._action:
            self._action(data)
    
    def _on_playback_started(self):
        """Gather video info and dispatch started action."""
        xbmc.sleep(500)  # Brief delay to let metadata load
        
        try:
            if not self.isPlayingVideo():
                return
            
            video_info = self._get_video_info()
            if video_info:
                video_info['action'] = 'started'
                self._dispatch(video_info)
                
        except Exception as e:
            logger.error(f"Error in _on_playback_started: {e}")
    
    def _get_video_info(self):
        """Get info about the currently playing video."""
        player_id = kodiUtilities.get_active_player()
        if player_id is None:
            return None
        
        item = kodiUtilities.get_player_item(player_id)
        if not item:
            return None
        
        # Determine media type
        item_type = item.get('type', '')
        if item_type == 'movie':
            return self._get_movie_info(item)
        elif item_type == 'episode':
            return self._get_episode_info(item)
        
        # Fallback: Try to get info from plugin:// streams (Fen, Umbrella, etc.)
        return self._get_plugin_stream_info()
    
    def _get_movie_info(self, item):
        """Extract movie info."""
        movie_id = item.get('id')
        if movie_id:
            details = kodiUtilities.get_movie_details(movie_id)
            if details:
                item.update(details)
        
        return {
            'type': 'movie',
            'title': item.get('title', ''),
            'year': item.get('year'),
            'runtime': item.get('runtime', 0),
            'uniqueid': item.get('uniqueid', {}),
            'imdbnumber': item.get('imdbnumber', ''),
            'movieid': item.get('id')
        }
    
    def _get_episode_info(self, item):
        """Extract episode info."""
        episode_id = item.get('id')
        if episode_id:
            details = kodiUtilities.get_episode_details(episode_id)
            if details:
                item.update(details)
        
        # Get show details for IDs
        tvshow_id = item.get('tvshowid')
        show_ids = {}
        if tvshow_id:
            show_details = kodiUtilities.get_show_details(tvshow_id)
            if show_details:
                show_ids = utilities.extract_ids_from_kodi(show_details)
        
        return {
            'type': 'episode',
            'title': item.get('title', ''),
            'showtitle': item.get('showtitle', ''),
            'season': item.get('season'),
            'episode': item.get('episode'),
            'runtime': item.get('runtime', 0),
            'uniqueid': {**item.get('uniqueid', {}), **show_ids},
            'tvshowid': tvshow_id,
            'episodeid': episode_id
        }
    
    def _get_plugin_stream_info(self):
        """
        Extract video info from plugin:// streams using InfoTagVideo.
        
        This enables scrobbling for streaming addons like Fen, Umbrella, Seren, etc.
        """
        try:
            playing_file = self.getPlayingFile()
            
            # Only process plugin:// URLs
            if not playing_file.startswith('plugin://'):
                logger.debug(f"Not a plugin stream: {playing_file[:50]}")
                return None
            
            logger.debug(f"Detected plugin stream: {playing_file[:80]}")
            
            # Get InfoTagVideo for metadata
            info_tag = self.getVideoInfoTag()
            if not info_tag:
                logger.debug("No InfoTagVideo available")
                return None
            
            # Extract available IDs from InfoLabels and InfoTag
            ids = self._extract_plugin_ids(info_tag)
            
            # Get metadata
            media_type = info_tag.getMediaType()  # 'movie', 'episode', 'tvshow'
            title = info_tag.getTitle()
            year = info_tag.getYear()
            
            # For episodes
            season = info_tag.getSeason()
            episode = info_tag.getEpisode()
            show_title = info_tag.getTVShowTitle()
            
            logger.debug(f"Plugin metadata: type={media_type}, title={title}, "
                        f"show={show_title}, S{season}E{episode}, ids={ids}")
            
            # Determine type based on available info
            # Priority: explicit mediaType > has show info > default to movie
            is_episode = (media_type == 'episode' or 
                         (show_title and season is not None and season >= 0))
            
            if is_episode and show_title:
                return {
                    'type': 'episode',
                    'title': title or '',
                    'showtitle': show_title,
                    'season': season if season >= 0 else None,
                    'episode': episode if episode >= 0 else None,
                    'runtime': info_tag.getDuration(),
                    'uniqueid': ids,
                    'from_plugin': True
                }
            elif title:
                return {
                    'type': 'movie',
                    'title': title,
                    'year': year if year > 0 else None,
                    'runtime': info_tag.getDuration(),
                    'uniqueid': ids,
                    'imdbnumber': ids.get('imdb', ''),
                    'from_plugin': True
                }
            
            logger.debug("Could not determine media type from plugin stream")
            return None
            
        except Exception as e:
            logger.debug(f"Could not get plugin stream info: {e}")
            return None
    
    def _extract_plugin_ids(self, info_tag):
        """
        Extract external IDs from InfoTagVideo or InfoLabels.
        
        Popular addons like Fen, Umbrella, Seren set these IDs which we can use
        for accurate Simkl matching.
        """
        ids = {}
        
        # Method 1: InfoTagVideo.getUniqueID() (Kodi 20+)
        try:
            for id_type in ['imdb', 'tmdb', 'tvdb']:
                value = info_tag.getUniqueID(id_type)
                if value:
                    ids[id_type] = str(value)
        except Exception:
            pass
        
        # Method 2: InfoLabels (compatibility with more addons)
        label_map = {
            'imdb': ['VideoPlayer.IMDBNumber', 'ListItem.IMDBNumber'],
            'tmdb': ['VideoPlayer.UniqueID(tmdb)', 'ListItem.Property(tmdb_id)', 
                     'ListItem.Property(tmdb)'],
            'tvdb': ['VideoPlayer.UniqueID(tvdb)', 'ListItem.Property(tvdb_id)',
                     'ListItem.Property(tvdb)'],
        }
        
        for id_type, labels in label_map.items():
            if id_type not in ids or not ids[id_type]:
                for label in labels:
                    value = xbmc.getInfoLabel(label)
                    if value and value != '-1':
                        ids[id_type] = str(value)
                        break
        
        # Clean up IMDB ID format
        if 'imdb' in ids and not ids['imdb'].startswith('tt'):
            # Some addons store just the number
            if ids['imdb'].isdigit():
                ids['imdb'] = f"tt{ids['imdb'].zfill(7)}"
        
        return ids


class SimklMonitor(xbmc.Monitor):
    """
    Custom xbmc.Monitor to capture system events.
    """
    
    def __init__(self, action=None):
        super().__init__()
        self._action = action
    
    def onScanFinished(self, library):
        """Called when library scan completes."""
        logger.debug(f"onScanFinished: {library}")
        if library == 'video':
            self._dispatch({'action': 'scanFinished'})
    
    def onCleanFinished(self, library):
        """Called when library clean completes."""
        logger.debug(f"onCleanFinished: {library}")
        if library == 'video':
            self._dispatch({'action': 'databaseCleaned'})
    
    def onNotification(self, sender, method, data):
        """Handle Kodi notifications."""
        # Can be used for additional events
        pass
    
    def _dispatch(self, data):
        """Dispatch action to queue."""
        if self._action:
            self._action(data)


class SyncThread(threading.Thread):
    """Thread for running sync operations."""
    
    def __init__(self, api, manual=False, silent=False, library='all'):
        super().__init__()
        self.api = api
        self.manual = manual
        self.silent = silent
        self.library = library
        # Note: daemon=False allows clean shutdown with join()
    
    def run(self):
        """Execute sync operation."""
        try:
            sync = Sync(self.api)
            sync.run(manual=self.manual, silent=self.silent, library=self.library)
        except Exception as e:
            logger.error(f"Sync error: {e}")


class SimklService:
    """
    Main Simkl service class.
    
    Runs as a background service managing the dispatch queue,
    scrobbler, and sync operations.
    """
    
    def __init__(self):
        self.scrobbler = None
        self.sync_thread = None
        self.dispatch_queue = sqlitequeue.SqliteQueue()
        
        threading.Thread.name = "simkl"
    
    def _dispatch_queue(self, data):
        """Add item to dispatch queue."""
        logger.debug(f"Queuing: {data}")
        self.dispatch_queue.append(data)
    
    def _dispatch(self, data):
        """Process a dispatched action."""
        try:
            action = data.get('action')
            logger.debug(f"Dispatch: {action}")
            
            if action == 'started':
                del data['action']
                self.scrobbler.playback_started(data)
            
            elif action in ('stopped', 'ended'):
                self.scrobbler.playback_ended()
            
            elif action == 'paused':
                self.scrobbler.playback_paused()
            
            elif action == 'resumed':
                self.scrobbler.playback_resumed()
            
            elif action in ('seek', 'seekchapter'):
                self.scrobbler.playback_seek()
            
            elif action == 'scanFinished':
                if kodiUtilities.get_setting_as_bool('sync_on_update'):
                    logger.debug("Syncing after library update")
                    self.do_sync()
            
            elif action == 'databaseCleaned':
                if kodiUtilities.get_setting_as_bool('sync_on_update'):
                    logger.debug("Syncing after library clean")
                    self.do_sync()
            
            elif action == 'manualSync':
                if self.sync_thread is None or not self.sync_thread.is_alive():
                    logger.debug("Starting manual sync")
                    self.do_sync(
                        manual=True,
                        silent=data.get('silent', False),
                        library=data.get('library', 'all')
                    )
            
            elif action == 'auth_info':
                # Trigger authentication dialog
                xbmc.executebuiltin("Dialog.Close(all, true)")
                globals.simklapi = SimklAPI(force_auth=True)
            
            elif action == 'settings':
                kodiUtilities.show_settings()
            
            else:
                logger.debug(f"Unknown action: {action}")
                
        except Exception as e:
            message = utilities.create_error(e)
            logger.error(f"Dispatch error: {message}")
    
    def do_sync(self, manual=False, silent=False, library='all'):
        """Start a sync operation."""
        self.sync_thread = SyncThread(globals.simklapi, manual, silent, library)
        self.sync_thread.start()
    
    def run(self):
        """Main service loop."""
        # Startup delay
        startup_delay = kodiUtilities.get_setting_as_int('startup_delay')
        if startup_delay:
            logger.debug(f"Startup delay: {startup_delay}s")
            xbmc.sleep(startup_delay * 1000)
        
        logger.debug("Service starting")
        
        # Purge stale queue items
        self.dispatch_queue.purge()
        
        # Set up event handlers
        self.player = SimklPlayer(action=self._dispatch_queue)
        self.monitor = SimklMonitor(action=self._dispatch_queue)
        
        # Initialize API
        globals.simklapi = SimklAPI()
        
        # Initialize scrobbler
        self.scrobbler = Scrobbler(globals.simklapi)
        
        # Initialize sync thread reference
        self.sync_thread = threading.Thread()
        
        # Main event loop
        while not self.monitor.abortRequested():
            # Process queue
            while len(self.dispatch_queue) and not self.monitor.abortRequested():
                data = self.dispatch_queue.get()
                logger.debug(f"Processing: {data}")
                self._dispatch(data)
            
            # Transition checks during playback
            if xbmc.Player().isPlayingVideo():
                self.scrobbler.transition_check()
            
            # Wait for abort or 1 second
            if self.monitor.waitForAbort(1):
                break
        
        # Shutdown
        logger.debug("Service shutting down")
        
        del self.player
        del self.monitor
        
        if self.sync_thread.is_alive():
            self.sync_thread.join(timeout=5)
