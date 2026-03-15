---
name: amazon-scraper
description: "爬取亚马逊商品详情和评论数据。支持按星级比例爬取评论，保存为 JSON 格式。使用：amazon-scraper --site UK --asin B0B8F146PQ"
metadata:
  version: 1.0.0
  author: OpenClaw User
  created: 2026-03-12
---

# Amazon 商品数据爬取 Skill

## 使用方法

```bash
openclaw amazon-scraper --site UK --asin B0B8F146PQ
```

## 前置要求

1. **Python 依赖**
   ```bash
   pip install playwright beautifulsoup4
   playwright install
   ```

2. **预先登录**
   - 打开 OpenClaw 管理的浏览器
   - 访问 https://www.amazon.co.uk
   - 登录账号

## 输出数据

**存储位置：** `~/amazon-scraper/{SITE}/{ASIN}.json`

## 评论爬取策略

按星级比例智能爬取（上限 100 条/星级）

---

**版本：** 1.0.0  
**最后更新：** 2026-03-12
