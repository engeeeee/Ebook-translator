"""Translator module - handles LLM API calls for translation."""
import asyncio
import time
from dataclasses import dataclass
from typing import List, Dict, Any, Optional
from datetime import datetime

from ..config import get_settings, LLMProvider
from .context_engine import ContextEngine, TranslationContext
from .rate_limiter import get_rate_limiter

settings = get_settings()
logger = __import__('logging').getLogger(__name__)


@dataclass
class TranslationResult:
    """Result of a translation."""
    translated_text: str
    tokens_used: int
    translation_time: float
    retries: int
    cost: float


class Translator:
    """Handles translation via LLM API (OpenAI or Gemini)."""
    
    def __init__(
        self,
        provider: Optional[LLMProvider] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        max_retries: int = 3
    ):
        self.provider = provider or settings.llm_provider
        self.max_retries = max_retries
        self.context_engine = ContextEngine()
        
        # Initialize based on provider
        if self.provider == LLMProvider.GEMINI:
            self._init_gemini(api_key, model)
        else:
            self._init_openai(api_key, model)
        
        # Rate limiting - use Gemini rate limiter for Gemini provider
        self.request_count = 0
        self.last_request_time = 0
        self.min_request_interval = 0.1  # 100ms between requests
        
        # Get rate limiter for Gemini
        if self.provider == LLMProvider.GEMINI:
            self.rate_limiter = get_rate_limiter()
        else:
            self.rate_limiter = None
    
    def _init_openai(self, api_key: Optional[str], model: Optional[str]):
        """Initialize OpenAI client."""
        from openai import OpenAI, AsyncOpenAI
        
        self.api_key = api_key or settings.openai_api_key
        self.model = model or settings.openai_model
        self.client = OpenAI(api_key=self.api_key)
        self.async_client = AsyncOpenAI(api_key=self.api_key)
    
    def _init_gemini(self, api_key: Optional[str], model: Optional[str]):
        """Initialize Gemini client."""
        import google.generativeai as genai
        
        self.api_key = api_key or settings.gemini_api_key
        self.model = model or settings.gemini_model
        genai.configure(api_key=self.api_key)
        self.client = genai.GenerativeModel(self.model)
    
    def translate_block(
        self,
        source_text: str,
        block_type: str = "paragraph",
        glossary: List[Dict[str, Any]] = None,
        style_guide: Optional[Dict[str, Any]] = None,
        chapter_title: Optional[str] = None,
        chapter_summary: Optional[str] = None,
        recent_translations: Optional[List[Dict[str, str]]] = None,
    ) -> TranslationResult:
        """
        Translate a single block of text.
        
        Args:
            source_text: Text to translate
            block_type: Type of block (paragraph, heading, etc.)
            glossary: List of glossary terms
            style_guide: Style preferences
            chapter_title: Current chapter title
            chapter_summary: Brief chapter summary
            recent_translations: Recent translations for context
        
        Returns:
            TranslationResult with translated text and metadata
        """
        start_time = time.time()
        
        # Build context
        context = self.context_engine.build_context(
            source_text=source_text,
            block_type=block_type,
            glossary=glossary or [],
            style_guide=style_guide,
            chapter_title=chapter_title,
            chapter_summary=chapter_summary,
            recent_translations=recent_translations
        )
        
        # Rate limiting
        self._apply_rate_limit()
        
        # Call appropriate API
        if self.provider == LLMProvider.GEMINI:
            translated_text, tokens_used, retries = self._translate_with_gemini(context)
        else:
            translated_text, tokens_used, retries = self._translate_with_openai(context)
        
        translation_time = time.time() - start_time
        
        # Calculate cost
        cost = self._calculate_cost(source_text, translated_text)
        
        return TranslationResult(
            translated_text=translated_text,
            tokens_used=tokens_used,
            translation_time=translation_time,
            retries=retries,
            cost=cost
        )
    
    def _translate_with_gemini(self, context: TranslationContext) -> tuple:
        """Translate using Gemini API."""
        import google.generativeai as genai
        from google.api_core import exceptions as google_exceptions
        
        translated_text = ""
        tokens_used = 0
        retries = 0
        
        # Combine system and user prompts for Gemini
        full_prompt = f"{context.system_prompt}\n\n{context.user_prompt}"
        
        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.generate_content(
                    full_prompt,
                    generation_config=genai.types.GenerationConfig(
                        temperature=0.3,
                        max_output_tokens=settings.max_tokens_per_request,
                    )
                )
                
                translated_text = response.text.strip()
                
                # Get token count if available
                if hasattr(response, 'usage_metadata'):
                    tokens_used = getattr(response.usage_metadata, 'total_token_count', 0)
                
                # Record for rate limiting
                self._record_api_call(tokens_used)
                
                break
                
            except google_exceptions.ResourceExhausted:
                retries = attempt + 1
                wait_time = 2 ** attempt
                time.sleep(wait_time)
                
            except Exception as e:
                retries = attempt + 1
                if attempt == self.max_retries:
                    raise RuntimeError(f"Gemini translation failed: {str(e)}")
                time.sleep(1)
        
        return translated_text, tokens_used, retries
    
    def _translate_with_openai(self, context: TranslationContext) -> tuple:
        """Translate using OpenAI API."""
        from openai import RateLimitError, APIError
        
        translated_text = ""
        tokens_used = 0
        retries = 0
        
        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": context.system_prompt},
                        {"role": "user", "content": context.user_prompt}
                    ],
                    temperature=0.3,
                    max_tokens=settings.max_tokens_per_request,
                )
                
                translated_text = response.choices[0].message.content.strip()
                tokens_used = response.usage.total_tokens if response.usage else 0
                break
                
            except RateLimitError:
                retries = attempt + 1
                wait_time = 2 ** attempt
                time.sleep(wait_time)
                
            except APIError as e:
                retries = attempt + 1
                if attempt == self.max_retries:
                    raise RuntimeError(f"OpenAI translation failed: {str(e)}")
                time.sleep(1)
        
        return translated_text, tokens_used, retries
    
    async def translate_block_async(
        self,
        source_text: str,
        block_type: str = "paragraph",
        glossary: List[Dict[str, Any]] = None,
        style_guide: Optional[Dict[str, Any]] = None,
        chapter_title: Optional[str] = None,
        chapter_summary: Optional[str] = None,
        recent_translations: Optional[List[Dict[str, str]]] = None,
    ) -> TranslationResult:
        """Async version of translate_block."""
        start_time = time.time()
        
        # Build context
        context = self.context_engine.build_context(
            source_text=source_text,
            block_type=block_type,
            glossary=glossary or [],
            style_guide=style_guide,
            chapter_title=chapter_title,
            chapter_summary=chapter_summary,
            recent_translations=recent_translations
        )
        
        # Call appropriate API
        if self.provider == LLMProvider.GEMINI:
            translated_text, tokens_used, retries = await self._translate_with_gemini_async(context)
        else:
            translated_text, tokens_used, retries = await self._translate_with_openai_async(context)
        
        translation_time = time.time() - start_time
        cost = self._calculate_cost(source_text, translated_text)
        
        return TranslationResult(
            translated_text=translated_text,
            tokens_used=tokens_used,
            translation_time=translation_time,
            retries=retries,
            cost=cost
        )
    
    async def _translate_with_gemini_async(self, context: TranslationContext) -> tuple:
        """Async translate using Gemini API."""
        import google.generativeai as genai
        from google.api_core import exceptions as google_exceptions
        
        translated_text = ""
        tokens_used = 0
        retries = 0
        
        full_prompt = f"{context.system_prompt}\n\n{context.user_prompt}"
        
        for attempt in range(self.max_retries + 1):
            try:
                response = await self.client.generate_content_async(
                    full_prompt,
                    generation_config=genai.types.GenerationConfig(
                        temperature=0.3,
                        max_output_tokens=settings.max_tokens_per_request,
                    )
                )
                
                translated_text = response.text.strip()
                if hasattr(response, 'usage_metadata'):
                    tokens_used = getattr(response.usage_metadata, 'total_token_count', 0)
                
                # Record for rate limiting
                self._record_api_call(tokens_used)
                
                break
                
            except google_exceptions.ResourceExhausted:
                retries = attempt + 1
                await asyncio.sleep(2 ** attempt)
                
            except Exception as e:
                retries = attempt + 1
                if attempt == self.max_retries:
                    raise RuntimeError(f"Gemini translation failed: {str(e)}")
                await asyncio.sleep(1)
        
        return translated_text, tokens_used, retries
    
    async def _translate_with_openai_async(self, context: TranslationContext) -> tuple:
        """Async translate using OpenAI API."""
        from openai import RateLimitError, APIError
        
        translated_text = ""
        tokens_used = 0
        retries = 0
        
        for attempt in range(self.max_retries + 1):
            try:
                response = await self.async_client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": context.system_prompt},
                        {"role": "user", "content": context.user_prompt}
                    ],
                    temperature=0.3,
                    max_tokens=settings.max_tokens_per_request,
                )
                
                translated_text = response.choices[0].message.content.strip()
                tokens_used = response.usage.total_tokens if response.usage else 0
                break
                
            except RateLimitError:
                retries = attempt + 1
                await asyncio.sleep(2 ** attempt)
                
            except APIError as e:
                retries = attempt + 1
                if attempt == self.max_retries:
                    raise RuntimeError(f"OpenAI translation failed: {str(e)}")
                await asyncio.sleep(1)
        
        return translated_text, tokens_used, retries
    
    def _apply_rate_limit(self, estimated_tokens: int = 0):
        """Apply rate limiting between requests.
        
        For Gemini, uses the rate limiter to enforce RPM/TPM/RPD limits.
        """
        if self.rate_limiter and self.provider == LLMProvider.GEMINI:
            # Use Gemini rate limiter
            status = self.rate_limiter.wait_for_quota_sync(estimated_tokens)
            if status.warning:
                logger.warning(status.warning)
        else:
            # Fallback to simple interval-based limiting
            elapsed = time.time() - self.last_request_time
            if elapsed < self.min_request_interval:
                time.sleep(self.min_request_interval - elapsed)
        
        self.last_request_time = time.time()
        self.request_count += 1
    
    def _record_api_call(self, tokens_used: int):
        """Record a completed API call for rate limiting."""
        if self.rate_limiter and self.provider == LLMProvider.GEMINI:
            self.rate_limiter.consume(tokens_used)
    
    def _calculate_cost(self, source_text: str, translated_text: str) -> float:
        """Calculate translation cost."""
        input_tokens = int(len(source_text) * 1.5)
        output_tokens = int(len(translated_text) * 0.3)
        
        # Gemini Flash is much cheaper
        if self.provider == LLMProvider.GEMINI:
            # Gemini 2.0 Flash: ~$0.075/1M input, ~$0.30/1M output
            cost = (input_tokens / 1000000) * 0.075 + (output_tokens / 1000000) * 0.30
        else:
            cost = (
                (input_tokens / 1000) * settings.input_token_cost +
                (output_tokens / 1000) * settings.output_token_cost
            )
        
        return cost
    
    def estimate_cost(self, text: str) -> Dict[str, float]:
        """Estimate translation cost for given text."""
        char_count = len(text)
        estimated_tokens = int(char_count * 1.5)
        
        if self.provider == LLMProvider.GEMINI:
            input_cost = (estimated_tokens / 1000000) * 0.075
            output_cost = (estimated_tokens / 1000000) * 0.30
        else:
            input_cost = (estimated_tokens / 1000) * settings.input_token_cost
            output_cost = (estimated_tokens / 1000) * settings.output_token_cost
        
        return {
            "characters": char_count,
            "estimated_tokens": estimated_tokens,
            "input_cost": round(input_cost, 6),
            "output_cost": round(output_cost, 6),
            "total_cost": round(input_cost + output_cost, 6),
            "provider": self.provider.value,
        }
