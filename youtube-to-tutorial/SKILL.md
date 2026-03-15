# YouTube-to-Tutorial Skill

视频转图文教程自动化专家 - 将 YouTube 视频转换为排版精美的 Markdown 图文教程

## 触发方式

```bash
youtube-to-tutorial --url "https://www.youtube.com/watch?v=xxx"
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--url` | ✅ | YouTube 视频链接 |
| `--max-chapters` | ❌ | 最大章节数（默认 10） |

## 工作流程

1. **获取视频信息** → yt-dlp 获取标题和 ID
2. **创建输出目录** → `~/youtube-to-tutorial/{标题摘要}-{视频 ID}/`
3. **智能缓存检测** → 检查已有视频和字幕，避免重复下载
4. **下载视频和字幕** → yt-dlp（如不存在）
5. **字幕解析与分段** → LLM 分析并输出 JSON
6. **关键帧截图** → ffmpeg
7. **生成 Markdown** → 图文教程

## 依赖

- Python 3.9+
- yt-dlp
- ffmpeg
- OpenClaw LLM API

## 输出

**存储位置：** `~/youtube-to-tutorial/`

每个视频独立文件夹：
```
~/youtube-to-tutorial/
└── 打通从 LLM 到 Agent Skill 的底层逻辑 -7qO8-kx3gW8/
    ├── Tutorial.md              # 图文教程
    ├── image_01.jpg ~ image_10.jpg  # 关键帧截图
    ├── video.mp4                # 源视频（可选删除）
    └── subtitle.vtt             # 字幕文件
```

## 使用示例

```bash
cd ~/.openclaw/skills/youtube-to-tutorial
python3 youtube_to_tutorial.py --url "https://www.youtube.com/watch?v=7qO8-kx3gW8"

# 再次运行同一视频 - 直接使用已有文件，重新生成教程
python3 youtube_to_tutorial.py --url "https://www.youtube.com/watch?v=7qO8-kx3gW8" --max-chapters 15
```

## 核心特性

### 1. 智能缓存检测

自动检测 `~/youtube-to-tutorial/{视频 ID}` 目录中是否已有：
- `video.mp4` - 视频文件
- `subtitle.vtt` 或 `subtitle.srt` - 字幕文件

**行为：**
- ✅ 视频和字幕都存在 → 跳过下载，直接使用已有文件
- ⚠️ 只有视频 → 仅下载字幕
- ❌ 都没有 → 正常下载流程

**优势：**
- 避免重复下载，节省时间和带宽
- 可以对同一视频多次运行，重新生成不同风格的教程
- 方便调试 LLM 分析逻辑，无需重新下载

### 2. 章节总结优化

优化 LLM 分析逻辑，让章节总结保留更多重要信息：

**改进点：**
- 字幕分组从 10 条改为 5 条，保留更多上下文细节
- 上下文窗口从 50 组增加到 80 组
- `max_tokens` 从 4096 增加到 8192，支持更详细的输出
- Prompt 明确要求：
  - 核心概念/知识点用**粗体**标注
  - 关键步骤用列表呈现
  - 重要结论或洞察必须包含
  - 代码/命令要简要说明作用
  - "不要遗漏重要信息，宁可详细不要简略"

**默认分段优化：**
- 提取实际字幕内容作为 summary
- 避免空洞的"内容总结"占位符

### 3. 其他改进

- 移除临时工作目录，直接在输出目录操作，便于文件复用
- 截图步骤增加视频存在性检查，避免报错
- 改进 Markdown 锚点生成，支持特殊字符处理

## 更新日志

### 2026-03-15

- ✨ 新增智能缓存检测机制
- ✨ 优化章节总结，保留更多重要信息
- 🐛 修复截图步骤视频检查逻辑
- 🐛 改进 Markdown 锚点生成
