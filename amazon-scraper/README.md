# Amazon 商品数据爬取工具

基于 Playwright + Chromium 的亚马逊商品和评论数据爬取工具。

## ⚠️ 重要提示

**使用前必须完成会话配置！**

本工具需要预先登录亚马逊并保存会话文件，否则无法爬取数据。

---

## 快速开始

### 步骤 1：保存登录会话

```bash
cd ~/.openclaw/skills/amazon-scraper

# 为 UK 站点保存会话
python3 save_session.py --site UK

# 为 US 站点保存会话
python3 save_session.py --site US
```

运行后会打开浏览器，**手动登录亚马逊**后按回车保存会话。

### 步骤 2：开始爬取

```bash
# 爬取商品和评论（默认 10 条）
python3 amazon_scraper.py --site UK --asin B0B8F146PQ

# 爬取 100 条评论
python3 amazon_scraper.py --site UK --asin B0B8F146PQ --reviews 100
```

---

## 会话文件配置

### 文件位置

```
~/.openclaw/skills/amazon-scraper/sessions/{site}/storage_state.json
```

每个站点需要独立的会话文件：
```
sessions/
├── UK/
│   └── storage_state.json    # 英国站会话
├── US/
│   └── storage_state.json    # 美国站会话
├── DE/
│   └── storage_state.json    # 德国站会话
└── JP/
    └── storage_state.json    # 日本站会话
```

### ⚠️ User-Agent 要求

**会话文件必须使用特定 User-Agent 创建！**

本工具使用的 User-Agent：
```
Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36
```

**为什么重要：**
- 亚马逊会验证 User-Agent 与会话的一致性
- User-Agent 不匹配会导致会话失效
- 必须使用 `save_session.py` 脚本保存会话（会自动使用正确的 UA）

### 验证会话

```bash
# 检查文件存在
ls -la ~/.openclaw/skills/amazon-scraper/sessions/UK/storage_state.json

# 验证 JSON 格式
python3 -c "import json; json.load(open('~/.openclaw/skills/amazon-scraper/sessions/UK/storage_state.json'))"

# 查看会话信息
python3 -c "
import json
with open('~/.openclaw/skills/amazon-scraper/sessions/UK/storage_state.json') as f:
    d = json.load(f)
    print(f'Cookies: {len(d.get(\"cookies\", []))}')
    print(f'Origins: {len(d.get(\"origins\", []))}')
    amazon = [c for c in d['cookies'] if 'amazon' in c.get('domain', '')]
    print(f'亚马逊 Cookies: {len(amazon)}')
"
```

---

## 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--site` | 亚马逊站点（UK/US/DE/JP） | UK |
| `--asin` | 商品 ASIN（必填） | - |
| `--reviews` | 爬取评论总数 | 10 |

---

## 输出文件

**存储位置：** `~/amazon-scraper/{SITE}/`

```
~/amazon-scraper/UK/B0B8F146PQ/
├── B0B8F146PQ.json           # 完整数据（JSON）
├── B0B8F146PQ_product.png    # 商品页面截图
├── B0B8F146PQ_reviews.png    # 评论页面截图
└── B0B8F146PQ_report.md      # 爬取报告（Markdown）
```

### JSON 数据结构

```json
{
  "crawl_info": {
    "asin": "B0B8F146PQ",
    "site": "UK",
    "crawl_timestamp": "2026-03-15T18:00:00+00:00",
    "product_url": "...",
    "reviews_url": "..."
  },
  "product": {
    "title": "...",
    "price": {"value": 99.99, "currency": "GBP"},
    "rating": {"average": 4.5, "count": 1234},
    "brand": "...",
    "images": [...]
  },
  "reviews": {
    "total_reviews": 1000,
    "rating_distribution": {...},
    "allocation": {"5": 60, "4": 40, "3": 10, "2": 5, "1": 5},
    "crawled_count": 100,
    "reviews": [...]
  }
}
```

---

## 评论爬取策略

### 智能分配规则

1. **每星级上限**：最多 100 条/星级
2. **按占比分配**：根据各星级实际评论数比例
3. **用户指定优先**：`--reviews` 参数指定总数

### 示例

假设评论分布：5 星 60%、4 星 20%、3 星 10%、2 星 5%、1 星 5%

| 用户指定 | 5 星 | 4 星 | 3 星 | 2 星 | 1 星 | 总计 |
|---------|-----|-----|-----|-----|-----|------|
| 10 条 | 6 | 2 | 1 | 1 | 1 | 11 |
| 50 条 | 30 | 10 | 5 | 3 | 2 | 50 |
| 100 条 | 60 | 20 | 10 | 5 | 5 | 100 |

---

## 故障排查

### 会话文件不存在

```
❌ 会话文件不存在：/Users/xxx/sessions/UK/storage_state.json
```

**解决：** 运行 `python3 save_session.py --site UK` 保存会话。

### 爬取时提示未登录

```
⚠️  可能未登录，但继续尝试
```

**解决：** 会话可能过期，重新运行 `save_session.py` 保存新会话。

### 评论数量为 0

**可能原因：**
- ASIN 错误或商品无评论
- 评论页面加载失败
- 需要验证码

**解决：** 检查 ASIN，手动访问评论页面验证。

### 会话文件 JSON 格式错误

```
json.decoder.JSONDecodeError: ...
```

**解决：** 删除损坏的文件，重新运行 `save_session.py`。

---

## 支持站点

| 站点 | 代码 | 域名 |
|------|------|------|
| 英国 | UK | www.amazon.co.uk |
| 美国 | US | www.amazon.com |
| 德国 | DE | www.amazon.de |
| 日本 | JP | www.amazon.co.jp |

---

## 依赖安装

```bash
# 安装依赖
pip install playwright beautifulsoup4

# 安装 Chromium
playwright install chromium
```

---

## 相关文档

- [SKILL.md](SKILL.md) - 技能快速参考
- [SAVE_SESSION.md](SAVE_SESSION.md) - 会话保存详细指南
- [SESSION_SETUP.md](SESSION_SETUP.md) - 会话配置说明
