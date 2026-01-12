"""Ebook parser module - parses various ebook formats into Book IR."""
import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional
from pathlib import Path

from bs4 import BeautifulSoup
import ebooklib
from ebooklib import epub
import markdown


@dataclass
class BookIR:
    """Intermediate representation of a book."""
    metadata: Dict[str, Any] = field(default_factory=dict)
    chapters: List[Dict[str, Any]] = field(default_factory=list)
    images: Dict[str, bytes] = field(default_factory=dict)  # filename -> image data
    original_css: str = ""  # Original CSS styles from EPUB


class BookParser:
    """Parser for various ebook formats."""
    
    def __init__(self):
        self.parsers = {
            "epub": self._parse_epub,
            "txt": self._parse_txt,
            "md": self._parse_md,
            "html": self._parse_html,
            "htm": self._parse_html,
        }
    
    def parse(self, file_path: str) -> BookIR:
        """Parse an ebook file into Book IR."""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        ext = path.suffix.lower().lstrip(".")
        if ext not in self.parsers:
            raise ValueError(f"Unsupported format: {ext}")
        
        return self.parsers[ext](file_path)
    
    def _parse_epub(self, file_path: str) -> BookIR:
        """Parse EPUB file with HTML preservation, images, and page detection."""
        book = epub.read_epub(file_path)
        
        # Extract metadata
        metadata = {
            "title": self._get_epub_metadata(book, "title"),
            "author": self._get_epub_metadata(book, "creator"),
            "language": self._get_epub_metadata(book, "language"),
            "publisher": self._get_epub_metadata(book, "publisher"),
        }
        
        # Extract all images
        images: Dict[str, bytes] = {}
        for item in book.get_items():
            if item.get_type() == ebooklib.ITEM_IMAGE:
                img_name = item.get_name()
                img_filename = Path(img_name).name
                images[img_filename] = item.get_content()
                images[img_name] = item.get_content()
        
        # Extract CSS
        original_css = ""
        for item in book.get_items():
            if item.get_type() == ebooklib.ITEM_STYLE:
                original_css += item.get_content().decode("utf-8", errors="ignore") + "\n"
        
        # Track page numbers across entire book
        self._current_page = 1
        self._char_count_for_virtual_page = 0
        self._virtual_page_size = 2000  # Characters per virtual page
        self._has_real_page_breaks = False
        
        # Extract chapters
        chapters = []
        for item in book.get_items():
            if item.get_type() == ebooklib.ITEM_DOCUMENT:
                content = item.get_content().decode("utf-8", errors="ignore")
                soup = BeautifulSoup(content, "lxml")
                
                # Get chapter title from heading or filename
                title = None
                heading = soup.find(["h1", "h2", "h3"])
                if heading:
                    title = heading.get_text(strip=True)
                else:
                    title = item.get_name()
                
                # Extract structured content with HTML preserved
                body = soup.find("body")
                if body:
                    blocks = self._extract_blocks_with_html(body, images)
                    if blocks:
                        chapters.append({
                            "title": title,
                            "blocks": blocks,  # List of structured blocks
                            "html": str(body),
                            "file_name": item.get_name(),
                        })
        
        return BookIR(
            metadata=metadata, 
            chapters=chapters,
            images=images,
            original_css=original_css
        )
    
    def _get_epub_metadata(self, book: epub.EpubBook, key: str) -> Optional[str]:
        """Extract metadata from EPUB."""
        try:
            values = book.get_metadata("DC", key)
            if values:
                return values[0][0]
        except Exception:
            pass
        return None
    
    def _extract_blocks_with_html(self, element, images: Dict[str, bytes] = None) -> List[Dict[str, Any]]:
        """Extract content blocks with original HTML preserved.
        
        Args:
            element: BeautifulSoup element to parse
            images: Dict of image filename -> image data
        
        Returns:
            List of block dicts with: html, text, tag, page_num, block_type
        """
        blocks = []
        images = images or {}
        
        for child in element.children:
            if not hasattr(child, "name") or child.name is None:
                # Text node
                text = str(child).strip()
                if text:
                    blocks.append(self._create_block_dict(
                        html=text,
                        text=text,
                        tag="text",
                        block_type="paragraph"
                    ))
                continue
            
            # Check for page break before this element
            if self._is_page_break(child):
                self._current_page += 1
                self._has_real_page_breaks = True
                continue
            
            # Skip script, style, and other non-content elements
            if child.name in ["script", "style", "link", "meta"]:
                continue
            
            # Handle different element types
            if child.name in ["h1", "h2", "h3", "h4", "h5", "h6"]:
                text = child.get_text(strip=True)
                if text:
                    blocks.append(self._create_block_dict(
                        html=str(child),
                        text=text,
                        tag=child.name,
                        block_type="heading"
                    ))
            elif child.name == "p":
                text = child.get_text(strip=True)
                if text:
                    blocks.append(self._create_block_dict(
                        html=str(child),
                        text=text,
                        tag="p",
                        block_type="paragraph"
                    ))
            elif child.name in ["ul", "ol"]:
                text = child.get_text(strip=True)
                if text:
                    blocks.append(self._create_block_dict(
                        html=str(child),
                        text=text,
                        tag=child.name,
                        block_type="list"
                    ))
            elif child.name == "blockquote":
                text = child.get_text(strip=True)
                if text:
                    blocks.append(self._create_block_dict(
                        html=str(child),
                        text=text,
                        tag="blockquote",
                        block_type="quote"
                    ))
            elif child.name in ["pre", "code"]:
                text = child.get_text()
                if text:
                    blocks.append(self._create_block_dict(
                        html=str(child),
                        text=text,
                        tag=child.name,
                        block_type="code",
                        skip=True
                    ))
            elif child.name in ["div", "section", "article"]:
                # Recurse into container elements
                nested_blocks = self._extract_blocks_with_html(child)
                blocks.extend(nested_blocks)
            elif child.name in ["span", "a", "em", "strong", "i", "b"]:
                # Inline elements with content - treat as paragraph
                text = child.get_text(strip=True)
                if text:
                    blocks.append(self._create_block_dict(
                        html=str(child),
                        text=text,
                        tag=child.name,
                        block_type="paragraph"
                    ))
            elif child.name == "img":
                # Image block with data
                src = child.get('src', '')
                alt = child.get('alt', '')
                img_filename = Path(src).name if src else ''
                img_data = images.get(img_filename) or images.get(src)
                
                blocks.append(self._create_block_dict(
                    html=str(child),
                    text=alt or f"[Image: {img_filename}]",
                    tag="img",
                    block_type="image",
                    skip=True,
                    image_data=img_data,
                    image_filename=img_filename or src,
                    image_alt=alt
                ))
        
        return blocks
    
    def _create_block_dict(
        self,
        html: str,
        text: str,
        tag: str,
        block_type: str,
        skip: bool = False,
        image_data: bytes = None,
        image_filename: str = "",
        image_alt: str = ""
    ) -> Dict[str, Any]:
        """Create a block dictionary with page number tracking."""
        # Update virtual page if no real page breaks
        if not self._has_real_page_breaks:
            self._char_count_for_virtual_page += len(text)
            if self._char_count_for_virtual_page >= self._virtual_page_size:
                self._current_page += 1
                self._char_count_for_virtual_page = 0
        
        block = {
            "html": html,
            "text": text,
            "tag": tag,
            "type": block_type,
            "page_num": self._current_page,
            "skip": skip,
        }
        
        # Add image fields if present
        if image_data is not None:
            block["image_data"] = image_data
        if image_filename:
            block["image_filename"] = image_filename
        if image_alt:
            block["image_alt"] = image_alt
        
        return block
    
    def _is_page_break(self, element) -> bool:
        """Check if element is a page break marker."""
        if not hasattr(element, "name"):
            return False
        
        # Check epub:type attribute (EPUB3)
        epub_type = element.get("epub:type", "")
        if "pagebreak" in epub_type.lower():
            return True
        
        # Check role attribute
        role = element.get("role", "")
        if role == "doc-pagebreak":
            return True
        
        # Check CSS page-break properties
        style = element.get("style", "")
        if "page-break-before" in style or "page-break-after" in style:
            return True
        
        # Check class for common page break classes
        classes = element.get("class", [])
        if isinstance(classes, str):
            classes = classes.split()
        for cls in classes:
            if "pagebreak" in cls.lower() or "page-break" in cls.lower():
                return True
        
        return False
    
    def _extract_structured_content(self, element) -> str:
        """Extract structured text from HTML element (legacy method for TXT/MD)."""
        lines = []
        
        for child in element.children:
            if hasattr(child, "name"):
                if child.name in ["h1", "h2", "h3", "h4", "h5", "h6"]:
                    text = child.get_text(strip=True)
                    if text:
                        lines.append(f"## {text}")
                elif child.name == "p":
                    text = child.get_text(strip=True)
                    if text:
                        lines.append(text)
                elif child.name in ["ul", "ol"]:
                    for li in child.find_all("li", recursive=False):
                        text = li.get_text(strip=True)
                        if text:
                            lines.append(f"- {text}")
                elif child.name == "blockquote":
                    text = child.get_text(strip=True)
                    if text:
                        lines.append(f"> {text}")
                elif child.name in ["pre", "code"]:
                    text = child.get_text()
                    if text:
                        lines.append(f"```\n{text}\n```")
                elif child.name == "div":
                    # Recurse into divs
                    nested = self._extract_structured_content(child)
                    if nested.strip():
                        lines.append(nested)
            elif hasattr(child, "strip"):
                text = child.strip()
                if text:
                    lines.append(text)
        
        return "\n\n".join(lines)
    
    def _parse_txt(self, file_path: str) -> BookIR:
        """Parse plain text file."""
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        
        # Try to extract title from first line if it looks like a title
        lines = content.split("\n")
        title = "Untitled"
        if lines and len(lines[0]) < 100:
            title = lines[0].strip()
        
        # Detect chapters using common patterns
        chapters = self._split_into_chapters(content)
        
        if not chapters:
            chapters = [{"title": title, "content": content}]
        
        return BookIR(
            metadata={"title": title},
            chapters=chapters
        )
    
    def _parse_md(self, file_path: str) -> BookIR:
        """Parse Markdown file."""
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        
        # Extract title from first H1
        title_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
        title = title_match.group(1) if title_match else "Untitled"
        
        # Split by H1 or H2 headings for chapters
        chapter_pattern = r"(?=^#{1,2}\s+.+$)"
        parts = re.split(chapter_pattern, content, flags=re.MULTILINE)
        
        chapters = []
        for part in parts:
            if part.strip():
                # Extract chapter title
                heading_match = re.match(r"^#{1,2}\s+(.+)$", part, re.MULTILINE)
                chapter_title = heading_match.group(1) if heading_match else None
                
                chapters.append({
                    "title": chapter_title,
                    "content": part.strip(),
                })
        
        if not chapters:
            chapters = [{"title": title, "content": content}]
        
        return BookIR(
            metadata={"title": title},
            chapters=chapters
        )
    
    def _parse_html(self, file_path: str) -> BookIR:
        """Parse HTML file."""
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        
        soup = BeautifulSoup(content, "lxml")
        
        # Extract metadata
        title = "Untitled"
        title_tag = soup.find("title")
        if title_tag:
            title = title_tag.get_text(strip=True)
        
        # Extract body content
        body = soup.find("body")
        if body:
            text_content = self._extract_structured_content(body)
            chapters = [{"title": title, "content": text_content, "html": str(body)}]
        else:
            chapters = [{"title": title, "content": soup.get_text()}]
        
        return BookIR(
            metadata={"title": title},
            chapters=chapters
        )
    
    def _split_into_chapters(self, content: str) -> List[Dict[str, Any]]:
        """Split text content into chapters based on common patterns."""
        # Common chapter patterns
        patterns = [
            r"(?=^第[一二三四五六七八九十百千\d]+章.*$)",  # Chinese: 第X章
            r"(?=^Chapter\s+\d+.*$)",  # English: Chapter X
            r"(?=^CHAPTER\s+\d+.*$)",  # English uppercase
            r"(?=^[一二三四五六七八九十]+[、.．].*$)",  # Chinese numeric bullets
        ]
        
        for pattern in patterns:
            parts = re.split(pattern, content, flags=re.MULTILINE | re.IGNORECASE)
            if len(parts) > 1:
                chapters = []
                for part in parts:
                    if part.strip():
                        # Extract title from first line
                        lines = part.strip().split("\n")
                        title = lines[0].strip() if lines else None
                        chapters.append({
                            "title": title,
                            "content": part.strip(),
                        })
                return chapters
        
        return []
