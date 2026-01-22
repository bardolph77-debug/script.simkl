# -*- coding: utf-8 -*-
"""Kodi logging configuration for Simkl addon"""
import logging
import xbmc
import xbmcaddon

__addon__ = xbmcaddon.Addon('script.simkl')


class KodiLogHandler(logging.Handler):
    """Logging handler that writes to Kodi's log file."""
    
    LEVELS = {
        logging.CRITICAL: xbmc.LOGFATAL,
        logging.ERROR: xbmc.LOGERROR,
        logging.WARNING: xbmc.LOGWARNING,
        logging.INFO: xbmc.LOGINFO,
        logging.DEBUG: xbmc.LOGDEBUG,
        logging.NOTSET: xbmc.LOGNONE,
    }
    
    def __init__(self):
        super().__init__()
        addon_id = __addon__.getAddonInfo('id')
        prefix = "[%s] " % addon_id
        formatter = logging.Formatter(prefix + '%(name)s: %(message)s')
        self.setFormatter(formatter)
    
    def emit(self, record):
        try:
            kodi_level = self.LEVELS.get(record.levelno, xbmc.LOGDEBUG)
            xbmc.log(self.format(record), level=kodi_level)
        except Exception:
            pass  # Avoid recursion


def config():
    """Configure logging for the addon."""
    logger = logging.getLogger()
    logger.addHandler(KodiLogHandler())
    logger.setLevel(logging.DEBUG)
