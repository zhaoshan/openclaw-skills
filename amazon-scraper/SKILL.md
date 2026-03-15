# Amazon 商品数据爬取 Skill

自动化爬取亚马逊商品详情和评论数据 - 基于 Playwright + Chromium

## 快速开始

```bash
amazon-scraper --site UK --asin B0B8F146PQ --reviews 50
```

## 参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--site` | ❌ | 站点：UK, US, DE, JP（默认 UK） |
| `--asin` | ✅ | 商品 ASIN |
| `--reviews` | ❌ | 爬取评论总数（默认 10 条） |

## 前置条件 ⚠️

**必须先保存登录会话！**

```bash
# 1. 保存会话（每个站点只需一次）
python3 save_session.py --site UK

# 2. 验证会话
ls -la ~/.openclaw/skills/amazon-scraper/sessions/UK/storage_state.json
```

## 输出

**存储位置：** `~/amazon-scraper/{SITE}/`

```
~/amazon-scraper/UK/
├── B0B8F146PQ.json           # 商品 + 评论数据
├── B0B8F146PQ_product.png    # 商品页面截图
├── B0B8F146PQ_reviews.png    # 评论页面截图
└── B0B8F146PQ_report.md      # 爬取报告
```

## 核心特性

### 1. 会话管理
- 从 `sessions/{site}/storage_state.json` 加载登录状态
- 支持 UK/US/DE/JP 四个站点
- 启动时自动验证 session cookies

### 2. 智能评论分配
- 按星级比例自动分配爬取数量
- 每星级最多 100 条
- 用户未指定时默认 10 条

### 3. 数据输出
- JSON 格式：完整商品 + 评论数据
- Markdown 报告：摘要和文件列表
- 截图：商品页 + 评论页

## 使用示例

```bash
cd ~/.openclaw/skills/amazon-scraper

# 爬取 UK 商品，默认 10 条评论
python3 amazon_scraper.py --site UK --asin B0B8F146PQ

# 爬取 100 条评论
python3 amazon_scraper.py --site UK --asin B0B8F146PQ --reviews 100

# 爬取 US 商品
python3 amazon_scraper.py --site US --asin B08N5WRWNW
```

## 故障排查

| 问题 | 解决方案 |
|------|---------|
| 会话文件不存在 | 运行 `save_session.py --site UK` |
| 爬取时提示未登录 | 会话过期，重新保存 |
| 评论数量为 0 | 检查 ASIN 是否正确 |

---

**详细文档：** 查看 [README.md](README.md)
