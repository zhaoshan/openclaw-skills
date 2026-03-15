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
| `--output` | ❌ | 输出目录（默认 `./output`） |
| `--voice` | ❌ | TTS 语音（默认 `zh-CN-YunxiNeural`） |
| `--bgm` | ❌ | 背景音乐文件路径（可选） |

## 工作流程

1. **教案生成** → LLM 生成结构化 JSON 脚本
2. **幻灯片渲染** → Markdown + Marp → PNG 图片
3. **语音合成** → Edge TTS → MP3 音频
4. **视频合成** → FFmpeg 拼接 → 最终 MP4
5. **交付清理** → 输出文件 + 清理中间产物

## 依赖

- Python 3.9+
- `marp-cli`（幻灯片渲染）
- `ffmpeg`（视频合成）
- `edge-tts`（语音合成）

## 输出

- `output/{topic}_{timestamp}.mp4` - 最终教学视频
