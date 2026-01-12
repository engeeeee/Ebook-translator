"""Content segmenter - splits chapters into translatable blocks."""
import re
from typing import List, Dict, Any, Union
from enum import Enum


class BlockType(str, Enum):
    PARAGRAPH = "paragraph"
    HEADING = "heading"
    LIST = "list"
    QUOTE = "quote"
    CODE = "code"
    FOOTNOTE = "footnote"
    IMAGE = "image"


class Segmenter:
    """Segments chapter content into translatable blocks."""
    
    def __init__(self, max_block_length: int = 2000):
        """
        Initialize segmenter.
        
        Args:
            max_block_length: Maximum characters per block (for LLM token limits)
        """
        self.max_block_length = max_block_length
    
    def segment_chapter(self, content: Union[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        """
        Segment chapter content into blocks.
        
        Args:
            content: Either raw text (for TXT/MD) or list of structured blocks (from EPUB)
        
        Returns:
            List of block dicts with type, text, and metadata
        """
        if not content:
            return []
        
        # Handle structured blocks from EPUB parser
        if isinstance(content, list):
            return self._process_structured_blocks(content)
        
        # Handle raw text from TXT/MD parser (legacy)
        
        blocks = []
        lines = content.split("\n")
        current_block = []
        current_type = BlockType.PARAGRAPH
        in_code_block = False
        
        for line in lines:
            stripped = line.strip()
            
            # Handle code blocks
            if stripped.startswith("```"):
                if in_code_block:
                    # End code block
                    current_block.append(line)
                    blocks.append(self._create_block(
                        BlockType.CODE,
                        "\n".join(current_block),
                        skip=True
                    ))
                    current_block = []
                    in_code_block = False
                else:
                    # Start code block
                    self._flush_block(blocks, current_type, current_block)
                    current_block = [line]
                    in_code_block = True
                continue
            
            if in_code_block:
                current_block.append(line)
                continue
            
            # Empty line - paragraph break
            if not stripped:
                self._flush_block(blocks, current_type, current_block)
                current_block = []
                current_type = BlockType.PARAGRAPH
                continue
            
            # Detect block type
            detected_type = self._detect_block_type(stripped)
            
            if detected_type != current_type and current_block:
                # Type changed, flush current block
                self._flush_block(blocks, current_type, current_block)
                current_block = []
            
            current_type = detected_type
            current_block.append(stripped)
        
        # Flush remaining content
        self._flush_block(blocks, current_type, current_block)
        
        # Split oversized blocks
        blocks = self._split_oversized_blocks(blocks)
        
        return blocks
    
    def _detect_block_type(self, line: str) -> BlockType:
        """Detect the type of a line/block."""
        # Headings
        if line.startswith("#") or self._is_chinese_heading(line):
            return BlockType.HEADING
        
        # Lists
        if re.match(r"^[-*•]\s", line) or re.match(r"^\d+[.、)]\s", line):
            return BlockType.LIST
        
        # Quotes
        if line.startswith(">"):
            return BlockType.QUOTE
        
        # Footnotes
        if re.match(r"^\[\d+\]", line) or re.match(r"^注[：:]", line):
            return BlockType.FOOTNOTE
        
        return BlockType.PARAGRAPH
    
    def _is_chinese_heading(self, line: str) -> bool:
        """Check if line looks like a Chinese heading."""
        # Chapter patterns
        if re.match(r"^第[一二三四五六七八九十百千\d]+[章节回]", line):
            return True
        # Numbered sections
        if re.match(r"^[一二三四五六七八九十]+[、.．]", line):
            return True
        return False
    
    def _create_block(
        self,
        block_type: BlockType,
        text: str,
        meta: Dict[str, Any] = None,
        skip: bool = False
    ) -> Dict[str, Any]:
        """Create a block dictionary."""
        return {
            "type": block_type.value,
            "text": text,
            "meta": meta or {},
            "skip": skip,
        }
    
    def _flush_block(
        self,
        blocks: List[Dict[str, Any]],
        block_type: BlockType,
        lines: List[str]
    ) -> None:
        """Flush accumulated lines as a block."""
        if not lines:
            return
        
        text = "\n".join(lines) if block_type == BlockType.LIST else " ".join(lines)
        text = text.strip()
        
        if text:
            skip = block_type == BlockType.CODE
            blocks.append(self._create_block(block_type, text, skip=skip))
    
    def _split_oversized_blocks(
        self,
        blocks: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Split blocks that exceed max length."""
        result = []
        
        for block in blocks:
            text = block["text"]
            
            if len(text) <= self.max_block_length:
                result.append(block)
                continue
            
            # Skip splitting code blocks
            if block.get("skip"):
                result.append(block)
                continue
            
            # Split by sentences for paragraphs
            sentences = self._split_sentences(text)
            current_chunk = []
            current_length = 0
            
            for sentence in sentences:
                if current_length + len(sentence) > self.max_block_length:
                    if current_chunk:
                        result.append(self._create_block(
                            BlockType(block["type"]),
                            " ".join(current_chunk),
                            block.get("meta"),
                            block.get("skip", False)
                        ))
                        current_chunk = []
                        current_length = 0
                
                current_chunk.append(sentence)
                current_length += len(sentence)
            
            if current_chunk:
                result.append(self._create_block(
                    BlockType(block["type"]),
                    " ".join(current_chunk),
                    block.get("meta"),
                    block.get("skip", False)
                ))
        
        return result
    
    def _split_sentences(self, text: str) -> List[str]:
        """Split text into sentences, handling Chinese and English."""
        # Split by common sentence endings
        pattern = r"(?<=[。！？.!?])\s*"
        sentences = re.split(pattern, text)
        return [s.strip() for s in sentences if s.strip()]
    
    def _process_structured_blocks(self, blocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Process structured blocks from EPUB parser.
        
        Preserves HTML, handles oversized blocks, and maintains page numbers.
        """
        result = []
        
        for block in blocks:
            text = block.get("text", "")
            block_type = block.get("type", "paragraph")
            
            # Create block with HTML preserved
            block_dict = {
                "type": block_type,
                "text": text,
                "meta": {
                    "original_html": block.get("html"),
                    "tag_name": block.get("tag"),
                    "page_number": block.get("page_num"),
                },
                "skip": block.get("skip", False),
            }
            
            # Split oversized blocks while preserving metadata
            if len(text) > self.max_block_length and not block.get("skip"):
                sentences = self._split_sentences(text)
                current_chunk = []
                current_length = 0
                
                for sentence in sentences:
                    if current_length + len(sentence) > self.max_block_length:
                        if current_chunk:
                            # Create split block - preserve metadata but update text
                            split_block = block_dict.copy()
                            split_block["text"] = " ".join(current_chunk)
                            # For split blocks, we can't preserve full HTML structure
                            split_block["meta"] = split_block["meta"].copy()
                            split_block["meta"]["is_split"] = True
                            result.append(split_block)
                            current_chunk = []
                            current_length = 0
                    
                    current_chunk.append(sentence)
                    current_length += len(sentence)
                
                if current_chunk:
                    split_block = block_dict.copy()
                    split_block["text"] = " ".join(current_chunk)
                    split_block["meta"] = split_block["meta"].copy()
                    split_block["meta"]["is_split"] = True
                    result.append(split_block)
            else:
                result.append(block_dict)
        
        return result
