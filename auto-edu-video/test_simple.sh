#!/bin/bash
# 简单测试脚本

echo "🧪 Auto-Edu-Video 依赖检查..."

# 检查 Python
if command -v python3 &> /dev/null; then
    echo "✅ Python3: $(python3 --version)"
else
    echo "❌ Python3 未安装"
    exit 1
fi

# 检查 FFmpeg
if command -v ffmpeg &> /dev/null; then
    echo "✅ FFmpeg: $(ffmpeg -version | head -1)"
else
    echo "❌ FFmpeg 未安装，请运行：brew install ffmpeg"
fi

# 检查 Marp
if command -v marp &> /dev/null; then
    echo "✅ Marp: $(marp --version | head -1)"
else
    echo "⚠️ Marp 未安装，请运行：brew install marp-cli"
fi

# 检查 Python 依赖
echo ""
echo "📦 检查 Python 依赖..."
pip3 install -r requirements.txt -q

echo ""
echo "✅ 检查完成！"
echo ""
echo "使用示例:"
echo '  auto-edu-video --topic "勾股定理" --audience "初中生"'
