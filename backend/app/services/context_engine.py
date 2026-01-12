"""Context engine - builds translation context with glossary and style injection."""
from typing import List, Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class TranslationContext:
    """Context for translation."""
    system_prompt: str
    user_prompt: str
    glossary_section: str
    style_instructions: str


class ContextEngine:
    """Builds rich context for translation requests."""
    
    def __init__(self, model: str = "gpt-4"):
        self.model = model
    
    def build_context(
        self,
        source_text: str,
        block_type: str,
        glossary: List[Dict[str, Any]],
        style_guide: Optional[Dict[str, Any]] = None,
        chapter_title: Optional[str] = None,
        chapter_summary: Optional[str] = None,
        recent_translations: Optional[List[Dict[str, str]]] = None,
    ) -> TranslationContext:
        """
        Build translation context with all necessary information.
        
        Args:
            source_text: The text to translate
            block_type: Type of content (paragraph, heading, etc.)
            glossary: List of glossary terms
            style_guide: Style preferences
            chapter_title: Current chapter title
            chapter_summary: Summary of chapter context
            recent_translations: Recent source-target pairs for consistency
        
        Returns:
            TranslationContext with system and user prompts
        """
        # Build system prompt
        system_prompt = self._build_system_prompt(style_guide, block_type)
        
        # Build glossary section
        glossary_section = self._build_glossary_section(glossary)
        
        # Build style instructions
        style_instructions = self._build_style_instructions(style_guide)
        
        # Build user prompt
        user_prompt = self._build_user_prompt(
            source_text,
            block_type,
            glossary_section,
            chapter_title,
            chapter_summary,
            recent_translations
        )
        
        return TranslationContext(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            glossary_section=glossary_section,
            style_instructions=style_instructions
        )
    
    def _build_system_prompt(
        self,
        style_guide: Optional[Dict[str, Any]],
        block_type: str
    ) -> str:
        """Build the system prompt for translation."""
        tone = "formal"
        if style_guide:
            tone = style_guide.get("tone", "formal")
        
        tone_descriptions = {
            "formal": "Use formal, professional language suitable for published books.",
            "casual": "Use casual, conversational language while maintaining clarity.",
            "academic": "Use academic language with precise terminology and formal structure.",
            "fiction": "Use literary language that flows naturally and engages readers.",
            "technical": "Use clear, precise technical language with proper terminology.",
        }
        
        tone_instruction = tone_descriptions.get(tone, tone_descriptions["formal"])
        
        system_prompt = f"""You are an expert translator specializing in Chinese to English translation of books and literature.

Your task is to translate the given Chinese text into natural, fluent English while:
1. Preserving the original meaning and nuance
2. Maintaining the author's style and voice
3. Ensuring consistency with provided terminology
4. Following the specified style guide

{tone_instruction}

Important guidelines:
- Translate names and terms according to the provided glossary
- Keep proper nouns consistent throughout
- Preserve paragraph structure and formatting
- Do not add or remove content
- Use appropriate punctuation for English text
- Convert Chinese-specific expressions to natural English equivalents

Output only the translated text, no explanations or notes."""

        # Add block-specific instructions
        if block_type == "heading":
            system_prompt += "\n\nThis is a heading/title. Keep it concise and impactful."
        elif block_type == "list":
            system_prompt += "\n\nThis is a list. Preserve the list format with each item on a separate line."
        elif block_type == "quote":
            system_prompt += "\n\nThis is a quote. Preserve the quotation style."
        
        return system_prompt
    
    def _build_glossary_section(self, glossary: List[Dict[str, Any]]) -> str:
        """Build glossary reference section."""
        if not glossary:
            return ""
        
        lines = ["REQUIRED TERMINOLOGY (you MUST use these translations):"]
        
        # Group by category if available
        categories: Dict[str, List[Dict]] = {}
        for term in glossary:
            cat = term.get("category", "general")
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(term)
        
        for category, terms in categories.items():
            if len(categories) > 1:
                lines.append(f"\n[{category.upper()}]")
            for term in terms:
                source = term["source_term"]
                target = term["target_term"]
                note = term.get("notes", "")
                if note:
                    lines.append(f"  - {source} → {target} ({note})")
                else:
                    lines.append(f"  - {source} → {target}")
        
        return "\n".join(lines)
    
    def _build_style_instructions(
        self,
        style_guide: Optional[Dict[str, Any]]
    ) -> str:
        """Build style-specific instructions."""
        if not style_guide:
            return ""
        
        instructions = []
        
        # Quote style
        quote_style = style_guide.get("quote_style", "double")
        if quote_style == "single":
            instructions.append("Use single quotes ('...') for dialogue and quotations.")
        elif quote_style == "guillemet":
            instructions.append("Use guillemets («...») for dialogue and quotations.")
        else:
            instructions.append('Use double quotes ("...") for dialogue and quotations.')
        
        # Custom preferences
        preferences = style_guide.get("preferences", {})
        if preferences.get("tense"):
            instructions.append(f"Use {preferences['tense']} tense where appropriate.")
        if preferences.get("person"):
            instructions.append(f"Maintain {preferences['person']} person narrative.")
        if preferences.get("avoid"):
            avoid_items = preferences["avoid"]
            if isinstance(avoid_items, list):
                instructions.append(f"Avoid: {', '.join(avoid_items)}")
        
        # Custom instructions
        custom = style_guide.get("custom_instructions")
        if custom:
            instructions.append(f"Additional instructions: {custom}")
        
        return "\n".join(instructions)
    
    def _build_user_prompt(
        self,
        source_text: str,
        block_type: str,
        glossary_section: str,
        chapter_title: Optional[str],
        chapter_summary: Optional[str],
        recent_translations: Optional[List[Dict[str, str]]]
    ) -> str:
        """Build the user prompt with context."""
        parts = []
        
        # Add chapter context
        if chapter_title:
            parts.append(f"[Current chapter: {chapter_title}]")
        
        if chapter_summary:
            parts.append(f"[Chapter context: {chapter_summary}]")
        
        # Add recent translations for consistency
        if recent_translations:
            parts.append("\n[Recent context for reference:]")
            for item in recent_translations[-3:]:  # Last 3 blocks
                parts.append(f"Source: {item['source'][:100]}...")
                parts.append(f"Translation: {item['target'][:100]}...")
        
        # Add glossary
        if glossary_section:
            parts.append(f"\n{glossary_section}")
        
        # Add source text
        parts.append(f"\n[Translate the following {block_type}:]")
        parts.append(source_text)
        
        return "\n".join(parts)
    
    def generate_chapter_summary(self, chapter_content: str) -> str:
        """
        Generate a brief summary of chapter content for context.
        
        This can be called via LLM or use simple extraction.
        """
        # For MVP, use simple extraction (first paragraph + key names)
        lines = chapter_content.split("\n")
        first_paragraph = ""
        
        for line in lines:
            if line.strip() and not line.startswith("#"):
                first_paragraph = line.strip()[:200]
                break
        
        return f"Chapter begins with: {first_paragraph}..."
