# Amazon 商品数据爬取 Skill

自动化爬取亚马逊商品详情和评论数据 - 基于 Playwright + Chromium，按星级比例智能分配爬取数量

## 触发方式

```bash
amazon-scraper --site UK --asin B0B8F146PQ
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--site` | ❌ | 亚马逊站点：UK, US, DE, JP（默认 UK） |
| `--asin` | ✅ | 商品 ASIN |
| `--reviews` | ❌ | 爬取评论总数（默认 10 条） |

## 工作流程

1. **读取会话** → 从 `sessions/{site}/storage_state.json` 加载登录状态
2. **启动浏览器** → Playwright + Chromium，加载 storage_state
3. **验证登录** → 访问亚马逊首页，检查 session cookie
4. **爬取商品** → 商品详情页截图 + 数据提取
5. **获取分布** → 读取评论星级分布数据
6. **智能分配** → 按星级比例计算各星级爬取数量
7. **爬取评论** → 按分配数量分星级爬取
8. **保存数据** → JSON 数据 + 截图 + Markdown 报告

## 依赖

- Python 3.9+
- Playwright
- BeautifulSoup4
- Chromium（通过 `playwright install` 安装）

## 输出

**存储位置：** `~/amazon-scraper/{SITE}/`

每个商品独立文件：
```
~/amazon-scraper/UK/
├── B0B8F146PQ.json           # 商品 + 评论数据
├── B0B8F146PQ_product.png    # 商品页面截图
├── B0B8F146PQ_reviews.png    # 评论页面截图
└── B0B8F146PQ_report.md      # 爬取报告
```

## 使用示例

```bash
cd ~/.openclaw/skills/amazon-scraper

# 爬取 UK 站点商品，默认 10 条评论
python3 amazon_scraper.py --site UK --asin B0B8F146PQ

# 爬取 100 条评论
python3 amazon_scraper.py --site UK --asin B0B8F146PQ --reviews 100

# 爬取 US 站点商品
python3 amazon_scraper.py --site US --asin B08N5WRWNW
```

## 核心特性

### 1. 会话管理

**会话文件位置：**
```
~/.openclaw/skills/amazon-scraper/sessions/{site}/storage_state.json
```

**会话保存流程：**
1. 使用 Playwright 登录亚马逊
2. 调用 `context.storage_state()` 保存
3. 文件保存到对应站点目录

**会话验证：**
- 自动检查 session-id/session-token cookies
- 检查导航栏账户链接
- 截图验证登录状态

### 2. 星级比例智能分配

**分配规则：**

1. **每星级上限**：最多 100 条/星级
2. **按占比分配**：根据各星级实际评论数量比例分配
3. **用户指定优先**：用户指定总数少于可爬取数时，按比例分配

**示例计算：**

假设商品评论分布如下：
- 5 星：600 条（60%）
- 4 星：200 条（20%）
- 3 星：100 条（10%）
- 2 星：50 条（5%）
- 1 星：50 条（5%）

**用户指定爬取 100 条时：**
```
5 星：min(100, 600*60%) = 60 条
4 星：min(100, 200*20%) = 40 条
3 星：min(100, 100*10%) = 10 条
2 星：min(100, 50*5%) = 5 条
1 星：min(100, 50*5%) = 5 条
总计：120 条 → 调整为 100 条（按比例缩减）
```

**用户未指定时（默认 10 条）：**
```
5 星：min(100, 10*60%) = 6 条
4 星：min(100, 10*20%) = 2 条
3 星：min(100, 10*10%) = 1 条
2 星：min(100, 10*5%) = 1 条
1 星：min(100, 10*5%) = 1 条
总计：11 条
```

### 3. 多站点支持

| 站点 | 代码 | 域名 | 时区 |
|------|------|------|------|
| 英国 | UK | www.amazon.co.uk | Europe/London |
| 美国 | US | www.amazon.com | America/New_York |
| 德国 | DE | www.amazon.de | Europe/Berlin |
| 日本 | JP | www.amazon.co.jp | Asia/Tokyo |

### 4. 数据输出

**JSON 数据结构：**
```json
{
  "crawl_info": {
    "asin": "B0B8F146PQ",
    "site": "UK",
    "crawl_timestamp": "2026-03-15T18:00:00+00:00",
    "product_url": "https://www.amazon.co.uk/dp/B0B8F146PQ",
    "reviews_url": "https://www.amazon.co.uk/product-reviews/B0B8F146PQ"
  },
  "product": {
    "title": "...",
    "price": {"value": 99.99, "currency": "GBP"},
    "rating": {"average": 4.5, "count": 1234},
    "brand": "...",
    "availability": "...",
    "images": [...],
    "features": [...]
  },
  "reviews": {
    "total_reviews": 1000,
    "rating_distribution": {"five_star": 600, "four_star": 200, ...},
    "allocation": {"5": 60, "4": 40, "3": 10, "2": 5, "1": 5},
    "crawled_count": 100,
    "reviews": [...]
  }
}
```

**Markdown 报告：**
- 商品基本信息
- 价格、评分、品牌
- 评论分布和爬取分配
- 文件列表

## 会话设置

### 首次使用 - 保存会话

**方法 1：使用浏览器插件**

1. 安装 OpenClaw Browser Relay
2. 访问亚马逊站点并登录
3. 导出 storage_state.json
4. 保存到 `~/.openclaw/skills/amazon-scraper/sessions/{site}/`

**方法 2：使用 Playwright 脚本**

```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    context = browser.new_context()
    page = context.new_page()
    
    # 手动登录
    page.goto("https://www.amazon.co.uk")
    input("登录后按回车...")
    
    # 保存会话
    storage = context.storage_state()
    with open("storage_state.json", "w") as f:
        json.dump(storage, f)
    
    browser.close()
```

### 验证会话

```bash
# 检查会话文件
ls -la ~/.openclaw/skills/amazon-scraper/sessions/UK/

# 验证 JSON 格式
python3 -c "import json; json.load(open('~/.openclaw/skills/amazon-scraper/sessions/UK/storage_state.json'))"

# 测试爬取
python3 amazon_scraper.py --site UK --asin B0B8F146PQ --reviews 5
```

## 调试技巧

### 查看日志输出

运行时会输出详细日志：
- 会话文件加载情况
- cookies 验证信息
- 登录状态检查
- 各星级分配计算
- 每页爬取进度

### 检查截图

每个步骤都会截图：
- `homepage.png` - 首页验证登录
- `{asin}_product.png` - 商品页面
- `{asin}_reviews.png` - 评论页面

### 查看 HTML 源码

如遇爬取失败，检查页面 HTML：
```bash
open ~/amazon-scraper/UK/{asin}_product.png
```

## 常见问题

### Q1: 会话文件不存在？
**A:** 先登录亚马逊并保存 storage_state.json 到对应站点目录。

### Q2: 爬取时提示未登录？
**A:** 会话文件可能过期，重新登录并保存新会话。

### Q3: 评论爬取数量为 0？
**A:** 检查评论页面 URL 是否正确，或尝试手动访问验证。

### Q4: 如何增加爬取数量？
**A:** 使用 `--reviews` 参数指定，如 `--reviews 500`。

### Q5: 如何只爬取特定星级？
**A:** 当前版本按占比自动分配，如需特定星级可修改代码中的 `allocation` 逻辑。

## 更新日志

### 2026-03-15 v10
- ✅ 从 sessions 目录读取对应站点 storage_state
- ✅ 使用 Playwright + Chromium 爬取
- ✅ 按星级比例智能分配爬取数量
- ✅ 每星级最多 100 条上限
- ✅ 用户指定总数默认 10 条
- ✅ 根据各星级占比计算实际爬取数
- ✅ 生成 Markdown 爬取报告
- ✅ 支持 UK/US/DE/JP 多站点

### 2026-03-12 v9
- 初始版本发布
