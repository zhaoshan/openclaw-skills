# Amazon 商品数据爬取 Skill

## 快速开始

### 1. 安装依赖

```bash
cd ~/.openclaw/skills/amazon-scraper
pip3 install -r requirements.txt
python3 -m playwright install --with-deps chromium
```

### 2. 预先登录亚马逊

```bash
# 打开浏览器（需要手动登录）
open https://www.amazon.co.uk
# 登录你的亚马逊账号
```

### 3. 使用 Skill

**命令行方式：**
```bash
openclaw amazon-scraper --site UK --asin B0B8F146PQ
```

**对话方式：**
```
帮我爬取亚马逊 UK 站 B0B8F146PQ 的商品信息和评论
```

### 4. 查看结果

**输出文件：** `~/.openclaw/workspace/amazon-data/B0B8F146PQ.json`

## 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--site` | 站点代码（UK） | UK |
| `--asin` | 商品 ASIN | 必填 |
| `--max-reviews` | 每星级最大评论数 | 100 |

## 输出数据结构

```json
{
  "crawl_info": {
    "asin": "B0B8F146PQ",
    "site": "UK",
    "crawl_timestamp": "2026-03-12T17:00:00Z"
  },
  "product": {
    "title": "商品标题",
    "price": {"value": 29.99, "currency": "GBP"},
    "rating": {"average": 4.5, "count": 1234},
    "images": [],
    "features": []
  },
  "reviews": {
    "total_reviews": 1234,
    "rating_distribution": {"5_star": 800, "4_star": 300},
    "reviews": [...]
  }
}
```

## 注意事项

1. **必须先登录** - 在浏览器中手动登录亚马逊
2. **保持登录状态** - 会话会自动保存
3. **遵守使用条款** - 仅用于个人研究

---

**版本：** 1.0.0  
**创建日期：** 2026-03-12
