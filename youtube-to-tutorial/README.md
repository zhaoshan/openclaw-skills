# YouTube-to-Tutorial

YouTube 视频转图文教程自动化工具

## 功能

- 自动下载 YouTube 视频和字幕
- LLM 智能分析字幕内容并分段
- 自动截取关键帧图片
- 生成排版精美的 Markdown 图文教程

## 安装依赖

```bash
pip install -r requirements.txt
# 确保已安装 yt-dlp 和 ffmpeg
brew install yt-dlp ffmpeg
```

## 使用

```bash
cd ~/.openclaw/skills/youtube-to-tutorial
python3 youtube_to_tutorial.py --url "https://www.youtube.com/watch?v=xxx"
```

## 参数

- `--url`: YouTube 视频链接（必填）
- `--max-chapters`: 最大章节数（默认 10）

## 输出目录

**存储位置：** `~/youtube-to-tutorial/`

每个视频创建独立文件夹，命名格式：`{视频标题摘要}-{视频 ID}`

示例：
```
~/youtube-to-tutorial/
└── 打通从 LLM 到 Agent Skill 的底层逻辑 -7qO8-kx3gW8/
    ├── Tutorial.md              # 图文教程
    ├── image_01.jpg             # 第 1 章关键帧
    ├── image_02.jpg             # 第 2 章关键帧
    ├── ...
    ├── image_10.jpg             # 第 10 章关键帧
    ├── video.mp4                # 源视频
    └── subtitle.vtt             # 字幕文件
```

## 输出文件

- `Tutorial.md`: 图文教程（Markdown 格式）
- `image_*.jpg`: 关键帧截图
- `video.mp4`: 源视频（可删除以节省空间）
- `subtitle.vtt`: 原始字幕文件
