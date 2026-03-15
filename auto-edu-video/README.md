# Auto-Edu-Video 自动化教学视频制作工具

将数学/物理知识点自动转换为完整的教学视频（MP4）。

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 确保已安装
# - marp-cli: brew install marp-cli
# - ffmpeg: brew install ffmpeg

# 运行
auto-edu-video --topic "勾股定理" --audience "初中生"
```

## 完整参数

```bash
auto-edu-video \
  --topic "牛顿第二定律" \
  --audience "高中生" \
  --output "./videos" \
  --voice "zh-CN-YunxiNeural" \
  --config "./config.yaml"
```

## 输出示例

```
output/
└── lesson_20260314_150000.mp4  # 最终视频
```

## 自定义配置

编辑 `config.yaml` 调整：
- LLM 模型选择
- TTS 语音
- 幻灯片样式
- 视频质量

## 支持的 TTS 语音

Edge TTS 中文语音：
- `zh-CN-YunxiNeural` (男声)
- `zh-CN-XiaoxiaoNeural` (女声)
- `zh-CN-YunjianNeural` (体育解说)

## 故障排除

**Marp 未找到**
```bash
brew install marp-cli
```

**FFmpeg 未找到**
```bash
brew install ffmpeg
```

**LLM 调用失败**
- 检查 API Key 配置
- 使用备用脚本（自动生成简单内容）
