# -*- coding: utf-8 -*-
"""
Simkl Kodi Addon - Service Entry Point
This file runs as a background service when Kodi starts.
"""
import logging
import xbmcaddon

from resources.lib import kodilogging
from resources.lib.service import SimklService
from resources.lib.utilities import create_error

__addon__ = xbmcaddon.Addon('script.simkl')
__addonversion__ = __addon__.getAddonInfo('version')
__addonid__ = __addon__.getAddonInfo('id')

kodilogging.config()
logger = logging.getLogger(__name__)

logger.debug("Loading '%s' version '%s'" % (__addonid__, __addonversion__))

try:
    SimklService().run()
except Exception as ex:
    message = create_error(ex)
    logger.fatal(message)

logger.debug("'%s' shutting down." % __addonid__)
