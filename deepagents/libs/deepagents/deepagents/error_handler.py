"""Error handling for DeepAgent with AI Gateway integration.

This module provides error classification and retry logic according to
the AI Gateway contract specifications.
"""

import asyncio
import time
from enum import Enum
from typing import Any, Callable, Optional

from opentelemetry import trace


class MCPErrorCode(str, Enum):
    """MCP error codes from AI Gateway."""
    
    PROTOCOL_UNSUPPORTED = "MCP_PROTOCOL_UNSUPPORTED"
    AUTH_DENIED = "MCP_AUTH_DENIED"
    POLICY_DENIED = "MCP_POLICY_DENIED"
    RATE_LIMITED = "MCP_RATE_LIMITED"
    UPSTREAM_TIMEOUT = "MCP_UPSTREAM_TIMEOUT"


class AIErrorCode(str, Enum):
    """AI Gateway error codes."""
    
    ROUTE_UNAVAILABLE = "AI_ROUTE_UNAVAILABLE"
    MODEL_ERROR = "AI_MODEL_ERROR"
    INVALID_REQUEST = "AI_INVALID_REQUEST"


class DeepAgentError(Exception):
    """Base exception for DeepAgent errors."""
    
    def __init__(self, message: str, code: str, retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.retryable = retryable
        self.timestamp = time.time()


class MCPError(DeepAgentError):
    """MCP-related errors."""
    
    def __init__(self, message: str, code: MCPErrorCode, retryable: bool = False):
        super().__init__(message, code, retryable)


class AIError(DeepAgentError):
    """AI Gateway-related errors."""
    
    def __init__(self, message: str, code: AIErrorCode, retryable: bool = False):
        super().__init__(message, code, retryable)


class ErrorHandler:
    """Handles error classification and retry logic."""
    
    def __init__(self, max_retries: int = 3):
        self.max_retries = max_retries
    
    def classify_error(self, error: Exception) -> DeepAgentError:
        """Classify an error into appropriate DeepAgentError type.
        
        Args:
            error: The exception to classify
            
        Returns:
            Classified DeepAgentError
        """
        error_str = str(error).upper()
        
        # MCP errors
        if "PROTOCOL" in error_str or "UNSUPPORTED" in error_str:
            return MCPError(
                str(error),
                MCPErrorCode.PROTOCOL_UNSUPPORTED,
                retryable=False
            )
        elif "AUTH" in error_str or "UNAUTHORIZED" in error_str:
            return MCPError(
                str(error),
                MCPErrorCode.AUTH_DENIED,
                retryable=False
            )
        elif "POLICY" in error_str or "FORBIDDEN" in error_str:
            return MCPError(
                str(error),
                MCPErrorCode.POLICY_DENIED,
                retryable=False
            )
        elif "RATE" in error_str or "429" in error_str:
            return MCPError(
                str(error),
                MCPErrorCode.RATE_LIMITED,
                retryable=True
            )
        elif "TIMEOUT" in error_str:
            return MCPError(
                str(error),
                MCPErrorCode.UPSTREAM_TIMEOUT,
                retryable=True
            )
        
        # AI errors
        elif "ROUTE" in error_str or "UNAVAILABLE" in error_str:
            return AIError(
                str(error),
                AIErrorCode.ROUTE_UNAVAILABLE,
                retryable=False
            )
        elif "MODEL" in error_str:
            return AIError(
                str(error),
                AIErrorCode.MODEL_ERROR,
                retryable=True
            )
        else:
            # Default to generic error
            return DeepAgentError(str(error), "UNKNOWN_ERROR", retryable=False)
    
    async def retry_with_backoff(
        self,
        func: Callable,
        *args,
        max_retries: Optional[int] = None,
        base_delay: float = 1.0,
        max_delay: float = 10.0,
        **kwargs
    ) -> Any:
        """Retry a function with exponential backoff.
        
        Args:
            func: Async function to retry
            *args: Positional arguments
            max_retries: Maximum number of retries (overrides instance default)
            base_delay: Base delay in seconds
            max_delay: Maximum delay in seconds
            **kwargs: Keyword arguments
            
        Returns:
            Function result
            
        Raises:
            DeepAgentError: If all retries fail or error is not retryable
        """
        retries = max_retries if max_retries is not None else self.max_retries
        last_error = None
        
        for attempt in range(retries + 1):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                classified_error = self.classify_error(e)
                last_error = classified_error
                
                # Check if error is retryable
                if not classified_error.retryable:
                    raise classified_error
                
                # Check if we've exhausted retries
                if attempt >= retries:
                    raise classified_error
                
                # Calculate delay with exponential backoff
                delay = min(base_delay * (2 ** attempt), max_delay)
                
                # Log retry attempt
                print(f"Retry {attempt + 1}/{retries} after {delay}s: {classified_error}")
                
                await asyncio.sleep(delay)
        
        # Should never reach here, but just in case
        raise last_error
    
    def should_retry(self, error: DeepAgentError) -> bool:
        """Check if an error should be retried.
        
        Args:
            error: The error to check
            
        Returns:
            True if error is retryable
        """
        return error.retryable
    
    def get_retry_after(self, error: Exception) -> Optional[float]:
        """Extract retry-after value from error if available.
        
        Args:
            error: The exception to parse
            
        Returns:
            Retry-after delay in seconds, or None if not available
        """
        # Try to extract retry-after from HTTP headers
        if hasattr(error, "response") and hasattr(error.response, "headers"):
            retry_after = error.response.headers.get("Retry-After")
            if retry_after:
                try:
                    return float(retry_after)
                except ValueError:
                    pass
        
        return None


# Global error handler instance
_error_handler: Optional[ErrorHandler] = None


def get_error_handler() -> ErrorHandler:
    """Get or create global error handler instance."""
    global _error_handler
    if _error_handler is None:
        _error_handler = ErrorHandler()
    return _error_handler


def init_error_handler(max_retries: int = 3) -> ErrorHandler:
    """Initialize global error handler with custom configuration.
    
    Args:
        max_retries: Maximum number of retries
        
    Returns:
        Configured error handler instance
    """
    global _error_handler
    _error_handler = ErrorHandler(max_retries=max_retries)
    return _error_handler
