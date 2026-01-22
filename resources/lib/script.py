# -*- coding: utf-8 -*-
"""
Script module for handling manual addon invocations.
"""
import logging
import json

from resources.lib import globals
from resources.lib import kodiUtilities
from resources.lib.simklapi import SimklAPI

logger = logging.getLogger(__name__)


def run_script(args):
    """
    Handle script invocation.
    
    Args:
        args: List of command-line arguments
    """
    logger.debug(f"Script invoked with args: {args}")
    
    # Parse arguments
    params = {}
    for arg in args:
        if '=' in arg:
            key, value = arg.split('=', 1)
            params[key] = value
        else:
            params[arg] = True
    
    action = params.get('action', 'settings')
    
    if action == 'settings':
        kodiUtilities.show_settings()
    
    elif action == 'auth':
        authenticate()
    
    elif action == 'sync':
        sync(
            silent=params.get('silent', 'False').lower() == 'true',
            library=params.get('library', 'all')
        )
    
    elif action == 'logout':
        logout()
    
    else:
        logger.warning(f"Unknown script action: {action}")


def authenticate():
    """Start the authentication flow."""
    logger.debug("Starting authentication")
    
    api = SimklAPI()
    
    # Request device code
    device_code = api.request_device_code()
    
    if not device_code:
        kodiUtilities.notification("Simkl", "Failed to get device code")
        return
    
    user_code = device_code.get('user_code', '')
    verification_url = device_code.get('verification_url', 'https://simkl.com/pin')
    expires_in = device_code.get('expires_in', 900)
    interval = device_code.get('interval', 5)
    
    # Show dialog with code
    from resources.lib.deviceAuthDialog import DeviceAuthDialog
    
    dialog = DeviceAuthDialog(
        "script-simkl-DeviceAuthDialog.xml",
        kodiUtilities.__addon__.getAddonInfo('path'),
        code=user_code,
        url=verification_url
    )
    
    # Poll for token in background
    import threading
    import time
    import xbmc
    
    result = {'success': False, 'api': api}
    stop_polling = threading.Event()
    
    def poll_token():
        start_time = time.time()
        while not stop_polling.is_set():
            if time.time() - start_time > expires_in:
                logger.debug("Device code expired")
                break
            
            token_result = api.poll_for_token(user_code)
            
            if token_result and 'access_token' in token_result:
                result['success'] = True
                break
            
            # Wait before next poll
            for _ in range(interval):
                if stop_polling.is_set():
                    break
                time.sleep(1)
    
    poll_thread = threading.Thread(target=poll_token)
    poll_thread.daemon = True
    poll_thread.start()
    
    # Show dialog (blocks until closed)
    dialog.doModal()
    
    # Stop polling
    stop_polling.set()
    poll_thread.join(timeout=2)
    
    # Check result
    if result['success']:
        kodiUtilities.notification("Simkl", "Authentication successful!")
        globals.simklapi = result['api']
    else:
        kodiUtilities.notification("Simkl", "Authentication cancelled or expired")
    
    del dialog


def sync(silent=False, library='all'):
    """Trigger a manual sync."""
    logger.debug(f"Manual sync: library={library}, silent={silent}")
    
    # Queue the sync action for the service to handle
    from resources.lib.sqlitequeue import SqliteQueue
    queue = SqliteQueue()
    queue.append({
        'action': 'manualSync',
        'silent': silent,
        'library': library
    })


def logout():
    """Log out and clear credentials."""
    api = SimklAPI()
    api.logout()
    kodiUtilities.notification("Simkl", "Logged out successfully")
