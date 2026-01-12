# Ebook Translator | 电子书翻译器

AI-Powered Ebook Translation with Quality Assurance & Format Preservation

![Python 3.10+](https://img.shields.io/badge/Python-3.10+-blue?style=flat-square&logo=python)
![License MIT](https://img.shields.io/badge/License-MIT-green?style=flat-square)
![LLM OpenAI](https://img.shields.io/badge/LLM-OpenAI-purple?style=flat-square)
![LLM Gemini](https://img.shields.io/badge/LLM-Gemini-red?style=flat-square)
![Vue 3](https://img.shields.io/badge/Vue-3-brightgreen?style=flat-square&logo=vue.js)

[English](#english) | [中文](#中文)

---

## English

A comprehensive ebook translation system powered by LLM AI (OpenAI/Gemini), featuring a web application with distributed task processing and a standalone desktop application.

### Features

- **Multi-Format Support**: Upload and translate EPUB, TXT, MD, HTML, and PDF files
- **Format Preservation**: Maintains original HTML structure, styling, and layout
- **Image Preservation**: Extracts and embeds original images in translated output
- **Table of Contents**: Auto-generates clickable TOC in HTML exports
- **Page Number Tracking**: Real and virtual page number preservation for reference
- **CSS Class Preservation**: Keeps original CSS classes for styling consistency
- **Glossary Support**: Custom term translations for consistent terminology
- **Style Guide Configuration**: Customize translation tone and style
- **Real-Time Progress**: Live translation progress monitoring
- **Quality Assurance**: Automated QA checks for terminology and completeness
- **Multiple Export Formats**: Export to HTML and EPUB with full formatting
- **Rate Limiting**: Intelligent API rate limiting for Gemini 3 Flash
- **Block Batching**: Optimized API usage by combining multiple blocks

### Architecture

```
ebook-translator/
├── backend/           # FastAPI + Celery backend
├── frontend/          # Vue 3 + Vite frontend
└── desktop/           # Standalone Tkinter application
```

### Quick Start

#### Web Application

**Backend**
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

**Worker (separate terminal)**
```bash
cd backend
celery -A workers.celery_app worker --loglevel=info
```

**Frontend**
```bash
cd frontend
npm install
npm run dev
```

#### Desktop Application

```bash
cd desktop
pip install -r requirements.txt
python ebook_translator.py
```

Or download the pre-built `.exe` from releases.

### API Documentation

Once the backend is running, visit: http://localhost:8000/docs

### Supported LLM Providers

| Provider | Models |
|----------|--------|
| OpenAI | GPT-4 Turbo |
| Google Gemini | Gemini 3 Flash Preview |

---

## 中文

一个由大语言模型 AI（OpenAI/Gemini）驱动的综合电子书翻译系统，包含具有分布式任务处理的 Web 应用程序和独立桌面应用程序。

### 功能特性

- **多格式支持**：上传并翻译 EPUB、TXT、MD、HTML 和 PDF 文件
- **格式保留**：保持原始 HTML 结构、样式和布局
- **图片保留**：提取并在翻译输出中嵌入原始图片
- **目录生成**：HTML 导出时自动生成可点击的目录
- **页码追踪**：保留真实和虚拟页码以供参考
- **CSS 类名保留**：保留原始 CSS 类名以保持样式一致性
- **术语表支持**：自定义术语翻译，确保术语一致性
- **风格指南配置**：自定义翻译语气和风格
- **实时进度**：实时翻译进度监控
- **质量保证**：术语和完整性的自动 QA 检查
- **多种导出格式**：导出为 HTML 和 EPUB，保留完整格式
- **速率限制**：针对 Gemini 3 Flash 的智能 API 速率限制
- **块批处理**：通过合并多个块优化 API 使用

### 项目架构

```
ebook-translator/
├── backend/           # FastAPI + Celery 后端
├── frontend/          # Vue 3 + Vite 前端
└── desktop/           # 独立 Tkinter 应用程序
```

### 快速开始

#### Web 应用程序

**后端**
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

**Worker（单独终端）**
```bash
cd backend
celery -A workers.celery_app worker --loglevel=info
```

**前端**
```bash
cd frontend
npm install
npm run dev
```

#### 桌面应用程序

```bash
cd desktop
pip install -r requirements.txt
python ebook_translator.py
```

或从发布页面下载预构建的 `.exe` 文件。

### API 文档

后端运行后，访问：http://localhost:8000/docs

### 支持的 LLM 提供商

| 提供商 | 模型 |
|--------|------|
| OpenAI | GPT-4 Turbo |
| Google Gemini | Gemini 3 Flash Preview |

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Security

For security concerns, please see our [SECURITY](SECURITY.md) policy.
