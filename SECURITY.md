# Security Policy | 安全策略

[English](#english) | [中文](#中文)

---

## English

### Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 1.0.x   | :white_check_mark: |

### Reporting a Vulnerability

If you discover a security vulnerability within this project, please follow these steps:

1. **Do not** open a public issue
2. Send a detailed description of the vulnerability via email or private message
3. Include steps to reproduce the issue
4. Allow up to 48 hours for an initial response

### Security Best Practices

When using this application:

- **API Keys**: Never commit API keys to version control. Use environment variables or `.env` files (which are gitignored)
- **File Uploads**: The application validates file types before processing
- **Database**: SQLite database is used locally; ensure proper file permissions
- **Redis**: If using the web application, secure your Redis instance

### Dependencies

We regularly update dependencies to patch known vulnerabilities. Run `pip install --upgrade -r requirements.txt` periodically.

---

## 中文

### 支持的版本

| 版本 | 支持状态 |
| ---- | -------- |
| 1.0.x | :white_check_mark: |

### 报告漏洞

如果您在此项目中发现安全漏洞，请按照以下步骤操作：

1. **不要**创建公开问题
2. 通过电子邮件或私信发送漏洞的详细描述
3. 包含重现问题的步骤
4. 请允许最多 48 小时获得初步回复

### 安全最佳实践

使用此应用程序时：

- **API 密钥**：切勿将 API 密钥提交到版本控制。使用环境变量或 `.env` 文件（已被 gitignore）
- **文件上传**：应用程序在处理前会验证文件类型
- **数据库**：SQLite 数据库在本地使用；确保正确的文件权限
- **Redis**：如果使用 Web 应用程序，请保护您的 Redis 实例

### 依赖项

我们定期更新依赖项以修补已知漏洞。请定期运行 `pip install --upgrade -r requirements.txt`。
