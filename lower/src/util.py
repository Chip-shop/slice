"""Utility functions for debugging and logging"""

import sys

# ============================================================================
# DEBUG CONFIGURATION
# Users can modify these settings to control logging behavior
# ============================================================================

# Enable/disable debug logging
DEBUG_ENABLED = False

# Verbosity level (0-4):
# - 0: No logging
# - 1: Critical/Error messages only
# - 2: Important progress information (function/module evaluation)
# - 3: Detailed evaluation steps (variable/arithmetic operations)
# - 4: Very detailed debugging (all checks and iterations)
DEBUG_VERBOSITY = 0

# Type checking strictness
# If False, allow length mismatches with automatic casting to shorter length
STRICT_TYPE_CHECKING = False

# Print debug logs to console (in addition to or instead of file)
DEBUG_LOG_PRINT = False

# Log file paths
DEBUG_LOG_FILE = "debug.log"
EVALUATE_LOG_FILE = "evaluate.log"  
TRANSLATE_LOG_FILE = "translate.log"

# ============================================================================

class DebugLogger:
    """Debug logger that can write to both console and file with verbosity levels
    
    Verbosity levels:
    - 0: No logging
    - 1: Critical/Error messages only
    - 2: Important progress information (function/module evaluation)
    - 3: Detailed evaluation steps (variable/arithmetic operations)
    - 4: Very detailed debugging (all checks and iterations)
    """
    
    def __init__(self, log_file=None, enabled=True, verbosity=4):
        self.log_file = log_file
        self.enabled = enabled
        self.verbosity = verbosity
        self.file_handle = None
        
        # Only open log file if logging is enabled and verbosity > 0
        if self.log_file and self.enabled and self.verbosity > 0:
            self.file_handle = open(self.log_file, 'w')
    
    def log(self, message, category="DEBUG", level=3):
        """Log a debug message
        
        Args:
            message: The message to log
            category: Category/tag for the message
            level: Verbosity level (1-4). Message only logged if level <= self.verbosity
        """
        if not self.enabled or level > self.verbosity:
            return
        
        formatted_msg = f"[{category}] {message}"
        
        # Print to console if DEBUG_LOG_PRINT is enabled
        if DEBUG_LOG_PRINT:
            print(formatted_msg)
        
        # Write to file if configured
        if self.file_handle:
            self.file_handle.write(formatted_msg + "\n")
            self.file_handle.flush()
    
    def set_verbosity(self, level):
        """Set the verbosity level (0-4)"""
        self.verbosity = max(0, min(4, level))
    
    def close(self):
        """Close the log file"""
        if self.file_handle:
            self.file_handle.close()
            self.file_handle = None
    
    def __del__(self):
        """Cleanup on deletion"""
        self.close()

# Global debug logger instance
_debug_logger = None

def init_debug_logger(log_file="debug.log", enabled=True, verbosity=4):
    """Initialize the global debug logger
    
    Args:
        log_file: Path to log file
        enabled: Whether logging is enabled
        verbosity: Verbosity level (0-4)
    """
    global _debug_logger
    _debug_logger = DebugLogger(log_file, enabled, verbosity)
    return _debug_logger

def get_debug_logger():
    """Get the global debug logger instance"""
    global _debug_logger
    if _debug_logger is None:
        _debug_logger = DebugLogger(enabled=False)
    return _debug_logger

def debug_log(message, category="DEBUG", level=3):
    """Convenience function to log a debug message
    
    Args:
        message: The message to log
        category: Category/tag for the message
        level: Verbosity level (1-4, default 3)
    """
    logger = get_debug_logger()
    logger.log(message, category, level)
