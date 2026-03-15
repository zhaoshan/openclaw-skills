#!/bin/bash
# Amazon Scraper 启动脚本

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# 检查依赖
if ! command -v python3 &> /dev/null; then
    echo "错误：需要 Python3"
    exit 1
fi

# 安装依赖
pip3 install -r requirements.txt -q
python3 -m playwright install --with-deps chromium -q

# 运行爬取
python3 amazon_scraper.py "$@"
