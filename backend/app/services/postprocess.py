"""Post-processor module - applies fixes and normalization to translations."""
import re
from typing import List, Dict, Any, Optional


class PostProcessor:
    """Post-processing for translated text."""
    
    def __init__(self):
        # Punctuation mapping (Chinese to English)
        self.punctuation_map = {
            "。": ".",
            "，": ",",
            "！": "!",
            "？": "?",
            "：": ":",
            "；": ";",
            "（": "(",
            "）": ")",
            "【": "[",
            "】": "]",
            "《": '"',
            "》": '"',
            "「": '"',
            "」": '"',
            "『": "'",
            "』": "'",
            """: '"',
            """: '"',
            "'": "'",
            "'": "'",
            "、": ",",
            "——": "—",
            "……": "...",
        }
    
    def process(
        self,
        text: str,
        glossary: List[Dict[str, Any]] = None,
        quote_style: str = "double"
    ) -> str:
        """
        Apply all post-processing to translated text.
        
        Args:
            text: Translated text
            glossary: Glossary terms for verification
            quote_style: Quote style preference
        
        Returns:
            Processed text
        """
        if not text:
            return text
        
        # Apply processing steps
        text = self.normalize_punctuation(text)
        text = self.fix_quotes(text, quote_style)
        text = self.fix_spacing(text)
        
        if glossary:
            text = self.apply_glossary_fixes(text, glossary)
        
        text = self.fix_common_issues(text)
        
        return text.strip()
    
    def normalize_punctuation(self, text: str) -> str:
        """Convert Chinese punctuation to English equivalents."""
        for cn, en in self.punctuation_map.items():
            text = text.replace(cn, en)
        return text
    
    def fix_quotes(self, text: str, style: str = "double") -> str:
        """Normalize quotation marks to specified style."""
        # First, normalize all quotes to a common format
        text = re.sub(r'[""「」]', '"', text)
        text = re.sub(r"[''『』]", "'", text)
        
        if style == "single":
            # Convert double quotes to single
            text = text.replace('"', "'")
        elif style == "guillemet":
            # Convert to guillemets (for French-style)
            def replace_double_quotes(match):
                content = match.group(1)
                return f"«{content}»"
            text = re.sub(r'"([^"]*)"', replace_double_quotes, text)
        
        # Ensure proper quote pairing
        text = self._balance_quotes(text)
        
        return text
    
    def _balance_quotes(self, text: str) -> str:
        """Ensure quotes are properly balanced."""
        # Count quotes
        double_count = text.count('"')
        
        # If odd number, try to fix
        if double_count % 2 != 0:
            # Check if missing opening or closing
            lines = text.split("\n")
            for i, line in enumerate(lines):
                line_count = line.count('"')
                if line_count % 2 != 0:
                    # Add missing quote at the end of line
                    lines[i] = line + '"'
                    break
            text = "\n".join(lines)
        
        return text
    
    def fix_spacing(self, text: str) -> str:
        """Fix spacing issues common in Chinese-English translation."""
        # Remove extra spaces
        text = re.sub(r" +", " ", text)
        
        # No space before punctuation
        text = re.sub(r" ([,.!?;:])", r"\1", text)
        
        # Space after punctuation (except before closing quotes/brackets)
        text = re.sub(r"([,.!?;:])([A-Za-z])", r"\1 \2", text)
        
        # Handle Chinese-English mixed spacing
        # Add space between Chinese and English characters
        text = re.sub(r"([\u4e00-\u9fff])([A-Za-z])", r"\1 \2", text)
        text = re.sub(r"([A-Za-z])([\u4e00-\u9fff])", r"\1 \2", text)
        
        return text
    
    def apply_glossary_fixes(
        self,
        text: str,
        glossary: List[Dict[str, Any]]
    ) -> str:
        """
        Ensure glossary terms are used correctly.
        
        This catches cases where the LLM didn't follow the glossary.
        """
        for term in glossary:
            source = term["source_term"]
            target = term["target_term"]
            case_sensitive = term.get("case_sensitive", False)
            is_regex = term.get("is_regex", False)
            
            # If source term still appears in text, it wasn't translated
            if source in text:
                text = text.replace(source, target)
            
            # Check for common mistranslations
            # (This is a simplified version - could be enhanced with fuzzy matching)
            if not is_regex:
                # Simple case: replace any remaining instances
                flags = 0 if case_sensitive else re.IGNORECASE
                pattern = re.escape(source)
                text = re.sub(pattern, target, text, flags=flags)
        
        return text
    
    def fix_common_issues(self, text: str) -> str:
        """Fix common translation issues."""
        # Remove repeated punctuation
        text = re.sub(r"([.!?]){2,}", r"\1", text)
        
        # Fix ellipsis
        text = re.sub(r"\.{2,}", "...", text)
        
        # Remove leading/trailing whitespace from lines
        lines = [line.strip() for line in text.split("\n")]
        text = "\n".join(lines)
        
        # Remove empty lines at start/end
        text = text.strip()
        
        # Capitalize first letter of sentences
        text = self._capitalize_sentences(text)
        
        return text
    
    def _capitalize_sentences(self, text: str) -> str:
        """Ensure sentences start with capital letters."""
        # Split by sentence endings
        pattern = r"([.!?]\s+)"
        parts = re.split(pattern, text)
        
        result = []
        for i, part in enumerate(parts):
            if i == 0:
                # First part - capitalize first letter
                if part:
                    part = part[0].upper() + part[1:]
            elif re.match(r"[.!?]\s+", parts[i-1] if i > 0 else ""):
                # After sentence ending - capitalize
                if part:
                    part = part[0].upper() + part[1:]
            result.append(part)
        
        return "".join(result)
    
    def detect_untranslated(self, text: str, threshold: float = 0.1) -> bool:
        """
        Check if text contains significant untranslated Chinese content.
        
        Args:
            text: Text to check
            threshold: Maximum allowed ratio of Chinese characters
        
        Returns:
            True if too much Chinese remains
        """
        if not text:
            return False
        
        chinese_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
        total_chars = len(text)
        
        if total_chars == 0:
            return False
        
        ratio = chinese_chars / total_chars
        return ratio > threshold


class UnitConverter:
    """Convert units from Chinese context to international standards."""
    
    def __init__(self):
        self.conversions = {
            # Length
            "米": ("meters", 1),
            "厘米": ("cm", 1),
            "公里": ("km", 1),
            "里": ("li (approx. 500m)", 1),
            
            # Weight
            "公斤": ("kg", 1),
            "斤": ("jin (approx. 500g)", 1),
            
            # Currency (keep original with note)
            "元": ("yuan", 1),
            "块": ("yuan", 1),
            
            # Time
            "点": ("o'clock", 1),
        }
    
    def convert_units(self, text: str, convert: bool = False) -> str:
        """
        Handle unit mentions in text.
        
        Args:
            text: Text with potential units
            convert: If True, convert to international; if False, keep with parenthetical
        
        Returns:
            Text with handled units
        """
        # This is a simplified implementation
        # A full version would parse numbers + units and convert
        for cn_unit, (en_unit, _) in self.conversions.items():
            if cn_unit in text:
                text = text.replace(cn_unit, f" {en_unit}")
        
        return text
