# -*- coding: utf-8 -*-
"""
Sync module for Simkl addon

Handles bidirectional synchronization between Kodi library and Simkl.
"""
import logging

from resources.lib import kodiUtilities
from resources.lib import utilities

logger = logging.getLogger(__name__)


class Sync:
    """
    Synchronization manager for Kodi ↔ Simkl.
    """
    
    def __init__(self, api):
        """
        Initialize sync.
        
        Args:
            api: SimklAPI instance
        """
        self.api = api
    
    def run(self, manual=False, silent=False, library='all'):
        """
        Run synchronization.
        
        Args:
            manual: True if triggered manually by user
            silent: True to suppress notifications
            library: 'all', 'movies', or 'shows'
        """
        if not self.api.is_authenticated():
            logger.debug("Not authenticated, skipping sync")
            if not silent:
                kodiUtilities.notification("Simkl", "Please authenticate first")
            return
        
        logger.debug(f"Starting sync: manual={manual}, library={library}")
        
        if not silent:
            kodiUtilities.notification("Simkl", "Sync started...")
        
        try:
            if library in ('all', 'movies'):
                self._sync_movies()
            
            if library in ('all', 'shows'):
                self._sync_shows()
            
            if not silent:
                kodiUtilities.notification("Simkl", "Sync completed")
            
        except Exception as e:
            logger.error(f"Sync error: {e}")
            if not silent:
                kodiUtilities.notification("Simkl", "Sync failed")
    
    def _sync_movies(self):
        """Sync movies between Kodi and Simkl."""
        logger.debug("Syncing movies...")
        
        # Get Kodi movies
        kodi_movies = kodiUtilities.get_movies_from_kodi()
        logger.debug(f"Found {len(kodi_movies)} movies in Kodi")
        
        # Get Simkl watched movies
        simkl_movies = self.api.get_watched_movies() or []
        logger.debug(f"Found {len(simkl_movies)} watched movies on Simkl")
        
        # Sync Kodi → Simkl (watched in Kodi, not in Simkl)
        movies_to_add = []
        for kodi_movie in kodi_movies:
            if kodi_movie.get('playcount', 0) > 0:
                # Check if already in Simkl
                match = utilities.find_movie_match(kodi_movie, simkl_movies)
                if not match:
                    ids = utilities.extract_ids_from_kodi(kodi_movie)
                    if ids:
                        movies_to_add.append({'ids': ids})
        
        if movies_to_add:
            logger.debug(f"Adding {len(movies_to_add)} movies to Simkl")
            self.api.add_to_history({'movies': movies_to_add})
        
        # Sync Simkl → Kodi (watched in Simkl, not in Kodi)
        if kodiUtilities.get_setting_as_bool('sync_watched_from_simkl'):
            for simkl_movie in simkl_movies:
                simkl_ids = simkl_movie.get('movie', {}).get('ids', {})
                
                for kodi_movie in kodi_movies:
                    kodi_ids = utilities.extract_ids_from_kodi(kodi_movie)
                    
                    # Check for ID match
                    for id_type in ['imdb', 'tmdb']:
                        if id_type in kodi_ids and id_type in simkl_ids:
                            if str(kodi_ids[id_type]) == str(simkl_ids[id_type]):
                                # Found match - mark as watched in Kodi if not already
                                if kodi_movie.get('playcount', 0) == 0:
                                    movie_id = kodi_movie.get('movieid')
                                    if movie_id:
                                        kodiUtilities.set_movie_playcount(movie_id, 1)
                                        logger.debug(f"Marked movie {movie_id} as watched in Kodi")
                                break
    
    def _sync_shows(self):
        """Sync TV shows between Kodi and Simkl."""
        logger.debug("Syncing shows...")
        
        # Get Kodi shows and episodes
        kodi_shows = kodiUtilities.get_tv_shows_from_kodi()
        kodi_episodes = kodiUtilities.get_episodes_from_kodi()
        
        logger.debug(f"Found {len(kodi_shows)} shows, {len(kodi_episodes)} episodes in Kodi")
        
        # Get Simkl watched shows
        simkl_shows = self.api.get_watched_shows() or []
        simkl_watching = self.api.get_watching_shows() or []
        all_simkl_shows = simkl_shows + simkl_watching
        
        logger.debug(f"Found {len(all_simkl_shows)} shows on Simkl")
        
        # Group episodes by show
        episodes_by_show = {}
        for ep in kodi_episodes:
            show_id = ep.get('tvshowid')
            if show_id not in episodes_by_show:
                episodes_by_show[show_id] = []
            episodes_by_show[show_id].append(ep)
        
        # Sync Kodi → Simkl
        shows_to_add = []
        for show in kodi_shows:
            show_id = show.get('tvshowid')
            show_ids = utilities.extract_ids_from_kodi(show)
            
            if not show_ids:
                continue
            
            # Get watched episodes for this show
            show_episodes = episodes_by_show.get(show_id, [])
            watched_episodes = [ep for ep in show_episodes if ep.get('playcount', 0) > 0]
            
            if watched_episodes:
                # Group by season
                seasons = {}
                for ep in watched_episodes:
                    season_num = ep.get('season')
                    if season_num not in seasons:
                        seasons[season_num] = []
                    seasons[season_num].append({'number': ep.get('episode')})
                
                shows_to_add.append({
                    'ids': show_ids,
                    'seasons': [{'number': s, 'episodes': eps} for s, eps in seasons.items()]
                })
        
        if shows_to_add:
            logger.debug(f"Adding {len(shows_to_add)} shows to Simkl")
            self.api.add_to_history({'shows': shows_to_add})
