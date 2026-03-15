# Auto-Edu-Video Skill

自动化教学视频制作工具 - 将数学/物理概念自动转换为 PPT→视频→配音→MP4 输出

## 触发方式

```bash
auto-edu-video --topic "勾股定理" --audience "初中生"
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--topic` | ✅ | 教学主题（如"勾股定理"、"牛顿第二定律"） |
| `--audience` | ❌ | 受众群体（默认"高中生"） |
| `--output` | ❌ | 输出目录（默认 `~/auto-edu-video/{主题}_{时间戳}`） |
| `--voice` | ❌ | TTS 语音（默认 `zh-CN-YunxiNeural`） |
| `--bgm` | ❌ | 背景音乐文件路径（可选） |

## 工作流程

1. **教案生成** → LLM 生成结构化 JSON 脚本
2. **公式转换** → LaTeX 公式转为 TTS 友好文本
3. **幻灯片渲染** → Markdown + Marp → PNG 图片
4. **智能配图** → AI 生成几何图形/示意图
5. **语音合成** → Edge TTS → MP3 音频
6. **视频合成** → FFmpeg 拼接 → 最终 MP4
7. **文档生成** → README.md 说明文档

## 依赖

- Python 3.9+
- `marp-cli`（幻灯片渲染）
- `ffmpeg`（视频合成）
- `edge-tts`（语音合成）

## 输出目录结构

**存储位置：** `~/auto-edu-video/`

每个主题独立文件夹，按时间戳命名：
```
~/auto-edu-video/
└── 勾股定理_20260315_180000/
    ├── slides/               # PPT 相关
    │   ├── slides.md         # Marp Markdown 源文件
    │   └── slide_*.png       # 渲染后的 PPT 图片
    ├── images/               # AI 生成的配图
    │   └── image_*.png       # 几何图形/示意图
    ├── audio/                # TTS 语音
    │   └── audio_*.mp3       # 每页幻灯片的配音
    ├── video/                # 视频相关
    │   ├── clip_*.mp4        # 单个片段
    │   ├── clips.txt         # FFmpeg 拼接列表
    │   └── lesson_*.mp4      # 最终合成视频
    ├── lesson_raw.json       # 原始教案（LLM 生成）
    ├── lesson_converted.json # 转换后教案（公式转语音）
    └── README.md             # 说明文档
```

## 使用示例

```bash
cd ~/.openclaw/skills/auto-edu-video
python3 video_creator.py --topic "勾股定理" --audience "初中生"

# 查看生成的视频
open ~/auto-edu-video/勾股定理_*/video/lesson_*.mp4

# 查看教案
cat ~/auto-edu-video/勾股定理_*/lesson_converted.json | jq .
```

## 核心特性

### 1. 统一输出目录

**优化前：**
- 使用临时目录 `/tmp/edu_video_xxx/`
- 只输出最终视频到指定目录
- 中间文件被清理，无法调试

**优化后（2026-03-15）：**
- 所有输出统一放到 `~/auto-edu-video/{主题}_{时间戳}/`
- 保留所有中间文件（PPT、音频、配图、教案）
- 便于调试、复用和二次编辑

### 2. 分类存储

输出目录内按类型分子目录：
- `slides/` - PPT Markdown 源文件和渲染图片
- `images/` - AI 生成的几何图形和示意图
- `audio/` - 每页幻灯片的 TTS 配音
- `video/` - 单个片段和最终合成视频

### 3. 完整文档

自动生成 `README.md` 包含：
- 基本信息（主题、受众、生成时间）
- 目录结构说明
- 使用说明（播放、查看、重新生成）
- 工具信息（LLM、TTS、Marp、FFmpeg）

### 4. 教案版本管理

保存两个版本的教案：
- `lesson_raw.json` - LLM 原始输出
- `lesson_converted.json` - 公式转换后的版本（用于 TTS）

### 5. 中间文件保留

默认保留所有中间文件：
- 可随时重新合成视频
- 可单独提取音频或图片
- 可编辑 Markdown 重新渲染

## 文件说明

| 文件 | 说明 |
|------|------|
| `slides/slides.md` | Marp Markdown 源文件，可编辑后重新渲染 |
| `slides/slide_*.png` | 渲染后的 PPT 图片（1920x1080） |
| `images/image_*.png` | AI 根据配图描述生成的几何图形 |
| `audio/audio_*.mp3` | 每页幻灯片的 TTS 配音 |
| `video/clip_*.mp4` | 单个幻灯片 + 音频合成的片段 |
| `video/clips.txt` | FFmpeg 拼接列表 |
| `video/lesson_*.mp4` | 最终合成视频 |
| `lesson_raw.json` | LLM 生成的原始教案 |
| `lesson_converted.json` | 公式转换后的教案（LaTeX→语音文本） |
| `README.md` | 说明文档 |

## 调试技巧

### 查看教案内容
```bash
cd ~/auto-edu-video/勾股定理_*
cat lesson_converted.json | jq '.[] | {slide: .slide_number, title: .title}'
```

### 重新渲染 PPT
```bash
cd ~/auto-edu-video/勾股定理_*/slides
marp --images png --image-scale 2 slides.md
```

### 重新合成视频
```bash
cd ~/auto-edu-video/勾股定理_*/video
ffmpeg -y -f concat -safe 0 -i clips.txt -c copy new_lesson.mp4
```

### 提取音频
```bash
cd ~/auto-edu-video/勾股定理_*/audio
ffmpeg -i audio_1.mp3 -t 10 preview.mp3
```

## 常见问题

### Q1: 如何修改 PPT 内容？
**A:** 编辑 `slides/slides.md`，然后重新运行 Marp 渲染。

### Q2: 如何更换配音？
**A:** 修改 `lesson_converted.json` 中的 `voiceover` 字段，重新生成音频。

### Q3: 如何添加背景音乐？
**A:** 使用 FFmpeg 混合音频：
```bash
ffmpeg -i lesson.mp4 -i bgm.mp3 -c:v copy -c:a aac -b:a 192k \
  -filter_complex "[1:a]volume=0.3[bgm];[0:a][bgm]amix" output.mp4
```

## 更新日志

### 2026-03-15
- ✅ 统一输出目录到 `~/auto-edu-video/{主题}_{时间戳}/`
- ✅ 分类存储：slides/、images/、audio/、video/
- ✅ 保留所有中间文件，便于调试
- ✅ 自动生成 README.md 说明文档
- ✅ 保存两个版本教案（原始/转换后）

### 2026-03-14
- 初始版本发布
