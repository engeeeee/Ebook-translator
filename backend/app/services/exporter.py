"""Exporter module - exports translated books to various formats."""
import os
from datetime import datetime
from pathlib import Path
from typing import Optional
from io import BytesIO

from ebooklib import epub
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Project, Chapter, Block

settings = get_settings()


class Exporter:
    """Exports translated content to various formats."""
    
    def __init__(self):
        self.export_dir = Path(settings.export_dir)
        self.export_dir.mkdir(parents=True, exist_ok=True)
    
    def export(
        self,
        project: Project,
        db: Session,
        format: str = "html"
    ) -> str:
        """
        Export project to specified format.
        
        Args:
            project: Project to export
            db: Database session
            format: Output format (html, epub)
        
        Returns:
            Path to exported file
        """
        if format == "html":
            return self.export_html(project, db)
        elif format == "epub":
            return self.export_epub(project, db)
        else:
            raise ValueError(f"Unsupported export format: {format}")
    
    def export_html(self, project: Project, db: Session) -> str:
        """Export project to HTML file."""
        # Get all chapters and blocks
        chapters = db.query(Chapter).filter(
            Chapter.project_id == project.id
        ).order_by(Chapter.order).all()
        
        # Build HTML content
        html_parts = [
            "<!DOCTYPE html>",
            "<html lang='en'>",
            "<head>",
            f"<meta charset='UTF-8'>",
            f"<meta name='viewport' content='width=device-width, initial-scale=1.0'>",
            f"<title>{self._escape_html(project.title)}</title>",
            "<style>",
            self._get_html_styles(),
            "</style>",
            "</head>",
            "<body>",
            "<div class='book'>",
            f"<h1 class='book-title'>{self._escape_html(project.title)}</h1>",
        ]
        
        if project.author:
            html_parts.append(f"<p class='book-author'>by {self._escape_html(project.author)}</p>")
        
        # Table of contents
        html_parts.append("<nav class='toc'>")
        html_parts.append("<h2>Table of Contents</h2>")
        html_parts.append("<ul>")
        for chapter in chapters:
            title = chapter.title or f"Chapter {chapter.order + 1}"
            html_parts.append(f"<li><a href='#chapter-{chapter.id}'>{self._escape_html(title)}</a></li>")
        html_parts.append("</ul>")
        html_parts.append("</nav>")
        
        # Chapters
        for chapter in chapters:
            title = chapter.title or f"Chapter {chapter.order + 1}"
            html_parts.append(f"<section class='chapter' id='chapter-{chapter.id}'>")
            html_parts.append(f"<h2 class='chapter-title'>{self._escape_html(title)}</h2>")
            
            # Get blocks for this chapter
            blocks = db.query(Block).filter(
                Block.chapter_id == chapter.id
            ).order_by(Block.order).all()
            
            for block in blocks:
                text = block.translated_text or block.source_text
                html_parts.append(self._block_to_html(block, text))
            
            html_parts.append("</section>")
        
        html_parts.extend([
            "</div>",
            "</body>",
            "</html>"
        ])
        
        # Write to file
        filename = f"{project.id}_{self._safe_filename(project.title)}.html"
        output_path = self.export_dir / filename
        
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(html_parts))
        
        return str(output_path)
    
    def export_epub(self, project: Project, db: Session) -> str:
        """Export project to EPUB file."""
        book = epub.EpubBook()
        
        # Set metadata
        book.set_identifier(f"ebook-translator-{project.id}")
        book.set_title(project.title)
        book.set_language("en")
        
        if project.author:
            book.add_author(project.author)
        
        # Add CSS
        style = epub.EpubItem(
            uid="style",
            file_name="style.css",
            media_type="text/css",
            content=self._get_epub_styles().encode("utf-8")
        )
        book.add_item(style)
        
        # Get chapters
        chapters = db.query(Chapter).filter(
            Chapter.project_id == project.id
        ).order_by(Chapter.order).all()
        
        epub_chapters = []
        
        for chapter in chapters:
            title = chapter.title or f"Chapter {chapter.order + 1}"
            
            # Create chapter
            epub_chapter = epub.EpubHtml(
                title=title,
                file_name=f"chapter_{chapter.id}.xhtml",
                lang="en"
            )
            
            # Build content
            content_parts = [
                f"<h1>{self._escape_html(title)}</h1>"
            ]
            
            # Get blocks
            blocks = db.query(Block).filter(
                Block.chapter_id == chapter.id
            ).order_by(Block.order).all()
            
            for block in blocks:
                text = block.translated_text or block.source_text
                content_parts.append(self._block_to_html(block, text))
            
            epub_chapter.set_content(
                "<html><head></head><body>" +
                "\n".join(content_parts) +
                "</body></html>"
            )
            epub_chapter.add_item(style)
            
            book.add_item(epub_chapter)
            epub_chapters.append(epub_chapter)
        
        # Create spine and TOC
        book.spine = ["nav"] + epub_chapters
        book.toc = [
            epub.Link(ch.file_name, ch.title, ch.file_name.replace(".xhtml", ""))
            for ch in epub_chapters
        ]
        
        # Add navigation
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())
        
        # Write to file
        filename = f"{project.id}_{self._safe_filename(project.title)}.epub"
        output_path = self.export_dir / filename
        
        epub.write_epub(str(output_path), book)
        
        return str(output_path)
    
    def export_preview(self, chapter: Chapter, blocks: list) -> str:
        """Generate HTML preview for a single chapter."""
        title = chapter.title or f"Chapter {chapter.order + 1}"
        
        html_parts = [
            f"<div class='chapter-preview'>",
            f"<h2>{self._escape_html(title)}</h2>",
        ]
        
        for block in blocks:
            text = block.translated_text or block.source_text
            # Show both source and translation for preview
            html_parts.append(f"<div class='block-pair'>")
            html_parts.append(f"<div class='source'>{self._escape_html(block.source_text)}</div>")
            html_parts.append(f"<div class='translation'>{self._escape_html(text)}</div>")
            html_parts.append(f"</div>")
        
        html_parts.append("</div>")
        
        return "\n".join(html_parts)
    
    def _block_to_html(self, block: Block, text: str) -> str:
        """Convert a block to HTML, preserving original formatting when available."""
        block_type = block.block_type.value if hasattr(block.block_type, 'value') else block.block_type
        
        # Add page marker if page number exists
        page_marker = ""
        if block.page_number:
            page_marker = f'<a id="page-{block.page_number}" class="page-anchor"></a>'
        
        # Use original HTML if available (preserves inline formatting)
        if block.original_html and not self._is_split_block(block):
            # Replace the original text with translated text in the HTML
            html_with_translation = self._replace_text_in_html(
                block.original_html,
                block.source_text,
                text
            )
            return page_marker + html_with_translation
        
        # Fallback to generating HTML from scratch
        escaped = self._escape_html(text)
        
        if block_type == "heading":
            # Determine heading level from tag or content
            tag = block.tag_name or "h3"
            if tag not in ["h1", "h2", "h3", "h4", "h5", "h6"]:
                tag = "h3"
            return f"{page_marker}<{tag}>{escaped}</{tag}>"
        
        elif block_type == "list":
            lines = text.split("\n")
            items = []
            for line in lines:
                line = line.strip()
                if line.startswith("- "):
                    items.append(f"<li>{self._escape_html(line[2:])}</li>")
                elif line.startswith("* "):
                    items.append(f"<li>{self._escape_html(line[2:])}</li>")
                elif line:
                    items.append(f"<li>{self._escape_html(line)}</li>")
            tag = block.tag_name or "ul"
            return f"{page_marker}<{tag}>{''.join(items)}</{tag}>"
        
        elif block_type == "quote":
            return f"{page_marker}<blockquote>{escaped}</blockquote>"
        
        elif block_type == "code":
            return f"{page_marker}<pre><code>{escaped}</code></pre>"
        
        elif block_type == "image":
            # Return original HTML for images
            if block.original_html:
                return page_marker + block.original_html
            return f'{page_marker}<p>[Image]</p>'
        
        else:  # paragraph
            return f"{page_marker}<p>{escaped}</p>"
    
    def _is_split_block(self, block: Block) -> bool:
        """Check if block was split from a larger block."""
        meta = block.rich_meta or {}
        return meta.get("is_split", False)
    
    def _replace_text_in_html(self, html: str, original_text: str, new_text: str) -> str:
        """Replace text content in HTML while preserving tags and attributes."""
        from bs4 import BeautifulSoup
        
        soup = BeautifulSoup(html, "lxml")
        
        # Find the root element
        root = soup.find()
        if not root:
            return f"<p>{self._escape_html(new_text)}</p>"
        
        # Simple case: single text node
        if len(list(root.children)) == 1 and not hasattr(list(root.children)[0], 'name'):
            root.string = new_text
            return str(root)
        
        # Complex case: has inline elements - replace all text with translated version
        # This is a best-effort approach for complex HTML
        for text_node in root.find_all(string=True):
            if text_node.parent.name not in ['script', 'style']:
                # Clear the text (we'll set the main content once)
                text_node.replace_with('')
        
        # Set the translated text
        if root.string is None:
            root.clear()
            root.append(new_text)
        else:
            root.string = new_text
        
        return str(root)
    
    def _escape_html(self, text: str) -> str:
        """Escape HTML special characters."""
        if not text:
            return ""
        return (
            text
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#39;")
        )
    
    def _safe_filename(self, title: str) -> str:
        """Convert title to safe filename."""
        # Remove or replace unsafe characters
        safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in title)
        return safe[:50].strip()
    
    def _get_html_styles(self) -> str:
        """Get CSS styles for HTML export."""
        return """
        * { box-sizing: border-box; }
        body {
            font-family: 'Georgia', 'Times New Roman', serif;
            line-height: 1.8;
            max-width: 800px;
            margin: 0 auto;
            padding: 40px 20px;
            background: #fafafa;
            color: #333;
        }
        .book { background: #fff; padding: 60px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        .book-title { text-align: center; font-size: 2.5em; margin-bottom: 0.2em; }
        .book-author { text-align: center; font-style: italic; color: #666; margin-bottom: 2em; }
        .toc { margin: 2em 0; padding: 1em; background: #f5f5f5; border-radius: 4px; }
        .toc h2 { margin-top: 0; font-size: 1.2em; }
        .toc ul { list-style: none; padding: 0; }
        .toc li { margin: 0.5em 0; }
        .toc a { color: #0066cc; text-decoration: none; }
        .toc a:hover { text-decoration: underline; }
        .chapter { margin-top: 3em; }
        .chapter-title { font-size: 1.8em; border-bottom: 2px solid #333; padding-bottom: 0.3em; }
        p { text-indent: 1.5em; margin: 1em 0; text-align: justify; }
        blockquote { margin: 1em 2em; padding-left: 1em; border-left: 3px solid #ccc; font-style: italic; }
        pre { background: #f4f4f4; padding: 1em; overflow-x: auto; border-radius: 4px; }
        code { font-family: 'Consolas', monospace; }
        ul, ol { margin: 1em 0; padding-left: 2em; }
        li { margin: 0.5em 0; }
        """
    
    def _get_epub_styles(self) -> str:
        """Get CSS styles for EPUB export."""
        return """
        body { font-family: serif; line-height: 1.6; }
        h1 { font-size: 1.8em; text-align: center; margin: 1em 0; }
        h2 { font-size: 1.4em; margin: 1em 0 0.5em; }
        h3 { font-size: 1.2em; margin: 1em 0 0.5em; }
        p { text-indent: 1.5em; margin: 0.5em 0; text-align: justify; }
        blockquote { margin: 1em 2em; font-style: italic; }
        pre { font-family: monospace; white-space: pre-wrap; }
        ul, ol { margin: 1em 0; }
        li { margin: 0.3em 0; }
        """
