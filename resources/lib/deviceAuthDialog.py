# -*- coding: utf-8 -*-
"""
Device authentication dialog handler.
"""
import logging
import xbmcgui

logger = logging.getLogger(__name__)


class DeviceAuthDialog(xbmcgui.WindowXMLDialog):
    """
    Dialog showing device authentication code and URL.
    """
    
    # Control IDs (must match XML)
    CONTROL_CODE_LABEL = 100
    CONTROL_URL_LABEL = 101
    CONTROL_CLOSE_BUTTON = 102
    
    def __init__(self, xml_file, script_path, code='', url=''):
        """
        Initialize dialog.
        
        Args:
            xml_file: Path to the XML skin file
            script_path: Path to the addon
            code: User code to display
            url: Verification URL to display
        """
        super().__init__(xml_file, script_path)
        self.code = code
        self.url = url
    
    def onInit(self):
        """Called when dialog is initialized."""
        logger.debug(f"Auth dialog init: code={self.code}, url={self.url}")
        
        # Set code label
        try:
            code_label = self.getControl(self.CONTROL_CODE_LABEL)
            if code_label:
                code_label.setLabel(self.code)
        except Exception as e:
            logger.debug(f"Could not set code label: {e}")
        
        # Set URL label
        try:
            url_label = self.getControl(self.CONTROL_URL_LABEL)
            if url_label:
                url_label.setLabel(self.url)
        except Exception as e:
            logger.debug(f"Could not set URL label: {e}")
    
    def onClick(self, control_id):
        """Handle control clicks."""
        if control_id == self.CONTROL_CLOSE_BUTTON:
            self.close()
    
    def onAction(self, action):
        """Handle actions."""
        # Close on back/escape
        if action.getId() in (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU):
            self.close()
