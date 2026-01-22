# -*- coding: utf-8 -*-
"""
Simkl Kodi Addon - Script Entry Point
This file handles manual addon invocations (settings, sync, etc.)
"""
import logging
import sys
import xbmcaddon

from resources.lib import kodilogging
from resources.lib.script import run_script

__addon__ = xbmcaddon.Addon('script.simkl')
kodilogging.config()
logger = logging.getLogger(__name__)

if __name__ == '__main__':
    args = sys.argv[1:] if len(sys.argv) > 1 else []
    run_script(args)
