"""Rate limiter for Gemini 3 Flash API.

Implements rate limiting to stay within:
- 5 RPM (requests per minute)
- 250K TPM (tokens per minute)
- 20 RPD (requests per day)
"""
import asyncio
import time
import logging
from dataclasses import dataclass, field
from datetime import datetime, date
from collections import deque
from typing import Deque, Optional, Tuple

from ..config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)


@dataclass
class RateLimitStatus:
    """Current rate limit status."""
    rpm_remaining: int
    tpm_remaining: int
    rpd_remaining: int
    wait_seconds: float = 0.0
    can_proceed: bool = True
    warning: Optional[str] = None


class GeminiRateLimiter:
    """Rate limiter for Gemini 3 Flash API.
    
    Tracks requests and tokens to ensure we stay within limits:
    - 5 RPM (requests per minute)
    - 250K TPM (tokens per minute)  
    - 20 RPD (requests per day)
    """
    
    def __init__(
        self,
        rpm_limit: int = None,
        tpm_limit: int = None,
        rpd_limit: int = None,
    ):
        self.rpm_limit = rpm_limit or getattr(settings, 'gemini_rpm', 5)
        self.tpm_limit = tpm_limit or getattr(settings, 'gemini_tpm', 250000)
        self.rpd_limit = rpd_limit or getattr(settings, 'gemini_rpd', 20)
        
        # Track requests in the current minute (timestamps)
        self._minute_requests: Deque[float] = deque()
        
        # Track tokens in the current minute (timestamp, tokens)
        self._minute_tokens: Deque[tuple] = deque()
        
        # Track daily requests
        self._daily_count: int = 0
        self._daily_date: Optional[date] = None
        
        # Lock for thread safety
        self._lock = asyncio.Lock()
    
    def _cleanup_minute_window(self):
        """Remove entries older than 60 seconds."""
        now = time.time()
        cutoff = now - 60.0
        
        # Cleanup request timestamps
        while self._minute_requests and self._minute_requests[0] < cutoff:
            self._minute_requests.popleft()
        
        # Cleanup token entries
        while self._minute_tokens and self._minute_tokens[0][0] < cutoff:
            self._minute_tokens.popleft()
    
    def _reset_daily_if_needed(self):
        """Reset daily counter if it's a new day."""
        today = date.today()
        if self._daily_date != today:
            self._daily_date = today
            self._daily_count = 0
            logger.info(f"Daily rate limit reset for {today}")
    
    def get_status(self) -> RateLimitStatus:
        """Get current rate limit status."""
        self._cleanup_minute_window()
        self._reset_daily_if_needed()
        
        current_rpm = len(self._minute_requests)
        current_tpm = sum(t[1] for t in self._minute_tokens)
        
        rpm_remaining = max(0, self.rpm_limit - current_rpm)
        tpm_remaining = max(0, self.tpm_limit - current_tpm)
        rpd_remaining = max(0, self.rpd_limit - self._daily_count)
        
        # Calculate wait time if we're at limit
        wait_seconds = 0.0
        if current_rpm >= self.rpm_limit and self._minute_requests:
            oldest = self._minute_requests[0]
            wait_seconds = max(0, 60.0 - (time.time() - oldest))
        
        can_proceed = rpm_remaining > 0 and rpd_remaining > 0
        
        warning = None
        if rpd_remaining <= 5:
            warning = f"警告: 今日剩余请求仅 {rpd_remaining} 次！"
        
        return RateLimitStatus(
            rpm_remaining=rpm_remaining,
            tpm_remaining=tpm_remaining,
            rpd_remaining=rpd_remaining,
            wait_seconds=wait_seconds,
            can_proceed=can_proceed,
            warning=warning
        )
    
    async def wait_for_quota(self, estimated_tokens: int = 0) -> RateLimitStatus:
        """Wait until we have available quota.
        
        Args:
            estimated_tokens: Estimated tokens for the next request
            
        Returns:
            RateLimitStatus after waiting
        """
        async with self._lock:
            while True:
                status = self.get_status()
                
                if status.warning:
                    logger.warning(status.warning)
                
                if not status.can_proceed:
                    if status.rpd_remaining <= 0:
                        raise RuntimeError(
                            f"已达到每日请求限制 ({self.rpd_limit} RPD)。"
                            f"请明天再试或使用其他API密钥。"
                        )
                
                if status.rpm_remaining > 0:
                    # Check TPM limit
                    if estimated_tokens > 0 and status.tpm_remaining < estimated_tokens:
                        wait_time = 60.0 - (time.time() - self._minute_tokens[0][0]) if self._minute_tokens else 60.0
                        logger.info(f"TPM限制: 等待 {wait_time:.1f}s (剩余: {status.tpm_remaining} tokens)")
                        await asyncio.sleep(wait_time)
                        continue
                    return status
                
                # Wait for next available slot
                logger.info(f"RPM限制: 等待 {status.wait_seconds:.1f}s")
                await asyncio.sleep(status.wait_seconds + 0.1)
    
    def wait_for_quota_sync(self, estimated_tokens: int = 0) -> RateLimitStatus:
        """Synchronous version of wait_for_quota."""
        while True:
            status = self.get_status()
            
            if status.warning:
                logger.warning(status.warning)
            
            if not status.can_proceed:
                if status.rpd_remaining <= 0:
                    raise RuntimeError(
                        f"已达到每日请求限制 ({self.rpd_limit} RPD)。"
                        f"请明天再试或使用其他API密钥。"
                    )
            
            if status.rpm_remaining > 0:
                if estimated_tokens > 0 and status.tpm_remaining < estimated_tokens:
                    wait_time = 60.0 - (time.time() - self._minute_tokens[0][0]) if self._minute_tokens else 60.0
                    logger.info(f"TPM限制: 等待 {wait_time:.1f}s")
                    time.sleep(wait_time)
                    continue
                return status
            
            logger.info(f"RPM限制: 等待 {status.wait_seconds:.1f}s")
            time.sleep(status.wait_seconds + 0.1)
    
    def consume(self, tokens_used: int = 0):
        """Record a completed request.
        
        Args:
            tokens_used: Actual tokens used in the request
        """
        now = time.time()
        self._reset_daily_if_needed()
        
        self._minute_requests.append(now)
        if tokens_used > 0:
            self._minute_tokens.append((now, tokens_used))
        
        self._daily_count += 1
        
        status = self.get_status()
        logger.debug(
            f"API调用: RPM={self.rpm_limit - status.rpm_remaining}/{self.rpm_limit}, "
            f"RPD={self._daily_count}/{self.rpd_limit}"
        )
    
    def can_complete_book(self, estimated_requests: int) -> Tuple[bool, str]:
        """Check if we can complete a book translation.
        
        Args:
            estimated_requests: Estimated number of API requests needed
            
        Returns:
            (can_complete, message) tuple
        """
        self._reset_daily_if_needed()
        rpd_remaining = self.rpd_limit - self._daily_count
        
        if estimated_requests > rpd_remaining:
            return False, (
                f"预计需要 {estimated_requests} 次请求，但今日仅剩 {rpd_remaining} 次。"
                f"建议合并文本块或明天继续。"
            )
        
        # Estimate time needed (RPM limit)
        minutes_needed = estimated_requests / self.rpm_limit
        
        return True, f"预计需要约 {minutes_needed:.1f} 分钟完成翻译。"


# Global rate limiter instance
_rate_limiter: Optional[GeminiRateLimiter] = None


def get_rate_limiter() -> GeminiRateLimiter:
    """Get the global rate limiter instance."""
    global _rate_limiter
    if _rate_limiter is None:
        _rate_limiter = GeminiRateLimiter()
    return _rate_limiter
