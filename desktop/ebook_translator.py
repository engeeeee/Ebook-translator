"""
Ebook Translator - Standalone Desktop Application
A GUI application for translating Chinese ebooks to English using Gemini AI.
"""
import os
import sys
import json
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
import re

# Conditionally import for packaging
HAS_PDF = False

try:
    import google.generativeai as genai
    from bs4 import BeautifulSoup
    import ebooklib
    from ebooklib import epub
except ImportError as e:
    print(f"Missing dependency: {e}")
    print("Please install: pip install google-generativeai beautifulsoup4 ebooklib lxml")
    sys.exit(1)

try:
    import fitz  # PyMuPDF for PDF
    HAS_PDF = True
except ImportError:
    HAS_PDF = False



# ==================== Data Classes ====================

@dataclass
class Block:
    """A translatable text block or image."""
    id: int
    type: str  # paragraph, heading, list, quote, code, image
    source_text: str
    translated_text: str = ""
    skip: bool = False
    # Format preservation
    original_html: str = ""  # Original HTML for format preservation
    tag_name: str = ""  # Original HTML tag name
    css_classes: str = ""  # Original CSS classes
    # Page tracking
    page_number: int = 0  # Page number (0 = not set)
    # Image support
    image_data: Optional[bytes] = None  # Image binary data
    image_filename: str = ""  # Image filename in EPUB
    image_alt: str = ""  # Image alt text


@dataclass
class Chapter:
    """A chapter containing blocks."""
    id: int
    title: str
    blocks: List[Block]
    file_name: str = ""  # Original filename in EPUB


@dataclass
class Book:
    """Parsed book structure."""
    title: str
    author: str
    chapters: List[Chapter]
    images: Optional[Dict[str, bytes]] = None  # filename -> image data
    original_css: str = ""  # Original CSS styles


# ==================== Parser ====================

class BookParser:
    """Parse various ebook formats."""
    
    def __init__(self):
        pass
    
    def parse(self, file_path: str) -> Book:
        """Parse ebook file."""
        ext = Path(file_path).suffix.lower()
        
        if ext == '.epub':
            return self._parse_epub(file_path)
        elif ext == '.pdf':
            return self._parse_pdf(file_path)
        elif ext == '.txt':
            return self._parse_txt(file_path)
        elif ext == '.md':
            return self._parse_md(file_path)
        elif ext in ['.html', '.htm']:
            return self._parse_html(file_path)
        else:
            raise ValueError(f"Unsupported format: {ext}")
    
    def _parse_epub(self, file_path: str) -> Book:
        """Parse EPUB file with images and CSS preservation."""
        epub_book = epub.read_epub(file_path)
        
        title = self._get_meta(epub_book, "title") or "Untitled"
        author = self._get_meta(epub_book, "creator") or "Unknown"
        
        # Extract all images
        images: Dict[str, bytes] = {}
        for item in epub_book.get_items():
            if item.get_type() == ebooklib.ITEM_IMAGE:
                img_name = item.get_name()
                # Normalize path - just use filename
                img_filename = Path(img_name).name
                images[img_filename] = item.get_content()
                # Also store with full path
                images[img_name] = item.get_content()
        
        # Extract CSS
        original_css = ""
        for item in epub_book.get_items():
            if item.get_type() == ebooklib.ITEM_STYLE:
                original_css += item.get_content().decode("utf-8", errors="ignore") + "\n"
        
        chapters = []
        chapter_id = 0
        
        for item in epub_book.get_items():
            if item.get_type() == ebooklib.ITEM_DOCUMENT:
                content = item.get_content().decode("utf-8", errors="ignore")
                soup = BeautifulSoup(content, "lxml")
                
                # Get chapter title
                heading = soup.find(["h1", "h2", "h3"])
                ch_title = heading.get_text(strip=True) if heading else item.get_name()
                
                # Extract text - try body first, then whole document
                body = soup.find("body")
                if not body:
                    body = soup
                
                blocks = self._extract_blocks(body, chapter_id * 1000, images=images)
                
                # Fallback: if no blocks found, try to get all text
                if not blocks:
                    all_text = body.get_text(separator='\n\n', strip=True)
                    if all_text:
                        paragraphs = [p.strip() for p in all_text.split('\n\n') if p.strip() and len(p.strip()) > 3]
                        for i, para in enumerate(paragraphs):
                            blocks.append(Block(id=chapter_id * 1000 + i, type='paragraph', source_text=para))
                
                if blocks:
                    chapters.append(Chapter(
                        id=chapter_id, 
                        title=ch_title, 
                        blocks=blocks,
                        file_name=item.get_name()
                    ))
                    chapter_id += 1
        
        return Book(
            title=title, 
            author=author, 
            chapters=chapters,
            images=images,
            original_css=original_css
        )
    
    def _get_meta(self, book, key: str) -> Optional[str]:
        try:
            values = book.get_metadata("DC", key)
            return values[0][0] if values else None
        except:
            return None
    
    def _extract_blocks(self, element, start_id: int, page_num: int = 1, images: Dict[str, bytes] = None) -> List[Block]:
        """Extract blocks from HTML element with format preservation.
        
        Args:
            element: BeautifulSoup element to extract from
            start_id: Starting block ID
            page_num: Current page number
            images: Dict of image filename -> data
        """
        blocks = []
        block_id = start_id
        char_count = 0
        virtual_page_size = 2000  # Characters per virtual page
        current_page = page_num
        images = images or {}
        
        # First, find all images and add them as blocks
        for img in element.find_all('img'):
            src = img.get('src', '')
            alt = img.get('alt', '')
            
            # Try to find image data
            img_filename = Path(src).name if src else ''
            img_data = None
            
            if src in images:
                img_data = images[src]
            elif img_filename in images:
                img_data = images[img_filename]
            
            if img_data or src:  # Keep image block even without data (for path reference)
                blocks.append(Block(
                    id=block_id,
                    type='image',
                    source_text=alt or f"[Image: {img_filename}]",
                    skip=True,  # Images don't need translation
                    original_html=str(img),
                    tag_name='img',
                    page_number=current_page,
                    image_data=img_data,
                    image_filename=img_filename or src,
                    image_alt=alt
                ))
                block_id += 1
        
        # Try standard block elements
        block_elements = element.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'blockquote', 'pre', 'div'])
        
        for child in block_elements:
            # Skip if this div contains other block elements (to avoid duplication)
            if child.name == 'div' and child.find(['p', 'h1', 'h2', 'h3', 'h4', 'div']):
                continue
            
            # Check for page break markers
            if self._is_page_break(child):
                current_page += 1
                self._has_real_pages = True
                continue
            
            text = child.get_text(strip=True)
            if not text or len(text) < 3:
                continue
            
            # Get CSS classes
            classes = child.get('class', [])
            if isinstance(classes, list):
                css_classes = ' '.join(classes)
            else:
                css_classes = str(classes)
            
            # Determine block type
            if child.name in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
                block_type = 'heading'
            elif child.name == 'li':
                block_type = 'list'
            elif child.name == 'blockquote':
                block_type = 'quote'
            elif child.name == 'pre':
                block_type = 'code'
            else:
                block_type = 'paragraph'
            
            # Update virtual page if no real page breaks
            if not getattr(self, '_has_real_pages', False):
                char_count += len(text)
                if char_count >= virtual_page_size:
                    current_page += 1
                    char_count = 0
            
            skip = block_type == 'code'
            blocks.append(Block(
                id=block_id, 
                type=block_type, 
                source_text=text, 
                skip=skip,
                original_html=str(child),  # Preserve original HTML
                tag_name=child.name,
                css_classes=css_classes,
                page_number=current_page
            ))
            block_id += 1
        
        return blocks
    
    def _is_page_break(self, element) -> bool:
        """Check if element is a page break marker."""
        if not hasattr(element, 'name'):
            return False
        
        # Check epub:type attribute
        epub_type = element.get('epub:type', '')
        if 'pagebreak' in epub_type.lower():
            return True
        
        # Check role attribute
        role = element.get('role', '')
        if role == 'doc-pagebreak':
            return True
        
        # Check style for page-break
        style = element.get('style', '')
        if 'page-break' in style:
            return True
        
        # Check class names
        classes = element.get('class', [])
        if isinstance(classes, str):
            classes = classes.split()
        for cls in classes:
            if 'pagebreak' in cls.lower() or 'page-break' in cls.lower():
                return True
        
        return False
    
    def _parse_pdf(self, file_path: str) -> Book:
        """Parse PDF file using PyMuPDF with OCR fallback."""
        if not HAS_PDF:
            raise ImportError("PDF support requires pymupdf. Install with: pip install pymupdf")
        
        doc = fitz.open(file_path)
        title = doc.metadata.get("title") or Path(file_path).stem
        author = doc.metadata.get("author") or ""
        
        chapters = []
        all_blocks = []
        block_id = 0
        ocr_used = False
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            
            # Try multiple extraction methods
            text = page.get_text("text")
            
            # If text extraction yields nothing, try blocks method
            if not text.strip():
                blocks_data = page.get_text("blocks")
                if isinstance(blocks_data, list):
                    text = '\n'.join([b[4] if isinstance(b, tuple) and len(b) > 4 and isinstance(b[4], str) else '' for b in blocks_data])
            
            # If still no text, try dict method with better structure
            if not text.strip():
                try:
                    dict_data = page.get_text("dict")
                    text_parts = []
                    for block in dict_data.get("blocks", []):
                        for line in block.get("lines", []):
                            line_text = "".join([span.get("text", "") for span in line.get("spans", [])])
                            if line_text.strip():
                                text_parts.append(line_text.strip())
                    text = '\n'.join(text_parts)
                except:
                    pass
            
            # Last resort: try to extract from raw content
            if not text.strip():
                try:
                    # Get page content as raw text
                    text = page.get_text("rawdict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
                    if isinstance(text, dict):
                        text_parts = []
                        for block in text.get("blocks", []):
                            if block.get("type") == 0:  # Text block
                                for line in block.get("lines", []):
                                    for span in line.get("spans", []):
                                        if span.get("text", "").strip():
                                            text_parts.append(span.get("text", ""))
                        text = ' '.join(text_parts)
                except:
                    text = ""
            
            if not text.strip():
                continue
            
            # Normalize line breaks
            text = re.sub(r'(?<!\n)\n(?!\n)', ' ', text)
            text = re.sub(r'\n{3,}', '\n\n', text)
            
            # Split into paragraphs
            paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
            
            if not paragraphs:
                paragraphs = [p.strip() for p in text.split('\n') if p.strip() and len(p.strip()) > 10]
            
            for para in paragraphs:
                if len(para) < 5:
                    continue
                
                is_heading = len(para) < 100 and (
                    para.isupper() or 
                    re.match(r'^第[一二三四五六七八九十百千\d]+[章节回]', para) or
                    re.match(r'^Chapter\s+\d+', para, re.I) or
                    re.match(r'^CHAPTER\s+', para, re.I)
                )
                
                block_type = 'heading' if is_heading else 'paragraph'
                all_blocks.append(Block(id=block_id, type=block_type, source_text=para))
                block_id += 1
        
        doc.close()
        
        # Group blocks into chapters based on headings
        if all_blocks:
            current_chapter_blocks = []
            current_title = title
            chapter_id = 0
            
            for block in all_blocks:
                if block.type == 'heading' and current_chapter_blocks:
                    # Save previous chapter
                    chapters.append(Chapter(id=chapter_id, title=current_title, blocks=current_chapter_blocks))
                    chapter_id += 1
                    current_chapter_blocks = []
                    current_title = block.source_text
                else:
                    current_chapter_blocks.append(block)
            
            # Add last chapter
            if current_chapter_blocks:
                chapters.append(Chapter(id=chapter_id, title=current_title, blocks=current_chapter_blocks))
        
        if not chapters:
            # No chapters detected, put everything in one
            chapters = [Chapter(id=0, title=title, blocks=all_blocks)]
        
        return Book(title=title, author=author, chapters=chapters)
    
    def _parse_txt(self, file_path: str) -> Book:
        """Parse TXT file."""
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        title = Path(file_path).stem
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
        
        blocks = [Block(id=i, type='paragraph', source_text=p) for i, p in enumerate(paragraphs)]
        chapters = [Chapter(id=0, title=title, blocks=blocks)]
        
        return Book(title=title, author="", chapters=chapters)
    
    def _parse_md(self, file_path: str) -> Book:
        """Parse Markdown file."""
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        title = Path(file_path).stem
        lines = content.split('\n')
        
        blocks = []
        block_id = 0
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            if line.startswith('#'):
                blocks.append(Block(id=block_id, type='heading', source_text=line))
            elif line.startswith('- ') or line.startswith('* '):
                blocks.append(Block(id=block_id, type='list', source_text=line))
            elif line.startswith('> '):
                blocks.append(Block(id=block_id, type='quote', source_text=line))
            elif line.startswith('```'):
                blocks.append(Block(id=block_id, type='code', source_text=line, skip=True))
            else:
                blocks.append(Block(id=block_id, type='paragraph', source_text=line))
            
            block_id += 1
        
        chapters = [Chapter(id=0, title=title, blocks=blocks)]
        return Book(title=title, author="", chapters=chapters)
    
    def _parse_html(self, file_path: str) -> Book:
        """Parse HTML file."""
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        soup = BeautifulSoup(content, "lxml")
        title = soup.title.string if soup.title else Path(file_path).stem
        
        body = soup.find("body") or soup
        blocks = self._extract_blocks(body, 0)
        chapters = [Chapter(id=0, title=title, blocks=blocks)]
        
        return Book(title=title, author="", chapters=chapters)


# ==================== Translator ====================

class GeminiRateLimiter:
    """Rate limiter for Gemini 3 Flash (5 RPM, 20 RPD)."""
    
    def __init__(self, rpm_limit: int = 5, rpd_limit: int = 20):
        self.rpm_limit = rpm_limit
        self.rpd_limit = rpd_limit
        self._minute_requests = []
        self._daily_count = 0
        self._daily_date = None
        import time
        self._time = time
        from datetime import date
        self._date = date
    
    def _cleanup(self):
        """Remove old requests."""
        now = self._time.time()
        self._minute_requests = [t for t in self._minute_requests if now - t < 60]
        
        today = self._date.today()
        if self._daily_date != today:
            self._daily_date = today
            self._daily_count = 0
    
    def wait_and_consume(self) -> str:
        """Wait for quota and consume one request. Returns status message or empty."""
        self._cleanup()
        
        # Check daily limit
        if self._daily_count >= self.rpd_limit:
            raise RuntimeError(f"已达到每日请求限制 ({self.rpd_limit} RPD)。请明天再试。")
        
        # Check minute limit
        if len(self._minute_requests) >= self.rpm_limit:
            oldest = min(self._minute_requests)
            wait_time = 60 - (self._time.time() - oldest) + 0.5
            if wait_time > 0:
                return f"⏳ 速率限制: 等待 {wait_time:.1f}s..."
        
        return ""
    
    def consume(self):
        """Record a request."""
        self._minute_requests.append(self._time.time())
        self._daily_count += 1
    
    def get_status(self) -> str:
        """Get current status."""
        self._cleanup()
        rpm_used = len(self._minute_requests)
        return f"请求: {rpm_used}/{self.rpm_limit} RPM, {self._daily_count}/{self.rpd_limit} 今日"


class GeminiTranslator:
    """Translate text using Gemini API with rate limiting."""
    
    def __init__(self, api_key: str, model: str = "gemini-3-flash-preview",
                 source_lang: str = "English", target_lang: str = "Chinese"):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(model)
        self.glossary: Dict[str, str] = {}
        self.style = "formal"
        self.source_lang = source_lang
        self.target_lang = target_lang
        self.rate_limiter = GeminiRateLimiter()
        self._log_callback = None
    
    def set_log_callback(self, callback):
        """Set callback for logging rate limit status."""
        self._log_callback = callback
    
    def set_glossary(self, glossary: Dict[str, str]):
        """Set glossary terms."""
        self.glossary = glossary
    
    def set_style(self, style: str):
        """Set translation style."""
        self.style = style
    
    def translate(self, text: str, block_type: str = "paragraph") -> str:
        """Translate a block of text with rate limiting."""
        import time
        
        if not text.strip():
            return ""
        
        # Rate limiting
        wait_msg = self.rate_limiter.wait_and_consume()
        if wait_msg:
            if self._log_callback:
                self._log_callback(wait_msg)
            # Parse wait time and sleep
            import re
            match = re.search(r'(\d+\.?\d*)', wait_msg)
            if match:
                time.sleep(float(match.group(1)))
        
        prompt = self._build_prompt(text, block_type)
        
        try:
            response = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.3,
                    max_output_tokens=8000,
                )
            )
            self.rate_limiter.consume()
            return response.text.strip()
        except Exception as e:
            raise RuntimeError(f"Translation failed: {str(e)}")
    
    def translate_batch(self, blocks: List[Dict[str, str]]) -> List[str]:
        """Translate multiple blocks in a single API request.
        
        Args:
            blocks: List of dicts with 'text' and 'type' keys
            
        Returns:
            List of translated texts in same order
        """
        import time
        
        if not blocks:
            return []
        
        # Rate limiting
        wait_msg = self.rate_limiter.wait_and_consume()
        if wait_msg:
            if self._log_callback:
                self._log_callback(wait_msg)
            import re
            match = re.search(r'(\d+\.?\d*)', wait_msg)
            if match:
                time.sleep(float(match.group(1)))
        
        # Build batch prompt with numbered sections
        prompt = self._build_batch_prompt(blocks)
        
        try:
            response = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.3,
                    max_output_tokens=16000,  # Larger for batch output
                )
            )
            self.rate_limiter.consume()
            
            # Parse response to extract individual translations
            result_text = response.text.strip()
            translations = self._parse_batch_response(result_text, len(blocks))
            return translations
            
        except Exception as e:
            raise RuntimeError(f"Batch translation failed: {str(e)}")
    
    def _build_batch_prompt(self, blocks: List[Dict[str, str]]) -> str:
        """Build prompt for batch translation."""
        style_desc = {
            "formal": "formal and professional",
            "casual": "casual and conversational",
            "academic": "academic and scholarly",
            "fiction": "literary and engaging",
        }.get(self.style, "formal and professional")
        
        prompt = f"""You are an expert {self.source_lang} to {self.target_lang} translator. Translate ALL the following numbered text blocks into natural, fluent {self.target_lang}.

Style: {style_desc}

CRITICAL INSTRUCTIONS:
- Translate EACH numbered block separately
- Output format: Use "<<<N>>>" markers where N is the block number (1, 2, 3...)
- Preserve meaning and tone
- Keep proper nouns consistent
- Output ONLY translations with markers, no explanations

"""
        
        if self.glossary:
            prompt += "Required terminology:\n"
            for src, tgt in self.glossary.items():
                prompt += f"  {src} → {tgt}\n"
            prompt += "\n"
        
        prompt += "TEXT BLOCKS TO TRANSLATE:\n\n"
        
        for i, block in enumerate(blocks, 1):
            prompt += f"[Block {i}] ({block.get('type', 'paragraph')}):\n{block['text']}\n\n"
        
        prompt += "\nOUTPUT FORMAT EXAMPLE:\n<<<1>>>\n[translation of block 1]\n<<<2>>>\n[translation of block 2]\n..."
        
        return prompt
    
    def _parse_batch_response(self, response: str, expected_count: int) -> List[str]:
        """Parse batch response to extract individual translations."""
        import re
        
        translations = []
        
        # Try to parse numbered markers
        for i in range(1, expected_count + 1):
            # Pattern: <<<N>>> followed by content until next marker or end
            pattern = f'<<<{i}>>>(.*?)(?=<<<\\d+>>>|$)'
            match = re.search(pattern, response, re.DOTALL)
            if match:
                translations.append(match.group(1).strip())
            else:
                # Fallback: try to find [Block N] or similar markers
                pattern2 = f'\\[Block {i}\\][:\\s]*(.*?)(?=\\[Block \\d+\\]|$)'
                match2 = re.search(pattern2, response, re.DOTALL | re.IGNORECASE)
                if match2:
                    translations.append(match2.group(1).strip())
                else:
                    translations.append("")  # Empty if not found
        
        # If parsing failed completely, split by double newlines
        if all(t == "" for t in translations) and response:
            parts = [p.strip() for p in response.split("\n\n") if p.strip()]
            translations = parts[:expected_count]
            # Pad if needed
            while len(translations) < expected_count:
                translations.append("")
        
        return translations
    
    def _build_prompt(self, text: str, block_type: str) -> str:
        """Build translation prompt."""
        style_desc = {
            "formal": "formal and professional",
            "casual": "casual and conversational",
            "academic": "academic and scholarly",
            "fiction": "literary and engaging",
        }.get(self.style, "formal and professional")
        
        prompt = f"""You are an expert {self.source_lang} to {self.target_lang} translator. Translate the following text into natural, fluent {self.target_lang}.

Style: {style_desc}
Block type: {block_type}

Guidelines:
- Preserve the original meaning and tone
- Use natural {self.target_lang} expressions
- Keep proper nouns consistent
- Output ONLY the translated text, no explanations

"""
        
        if self.glossary:
            prompt += "Required terminology:\n"
            for src, tgt in self.glossary.items():
                prompt += f"  {src} → {tgt}\n"
            prompt += "\n"
        
        prompt += f"Text to translate:\n{text}"
        
        return prompt


# ==================== Exporter ====================

class BookExporter:
    """Export translated book with format preservation, TOC, and images."""
    
    def export_html(self, book: Book, output_path: str):
        """Export as HTML with TOC, images, and page markers."""
        import base64
        
        # Build TOC entries
        toc_entries = []
        for i, chapter in enumerate(book.chapters):
            toc_entries.append(f'<li><a href="#chapter-{i}">{self._escape(chapter.title)}</a></li>')
        
        toc_html = ""
        if len(toc_entries) > 1:
            toc_html = f'''
    <nav class="toc">
        <h2>目录 / Table of Contents</h2>
        <ul>
            {"".join(toc_entries)}
        </ul>
    </nav>
'''
        
        html = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{self._escape(book.title)}</title>
    <style>
        :root {{
            --primary-color: #2c3e50;
            --accent-color: #3498db;
            --bg-color: #fafafa;
            --text-color: #333;
        }}
        body {{
            font-family: 'Palatino Linotype', 'Book Antiqua', Palatino, Georgia, serif;
            max-width: 750px;
            margin: 0 auto;
            padding: 40px 20px;
            line-height: 1.9;
            color: var(--text-color);
            background: var(--bg-color);
        }}
        .book-title {{
            text-align: center;
            font-size: 2.2em;
            color: var(--primary-color);
            margin-bottom: 0.3em;
            border-bottom: 3px double var(--accent-color);
            padding-bottom: 0.5em;
        }}
        .book-author {{
            text-align: center;
            font-style: italic;
            color: #666;
            margin-bottom: 2em;
        }}
        .toc {{
            background: #f5f5f5;
            padding: 1.5em 2em;
            margin: 2em 0;
            border-radius: 8px;
            border-left: 4px solid var(--accent-color);
        }}
        .toc h2 {{
            margin-top: 0;
            font-size: 1.3em;
            color: var(--primary-color);
        }}
        .toc ul {{
            list-style: none;
            padding-left: 0;
        }}
        .toc li {{
            margin: 0.5em 0;
        }}
        .toc a {{
            color: var(--accent-color);
            text-decoration: none;
        }}
        .toc a:hover {{
            text-decoration: underline;
        }}
        .chapter-title {{
            font-size: 1.6em;
            color: var(--primary-color);
            border-bottom: 1px solid #ddd;
            padding-bottom: 0.3em;
            margin-top: 3em;
            margin-bottom: 1.5em;
        }}
        h1, h2, h3, h4, h5, h6 {{
            color: var(--primary-color);
            margin-top: 1.5em;
            margin-bottom: 0.8em;
        }}
        h3 {{ font-size: 1.3em; }}
        h4 {{ font-size: 1.1em; }}
        p {{
            text-indent: 2em;
            margin: 1em 0;
            text-align: justify;
        }}
        p:first-of-type {{ text-indent: 0; }}
        blockquote {{
            margin: 1.5em 2em;
            padding: 0.5em 1em;
            font-style: italic;
            border-left: 4px solid var(--accent-color);
            background: #f5f5f5;
            color: #555;
        }}
        ul, ol {{
            margin: 1em 0;
            padding-left: 2em;
        }}
        li {{
            margin: 0.5em 0;
        }}
        pre, code {{
            font-family: 'Consolas', 'Monaco', monospace;
            background: #f0f0f0;
            padding: 0.2em 0.4em;
            border-radius: 3px;
        }}
        pre {{
            padding: 1em;
            overflow-x: auto;
            white-space: pre-wrap;
        }}
        .page-marker {{
            display: block;
            text-align: center;
            color: #999;
            font-size: 0.8em;
            margin: 2em 0 1em;
            padding: 0.5em;
            border-top: 1px dashed #ccc;
        }}
        .book-image {{
            display: block;
            max-width: 100%;
            height: auto;
            margin: 1.5em auto;
            border-radius: 4px;
        }}
        .image-caption {{
            text-align: center;
            font-style: italic;
            color: #666;
            font-size: 0.9em;
            margin-top: -1em;
            margin-bottom: 1.5em;
        }}
        em, i {{ font-style: italic; }}
        strong, b {{ font-weight: bold; }}
        a {{ color: var(--accent-color); }}
        @media print {{
            .page-marker {{ page-break-before: always; }}
            .toc {{ page-break-after: always; }}
        }}
    </style>
</head>
<body>
    <h1 class="book-title">{self._escape(book.title)}</h1>
    <p class="book-author">by {self._escape(book.author or 'Unknown Author')}</p>
{toc_html}
'''
        
        last_page = 0
        for i, chapter in enumerate(book.chapters):
            html += f'\n    <h2 class="chapter-title" id="chapter-{i}">{self._escape(chapter.title)}</h2>\n'
            
            for block in chapter.blocks:
                # Add page marker when page changes
                if block.page_number > 0 and block.page_number != last_page:
                    html += f'    <div class="page-marker" id="page-{block.page_number}">— Page {block.page_number} —</div>\n'
                    last_page = block.page_number
                
                html += self._block_to_html(block, book.images)
        
        html += "</body>\n</html>"
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)
    
    def _block_to_html(self, block: Block, images: Dict[str, bytes] = None) -> str:
        """Convert block to HTML with format preservation and image support."""
        import base64
        
        # Handle image blocks
        if block.type == 'image':
            img_data = block.image_data
            if not img_data and images and block.image_filename:
                img_data = images.get(block.image_filename)
            
            if img_data:
                # Detect image type
                if img_data[:8] == b'\x89PNG\r\n\x1a\n':
                    mime = 'image/png'
                elif img_data[:2] == b'\xff\xd8':
                    mime = 'image/jpeg'
                elif img_data[:6] in (b'GIF87a', b'GIF89a'):
                    mime = 'image/gif'
                else:
                    mime = 'image/png'  # Default
                
                b64 = base64.b64encode(img_data).decode('utf-8')
                html = f'    <img class="book-image" src="data:{mime};base64,{b64}" alt="{self._escape(block.image_alt)}">\n'
                if block.image_alt:
                    html += f'    <p class="image-caption">{self._escape(block.image_alt)}</p>\n'
                return html
            else:
                # Image data not available, show placeholder
                return f'    <p class="image-caption">[Image: {self._escape(block.image_filename or "unavailable")}]</p>\n'
        
        text = block.translated_text or block.source_text
        css_class = f' class="{block.css_classes}"' if block.css_classes else ''
        
        # Use appropriate tag based on block type
        if block.tag_name in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
            return f'    <{block.tag_name}{css_class}>{self._escape(text)}</{block.tag_name}>\n'
        elif block.type == 'heading':
            tag = block.tag_name if block.tag_name in ['h1', 'h2', 'h3', 'h4'] else 'h3'
            return f'    <{tag}{css_class}>{self._escape(text)}</{tag}>\n'
        elif block.type == 'quote' or block.tag_name == 'blockquote':
            return f'    <blockquote{css_class}>{self._escape(text)}</blockquote>\n'
        elif block.type == 'list' or block.tag_name == 'li':
            return f'    <p{css_class}>• {self._escape(text)}</p>\n'
        elif block.type == 'code' or block.tag_name == 'pre':
            return f'    <pre{css_class}><code>{self._escape(text)}</code></pre>\n'
        else:
            return f'    <p{css_class}>{self._escape(text)}</p>\n'
    
    def _escape(self, text: str) -> str:
        """Escape HTML entities."""
        if not text:
            return ""
        return (text
            .replace('&', '&amp;')
            .replace('<', '&lt;')
            .replace('>', '&gt;')
            .replace('"', '&quot;'))
    
    def export_epub(self, book: Book, output_path: str):
        """Export as EPUB with images and improved formatting."""
        epub_book = epub.EpubBook()
        epub_book.set_identifier(f"ebook-translator-{book.title}")
        epub_book.set_title(book.title)
        epub_book.set_language("en")
        if book.author:
            epub_book.add_author(book.author)
        
        # Add images to EPUB
        image_items = {}
        if book.images:
            for img_name, img_data in book.images.items():
                # Skip duplicate paths (we stored both full path and filename)
                if '/' in img_name:
                    continue
                
                # Detect media type
                if img_data[:8] == b'\x89PNG\r\n\x1a\n':
                    media_type = 'image/png'
                elif img_data[:2] == b'\xff\xd8':
                    media_type = 'image/jpeg'
                elif img_data[:6] in (b'GIF87a', b'GIF89a'):
                    media_type = 'image/gif'
                else:
                    media_type = 'image/png'
                
                img_item = epub.EpubItem(
                    uid=f"img_{img_name}",
                    file_name=f"images/{img_name}",
                    media_type=media_type,
                    content=img_data
                )
                epub_book.add_item(img_item)
                image_items[img_name] = f"images/{img_name}"
        
        # Add CSS for better EPUB styling with image support
        css_content = '''
        body { 
            font-family: Georgia, serif; 
            line-height: 1.8;
            margin: 1em;
        }
        h1, h2, h3 { 
            color: #2c3e50;
            margin-top: 1.5em;
        }
        h1 { font-size: 1.8em; text-align: center; }
        h2 { font-size: 1.4em; border-bottom: 1px solid #ccc; padding-bottom: 0.3em; }
        h3 { font-size: 1.2em; }
        p { 
            text-indent: 2em; 
            margin: 0.8em 0;
            text-align: justify;
        }
        blockquote {
            margin: 1em 2em;
            padding-left: 1em;
            border-left: 3px solid #3498db;
            font-style: italic;
        }
        .page-marker {
            text-align: center;
            color: #999;
            font-size: 0.8em;
            margin: 1.5em 0;
            border-top: 1px dashed #ccc;
            padding-top: 0.5em;
        }
        .book-image {
            display: block;
            max-width: 100%;
            height: auto;
            margin: 1em auto;
        }
        .image-caption {
            text-align: center;
            font-style: italic;
            color: #666;
            font-size: 0.9em;
            margin-top: 0.5em;
        }
        '''
        css = epub.EpubItem(uid="style", file_name="style.css", media_type="text/css", content=css_content)
        epub_book.add_item(css)
        
        chapters = []
        last_page = 0
        
        for ch in book.chapters:
            content = f'<h1>{self._escape(ch.title)}</h1>\n'
            
            for block in ch.blocks:
                # Add page marker
                if block.page_number > 0 and block.page_number != last_page:
                    content += f'<div class="page-marker" id="page-{block.page_number}">— Page {block.page_number} —</div>\n'
                    last_page = block.page_number
                
                # Handle image blocks
                if block.type == 'image':
                    img_path = image_items.get(block.image_filename, '')
                    if img_path:
                        content += f'<img class="book-image" src="{img_path}" alt="{self._escape(block.image_alt)}"/>\n'
                        if block.image_alt:
                            content += f'<p class="image-caption">{self._escape(block.image_alt)}</p>\n'
                    continue
                
                text = block.translated_text or block.source_text
                css_class = f' class="{block.css_classes}"' if block.css_classes else ''
                
                # Use appropriate tag based on block type
                if block.type == 'heading':
                    tag = block.tag_name if block.tag_name in ['h1', 'h2', 'h3', 'h4'] else 'h3'
                    content += f'<{tag}{css_class}>{self._escape(text)}</{tag}>\n'
                elif block.type == 'quote':
                    content += f'<blockquote{css_class}>{self._escape(text)}</blockquote>\n'
                elif block.type == 'code':
                    content += f'<pre{css_class}><code>{self._escape(text)}</code></pre>\n'
                else:
                    content += f'<p{css_class}>{self._escape(text)}</p>\n'
            
            epub_ch = epub.EpubHtml(title=ch.title, file_name=f"ch_{ch.id}.xhtml")
            epub_ch.set_content(f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
    <title>{self._escape(ch.title)}</title>
    <link rel="stylesheet" type="text/css" href="style.css"/>
</head>
<body>{content}</body>
</html>''')
            epub_ch.add_item(css)
            epub_book.add_item(epub_ch)
            chapters.append(epub_ch)
        
        epub_book.toc = chapters
        epub_book.spine = ['nav'] + chapters
        epub_book.add_item(epub.EpubNcx())
        epub_book.add_item(epub.EpubNav())
        
        epub.write_epub(output_path, epub_book)


# ==================== GUI Application ====================

class EbookTranslatorApp:
    """Main GUI application."""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("📚 Ebook Translator - Chinese to English")
        self.root.geometry("900x700")
        self.root.configure(bg='#1e1e2e')
        
        # State
        self.book: Optional[Book] = None
        self.translator: Optional[GeminiTranslator] = None
        self.is_translating = False
        self.glossary: Dict[str, str] = {}
        
        # Config file
        self.config_path = Path.home() / ".ebook_translator_config.json"
        self.load_config()
        
        self._setup_styles()
        self._create_widgets()
    
    def _setup_styles(self):
        """Setup ttk styles."""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Dark theme colors
        style.configure('.', background='#1e1e2e', foreground='#cdd6f4')
        style.configure('TFrame', background='#1e1e2e')
        style.configure('TLabel', background='#1e1e2e', foreground='#cdd6f4', font=('Segoe UI', 10))
        style.configure('TButton', font=('Segoe UI', 10))
        style.configure('TEntry', font=('Segoe UI', 10))
        style.configure('Header.TLabel', font=('Segoe UI', 14, 'bold'), foreground='#89b4fa')
    
    def _create_widgets(self):
        """Create GUI widgets."""
        # Main container
        main_frame = ttk.Frame(self.root, padding=20)
        main_frame.pack(fill='both', expand=True)
        
        # Header
        header = ttk.Label(main_frame, text="📚 Ebook Translator", style='Header.TLabel')
        header.pack(pady=(0, 20))
        
        # API Key frame
        api_frame = ttk.Frame(main_frame)
        api_frame.pack(fill='x', pady=5)
        
        ttk.Label(api_frame, text="Gemini API Key:").pack(side='left')
        self.api_key_var = tk.StringVar(value=self.saved_api_key)
        self.api_entry = ttk.Entry(api_frame, textvariable=self.api_key_var, width=50, show='*')
        self.api_entry.pack(side='left', padx=10)
        
        ttk.Button(api_frame, text="Save", command=self.save_config).pack(side='left')
        
        # File selection
        file_frame = ttk.Frame(main_frame)
        file_frame.pack(fill='x', pady=10)
        
        ttk.Label(file_frame, text="Source File:").pack(side='left')
        self.file_var = tk.StringVar()
        ttk.Entry(file_frame, textvariable=self.file_var, width=50).pack(side='left', padx=10)
        ttk.Button(file_frame, text="Browse...", command=self.browse_file).pack(side='left')
        ttk.Button(file_frame, text="Parse", command=self.parse_file).pack(side='left', padx=5)
        
        # Options frame
        options_frame = ttk.Frame(main_frame)
        options_frame.pack(fill='x', pady=10)
        
        ttk.Label(options_frame, text="Style:").pack(side='left')
        self.style_var = tk.StringVar(value='formal')
        style_combo = ttk.Combobox(options_frame, textvariable=self.style_var, 
                                   values=['formal', 'casual', 'academic', 'fiction'], width=12)
        style_combo.pack(side='left', padx=5)
        
        # Language selection
        ttk.Label(options_frame, text="From:").pack(side='left', padx=(15, 0))
        self.source_lang_var = tk.StringVar(value='English')
        ttk.Combobox(options_frame, textvariable=self.source_lang_var, 
                     values=['English', 'Chinese', 'Japanese', 'Korean', 'French', 'German'], width=10).pack(side='left', padx=5)
        
        ttk.Label(options_frame, text="To:").pack(side='left')
        self.target_lang_var = tk.StringVar(value='Chinese')
        ttk.Combobox(options_frame, textvariable=self.target_lang_var,
                     values=['Chinese', 'English', 'Japanese', 'Korean', 'French', 'German'], width=10).pack(side='left', padx=5)
        
        # OCR option (for scanned PDFs) - off by default to prevent slow startup
        self.ocr_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(options_frame, text="OCR (slow)", variable=self.ocr_var).pack(side='left', padx=(15, 0))
        
        ttk.Button(options_frame, text="Edit Glossary", command=self.edit_glossary).pack(side='left', padx=10)
        
        # Info display
        self.info_label = ttk.Label(main_frame, text="No file loaded")
        self.info_label.pack(pady=5)
        
        # Progress
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.pack(fill='x', pady=10)
        
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(main_frame, textvariable=self.status_var).pack()
        
        # Buttons
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=15)
        
        self.translate_btn = ttk.Button(btn_frame, text="🚀 Start Translation", command=self.start_translation)
        self.translate_btn.pack(side='left', padx=5)
        
        ttk.Button(btn_frame, text="📥 Export HTML", command=lambda: self.export('html')).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="📖 Export EPUB", command=lambda: self.export('epub')).pack(side='left', padx=5)
        
        # Log area
        ttk.Label(main_frame, text="Log:").pack(anchor='w')
        self.log_text = scrolledtext.ScrolledText(main_frame, height=15, bg='#11111b', fg='#cdd6f4',
                                                   font=('Consolas', 9), insertbackground='white')
        self.log_text.pack(fill='both', expand=True, pady=5)
    
    def log(self, message: str):
        """Add message to log."""
        self.log_text.insert('end', message + '\n')
        self.log_text.see('end')
        self.root.update_idletasks()
    
    def load_config(self):
        """Load saved configuration."""
        self.saved_api_key = ""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r') as f:
                    config = json.load(f)
                    self.saved_api_key = config.get('api_key', '')
            except:
                pass
    
    def save_config(self):
        """Save configuration."""
        config = {'api_key': self.api_key_var.get()}
        with open(self.config_path, 'w') as f:
            json.dump(config, f)
        messagebox.showinfo("Saved", "API key saved!")
    
    def browse_file(self):
        """Browse for ebook file."""
        file_path = filedialog.askopenfilename(
            title="Select Ebook",
            filetypes=[
                ("Ebook files", "*.epub *.pdf *.txt *.md *.html *.htm"),
                ("EPUB", "*.epub"),
                ("PDF", "*.pdf"),
                ("Text", "*.txt"),
                ("Markdown", "*.md"),
                ("HTML", "*.html *.htm"),
            ]
        )
        if file_path:
            self.file_var.set(file_path)
    
    def parse_file(self):
        """Parse the selected file."""
        file_path = self.file_var.get()
        if not file_path:
            messagebox.showerror("Error", "Please select a file first")
            return
        
        # Run parsing in background thread to prevent UI freeze
        def parse_thread():
            try:
                self.root.after(0, lambda: self.log(f"Parsing: {file_path}"))
                self.root.after(0, lambda: self.status_var.set("Parsing... (please wait)"))
                
                if self.ocr_var.get():
                    self.root.after(0, lambda: self.log("⚠️ OCR enabled - loading model (this may take a while)..."))
                
                parser = BookParser(enable_ocr=self.ocr_var.get())
                self.book = parser.parse(file_path)
                
                total_blocks = sum(len(ch.blocks) for ch in self.book.chapters)
                total_chars = sum(len(b.source_text) for ch in self.book.chapters for b in ch.blocks)
                
                # Update UI from main thread
                def update_ui():
                    self.info_label.config(text=f"📖 {self.book.title} | {len(self.book.chapters)} chapters | {total_blocks} blocks | {total_chars:,} chars")
                    self.log(f"✅ Parsed: {self.book.title}")
                    self.log(f"   Chapters: {len(self.book.chapters)}, Blocks: {total_blocks}")
                    self.status_var.set("Ready")
                
                self.root.after(0, update_ui)
                
            except Exception as e:
                def show_error():
                    messagebox.showerror("Parse Error", str(e))
                    self.log(f"❌ Error: {e}")
                    self.status_var.set("Ready")
                self.root.after(0, show_error)
        
        threading.Thread(target=parse_thread, daemon=True).start()
    
    def edit_glossary(self):
        """Open glossary editor."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Edit Glossary")
        dialog.geometry("500x400")
        dialog.configure(bg='#1e1e2e')
        
        ttk.Label(dialog, text="Glossary (one per line: Chinese=English)").pack(pady=10)
        
        text = scrolledtext.ScrolledText(dialog, height=15, bg='#11111b', fg='#cdd6f4')
        text.pack(fill='both', expand=True, padx=20, pady=5)
        
        # Load existing
        for src, tgt in self.glossary.items():
            text.insert('end', f"{src}={tgt}\n")
        
        def save():
            self.glossary.clear()
            for line in text.get('1.0', 'end').strip().split('\n'):
                if '=' in line:
                    src, tgt = line.split('=', 1)
                    self.glossary[src.strip()] = tgt.strip()
            self.log(f"✅ Glossary updated: {len(self.glossary)} terms")
            dialog.destroy()
        
        ttk.Button(dialog, text="Save", command=save).pack(pady=10)
    
    def start_translation(self):
        """Start translation process."""
        if not self.book:
            messagebox.showerror("Error", "Please parse a file first")
            return
        
        api_key = self.api_key_var.get()
        if not api_key:
            messagebox.showerror("Error", "Please enter your Gemini API key")
            return
        
        if self.is_translating:
            return
        
        self.is_translating = True
        self.translate_btn.config(state='disabled')
        
        # Run in thread
        thread = threading.Thread(target=self._translate_thread, args=(api_key,))
        thread.daemon = True
        thread.start()
    
    def _translate_thread(self, api_key: str):
        """Translation thread with batch processing."""
        try:
            self.translator = GeminiTranslator(
                api_key,
                source_lang=self.source_lang_var.get(),
                target_lang=self.target_lang_var.get()
            )
            self.translator.set_log_callback(self.log)
            self.translator.set_glossary(self.glossary)
            self.translator.set_style(self.style_var.get())
            
            # Calculate total document size
            total_blocks = sum(len(ch.blocks) for ch in self.book.chapters)
            total_chars = sum(len(b.source_text) for ch in self.book.chapters for b in ch.blocks if not b.skip)
            
            # Calculate optimal batch size to stay under 20 RPD
            # Target: use at most 18 requests (leaving 2 buffer)
            max_requests = 18
            chars_per_request = max(total_chars // max_requests, 20000)
            
            # Cap at ~100000 chars per batch (safe for Gemini 3 Flash token limits)
            # Gemini 3 Flash supports 1M context, so 100K chars (~30K tokens) is safe
            chars_per_batch = min(chars_per_request, 100000)
            
            estimated_requests = (total_chars // chars_per_batch) + 1
            self.log(f"📊 文档统计: {total_blocks} 块, {total_chars:,} 字符")
            self.log(f"📦 批量策略: ~{chars_per_batch:,} 字符/请求, 预计 {estimated_requests} 次请求")
            
            translated_count = 0
            request_count = 0
            
            for chapter in self.book.chapters:
                self.status_var.set(f"Translating: {chapter.title}")
                self.log(f"📝 Chapter: {chapter.title}")
                
                # Collect translatable blocks
                blocks_to_translate = []
                block_indices = []
                current_batch_chars = 0
                
                for i, block in enumerate(chapter.blocks):
                    if block.skip:
                        block.translated_text = block.source_text
                        translated_count += 1
                        continue
                    
                    block_chars = len(block.source_text)
                    
                    # If adding this block would exceed batch size, translate current batch
                    if blocks_to_translate and current_batch_chars + block_chars > chars_per_batch:
                        self._translate_batch_blocks(chapter, blocks_to_translate, block_indices)
                        request_count += 1
                        translated_count += len(blocks_to_translate)
                        
                        # Update progress
                        progress = (translated_count / total_blocks) * 100
                        self.progress_var.set(progress)
                        self.root.update_idletasks()
                        
                        blocks_to_translate = []
                        block_indices = []
                        current_batch_chars = 0
                    
                    blocks_to_translate.append({
                        'text': block.source_text,
                        'type': block.type
                    })
                    block_indices.append(i)
                    current_batch_chars += block_chars
                
                # Translate remaining blocks in chapter
                if blocks_to_translate:
                    self._translate_batch_blocks(chapter, blocks_to_translate, block_indices)
                    request_count += 1
                    translated_count += len(blocks_to_translate)
                    
                    progress = (translated_count / total_blocks) * 100
                    self.progress_var.set(progress)
                    self.root.update_idletasks()
            
            self.status_var.set("✅ Translation completed!")
            self.log(f"🎉 翻译完成! 共使用 {request_count} 次API请求")
            
        except Exception as e:
            self.log(f"❌ Error: {e}")
            self.status_var.set(f"Error: {e}")
        finally:
            self.is_translating = False
            self.translate_btn.config(state='normal')
    
    def _translate_batch_blocks(self, chapter, blocks_data: List[Dict], indices: List[int]):
        """Translate a batch of blocks and assign results."""
        try:
            translations = self.translator.translate_batch(blocks_data)
            for idx, translation in zip(indices, translations):
                if translation:
                    chapter.blocks[idx].translated_text = translation
                else:
                    chapter.blocks[idx].translated_text = chapter.blocks[idx].source_text
            self.log(f"   ✓ 批量翻译 {len(blocks_data)} 块完成")
        except Exception as e:
            self.log(f"   ⚠️ 批量翻译失败: {e}")
            # Fallback: keep source text
            for idx in indices:
                chapter.blocks[idx].translated_text = chapter.blocks[idx].source_text
    
    def export(self, format: str):
        """Export translated book."""
        if not self.book:
            messagebox.showerror("Error", "No book to export")
            return
        
        if format == 'html':
            file_path = filedialog.asksaveasfilename(
                defaultextension=".html",
                filetypes=[("HTML", "*.html")],
                initialfile=f"{self.book.title}.html"
            )
        else:
            file_path = filedialog.asksaveasfilename(
                defaultextension=".epub",
                filetypes=[("EPUB", "*.epub")],
                initialfile=f"{self.book.title}.epub"
            )
        
        if not file_path:
            return
        
        try:
            exporter = BookExporter()
            if format == 'html':
                exporter.export_html(self.book, file_path)
            else:
                exporter.export_epub(self.book, file_path)
            
            self.log(f"✅ Exported to: {file_path}")
            messagebox.showinfo("Success", f"Exported to:\n{file_path}")
        except Exception as e:
            self.log(f"❌ Export error: {e}")
            messagebox.showerror("Export Error", str(e))
    
    def run(self):
        """Run the application."""
        self.root.mainloop()


# ==================== Main ====================

if __name__ == "__main__":
    app = EbookTranslatorApp()
    app.run()
