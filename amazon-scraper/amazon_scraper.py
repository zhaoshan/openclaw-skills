#!/usr/bin/env python3
"""
Amazon 商品数据爬取工具 v10 - 按星级比例智能分配爬取数量

优化内容：
1. 从 sessions 目录读取对应站点的 session storage state
2. 使用 playwright + chromium 爬取
3. 按星级比例分配爬取数量（每星级最多 100 条）
4. 用户可指定总评论数，默认 10 条
5. 根据各星级评论数量比例计算实际爬取数
"""

import json, random, asyncio, re, time, math
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Dict, List
from playwright.async_api import async_playwright, BrowserContext, Page
from bs4 import BeautifulSoup


class AmazonScraper:
    SITES_CONFIG = {
        'UK': {
            'domain': 'www.amazon.co.uk', 
            'currency': 'GBP', 
            'language': 'en_GB',
            'user_agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
        },
        'US': {
            'domain': 'www.amazon.com', 
            'currency': 'USD', 
            'language': 'en_US',
            'user_agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
        },
        'DE': {
            'domain': 'www.amazon.de', 
            'currency': 'EUR', 
            'language': 'de_DE',
            'user_agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
        },
        'JP': {
            'domain': 'www.amazon.co.jp', 
            'currency': 'JPY', 
            'language': 'ja_JP',
            'user_agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
        }
    }
    
    def __init__(self, workspace_path: str, site: str = 'UK'):
        self.workspace_path = Path(workspace_path)
        self.site = site
        self.config = self.SITES_CONFIG.get(site, self.SITES_CONFIG['UK'])
        self.data_dir = Path.home() / 'amazon-scraper' / self.site
        # sessions 目录：~/.openclaw/skills/amazon-scraper/sessions/{site}/
        self.sessions_dir = Path.home() / '.openclaw' / 'skills' / 'amazon-scraper' / 'sessions' / site
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
    
    async def init_browser(self):
        """初始化浏览器，从 sessions 目录加载 storage_state"""
        print("\n=== 初始化浏览器 ===")
        playwright = await async_playwright().start()
        storage_file = self.sessions_dir / 'storage_state.json'
        
        print(f"📂 会话目录：{self.sessions_dir}")
        print(f"📂 会话文件：{storage_file}")
        print(f"📂 会话文件存在：{storage_file.exists()}")
        
        if not storage_file.exists():
            print(f"❌ 会话文件不存在：{storage_file}")
            print(f"   请先保存登录会话到：{storage_file}")
            return False
        
        # 验证会话文件
        try:
            with open(storage_file, 'r', encoding='utf-8') as f:
                storage_data = json.load(f)
            
            cookies = storage_data.get('cookies', [])
            origins = storage_data.get('origins', [])
            print(f"✅ 会话包含 {len(cookies)} 个 cookies, {len(origins)} 个 origins")
            
            # 检查亚马逊相关的 cookies
            amazon_cookies = [c for c in cookies if 'amazon' in c.get('domain', '')]
            print(f"✅ 亚马逊相关 cookies: {len(amazon_cookies)} 个")
            for c in amazon_cookies[:3]:
                print(f"   - {c.get('name')}: {c.get('value')[:50]}... @ {c.get('domain')}")
        except Exception as e:
            print(f"❌ 会话文件读取失败：{e}")
            return False
        
        # 启动浏览器并加载 storage_state
        print(f"\n🚀 启动 Chromium (使用 storage_state)...")
        
        browser = await playwright.chromium.launch(
            headless=False,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage',
                '--no-sandbox',
                '--disable-web-security'
            ]
        )
        
        # 从 storage_state 创建 context
        self.context = await browser.new_context(
            storage_state=storage_file,
            user_agent=self.config['user_agent'],
            viewport={'width': 1920, 'height': 1080},
            locale=self.config['language'],
            timezone_id='Europe/London' if self.site == 'UK' else 'Asia/Tokyo' if self.site == 'JP' else 'Europe/Berlin' if self.site == 'DE' else 'America/New_York',
            bypass_csp=True,
            java_script_enabled=True
        )
        
        print(f"✅ 浏览器已启动，{len(self.context.pages)} 个页面")
        
        # 创建新页面
        self.page = await self.context.new_page()
        print(f"✅ 新页面已创建")
        
        # 访问亚马逊首页验证登录状态
        print(f"\n🌐 访问亚马逊首页...")
        await self.page.goto(f"https://{self.config['domain']}", wait_until='domcontentloaded', timeout=60000)
        await asyncio.sleep(5)
        
        # 截图验证
        screenshot_path = self.data_dir / 'homepage.png'
        await self.page.screenshot(path=str(screenshot_path))
        print(f"📸 首页截图已保存：{screenshot_path}")
        
        # 检查登录状态
        checks = await self.page.evaluate('''() => {
            const cookies = document.cookie;
            const navAccount = document.querySelector('#nav-link-accountList');
            const navSignin = document.querySelector('#nav-link-accountList-signin');
            const userDisplayName = document.querySelector('#nav-link-accountList-display-name');
            
            return {
                hasSessionCookie: cookies.includes('session-id') || cookies.includes('session-token'),
                hasNavAccount: !!navAccount,
                hasSignInLink: !!navSignin,
                hasUserDisplay: !!userDisplayName,
                pageTitle: document.title,
                currentUrl: window.location.href
            };
        }''')
        
        print(f"\n🔐 登录状态检查:")
        print(f"   Session Cookie: {'✅' if checks['hasSessionCookie'] else '❌'}")
        print(f"   导航账户链接：{'✅' if checks['hasNavAccount'] else '❌'}")
        print(f"   登录链接：{'✅' if checks['hasSignInLink'] else '❌'}")
        print(f"   用户显示名：{'✅' if checks['hasUserDisplay'] else '❌'}")
        
        is_logged_in = checks['hasSessionCookie'] and (checks['hasNavAccount'] or not checks['hasSignInLink'])
        print(f"\n{'✅ 已登录 - 可以开始爬取' if is_logged_in else '⚠️  可能未登录，但继续尝试'}")
        
        return True
    
    async def random_delay(self, min_s: float = 2.0, max_s: float = 4.0):
        """随机延迟，模拟人类行为"""
        delay = random.uniform(min_s, max_s)
        await asyncio.sleep(delay)
    
    def get_product_url(self, asin: str) -> str:
        return f"https://{self.config['domain']}/dp/{asin}"
    
    def get_reviews_url(self, asin: str, star_filter: Optional[str] = None, page: int = 1) -> str:
        base = f"https://{self.config['domain']}/product-reviews/{asin}"
        params = []
        if star_filter: params.append(f"filterByStar={star_filter}")
        if page > 1: params.append(f"pageNumber={page}")
        return base + "?" + "&".join(params) if params else base
    
    async def scrape_product(self, asin: str) -> Dict:
        """爬取商品详情"""
        url = self.get_product_url(asin)
        print(f"\n📦 访问商品页面：{url}")
        
        await self.page.goto(url, wait_until='domcontentloaded', timeout=60000)
        await self.random_delay(3, 5)
        
        # 截图
        screenshot_path = self.data_dir / f'{asin}_product.png'
        await self.page.screenshot(path=str(screenshot_path))
        print(f"📸 商品页面截图：{screenshot_path}")
        
        try:
            await self.page.wait_for_selector('#productTitle', timeout=10000)
        except:
            print("⚠️  等待商品标题超时，尝试滚动")
            await self.page.evaluate('window.scrollBy(0, 500)')
            await asyncio.sleep(3)
        
        soup = BeautifulSoup(await self.page.content(), 'html.parser')
        product = {
            'title': self._extract_title(soup),
            'price': self._extract_price(soup),
            'rating': self._extract_rating(soup),
            'availability': self._extract_availability(soup),
            'brand': self._extract_brand(soup),
            'images': await self._extract_images(),
            'features': self._extract_features(soup),
            'description': ''
        }
        print(f"✅ 商品标题：{product['title'][:60]}...")
        return product
    
    def _extract_title(self, soup: BeautifulSoup) -> str:
        elem = soup.select_one('#productTitle')
        return elem.get_text(strip=True) if elem else ''
    
    def _extract_price(self, soup: BeautifulSoup) -> Dict:
        price = {'value': 0, 'currency': self.config['currency'], 'original': None}
        elem = soup.select_one('.a-price .a-offscreen')
        if elem:
            text = elem.get_text()
            if self.site == 'UK':
                match = re.search(r'£([\d,]+\.\d+)', text)
            elif self.site == 'US':
                match = re.search(r'\$([\d,]+\.\d+)', text)
            elif self.site == 'DE':
                match = re.search(r'€([\d,]+[,\.\d]+)', text)
            elif self.site == 'JP':
                match = re.search(r'¥([\d,]+)', text)
            else:
                match = re.search(r'([\d,]+[,\.\d]+)', text)
            if match: 
                price['value'] = float(match.group(1).replace(',', ''))
        return price
    
    def _extract_rating(self, soup: BeautifulSoup) -> Dict:
        rating = {'average': 0, 'count': 0}
        elem = soup.select_one('#acrPopover')
        if elem:
            match = re.search(r'([\d.]+)', elem.get('title', ''))
            if match: rating['average'] = float(match.group(1))
        elem = soup.select_one('#acrCustomerReviewText')
        if elem:
            match = re.search(r'([\d,]+)', elem.get_text())
            if match: rating['count'] = int(match.group(1).replace(',', ''))
        return rating
    
    def _extract_availability(self, soup: BeautifulSoup) -> str:
        elem = soup.select_one('#availability span')
        return elem.get_text(strip=True) if elem else ''
    
    def _extract_brand(self, soup: BeautifulSoup) -> str:
        elem = soup.select_one('#bylineInfo')
        return elem.get_text(strip=True) if elem else ''
    
    async def _extract_images(self) -> List[str]:
        try:
            return await self.page.evaluate('''() => {
                const imgs = [];
                const main = document.querySelector('#imgTagWrapperId img');
                if (main && main.src) imgs.push(main.src);
                document.querySelectorAll('#imageBlock .a-button-thumbnail img').forEach(img => {
                    if (img.src && !imgs.includes(img.src)) imgs.push(img.src);
                });
                return imgs.slice(0, 10);
            }''')
        except: return []
    
    def _extract_features(self, soup: BeautifulSoup) -> List[str]:
        return [li.get_text(strip=True) for li in soup.select('#feature-bullets ul li') if li.get_text(strip=True)]
    
    def calculate_star_allocation(self, rating_distribution: Dict, total_reviews: int) -> Dict[str, int]:
        """
        根据星级分布比例计算各星级爬取数量
        
        规则：
        1. 每星级最多 100 条
        2. 按各星级实际占比分配
        3. 用户指定总数少于可爬取数时，按比例分配
        """
        print(f"\n=== 计算星级分配 ===")
        print(f"   评论分布：{rating_distribution}")
        print(f"   目标总数：{total_reviews}")
        
        # 标准化星级键名
        star_counts = {}
        for key, count in rating_distribution.items():
            if 'star' in key.lower() or key in ['all_stars']:
                # 提取星级数字
                match = re.search(r'(\d+)', key)
                if match:
                    star_num = match.group(1)
                    star_counts[star_num] = count
        
        print(f"   标准化分布：{star_counts}")
        
        if not star_counts:
            # 没有分布数据，平均分配
            print(f"   ⚠️  无分布数据，平均分配")
            per_star = min(100, math.ceil(total_reviews / 5))
            return {str(i): per_star for i in range(5, 0, -1)}
        
        total_available = sum(star_counts.values())
        allocation = {}
        
        # 计算各星级占比
        for star_num, count in star_counts.items():
            proportion = count / total_available if total_available > 0 else 0.2
            # 按占比分配，上限 100
            allocated = min(100, math.ceil(total_reviews * proportion))
            # 确保不超过实际可爬取数
            allocated = min(allocated, count)
            allocation[star_num] = allocated
            print(f"   {star_num}星级：占比{proportion:.1%}, 分配{allocated}条 (实际可爬{count}条)")
        
        # 调整总数，确保不超过用户指定数
        current_total = sum(allocation.values())
        if current_total > total_reviews:
            # 按比例缩减
            scale = total_reviews / current_total
            for star_num in allocation:
                allocation[star_num] = max(1, math.floor(allocation[star_num] * scale))
        
        # 确保至少每个星级有 1 条（如果有数据）
        for star_num in allocation:
            if star_counts.get(star_num, 0) > 0:
                allocation[star_num] = max(1, allocation[star_num])
        
        print(f"   最终分配：{allocation}")
        print(f"   实际总数：{sum(allocation.values())}")
        
        return allocation
    
    async def scrape_reviews_by_star(self, asin: str, star_num: str, max_count: int) -> List[Dict]:
        """爬取特定星级的评论"""
        print(f"\n  ⭐ 爬取{star_num}星级评论 (目标：{max_count}条)")
        
        reviews = []
        page_num = 1
        max_pages = 10  # 最多爬 10 页
        
        while len(reviews) < max_count and page_num <= max_pages:
            url = self.get_reviews_url(asin, star_filter=f"five_star" if star_num == "5" else 
                                            f"four_star" if star_num == "4" else
                                            f"three_star" if star_num == "3" else
                                            f"two_star" if star_num == "2" else
                                            f"one_star" if star_num == "1" else None,
                                      page=page_num)
            
            print(f"     第{page_num}页：{url[:80]}...")
            
            await self.page.goto(url, wait_until='domcontentloaded', timeout=60000)
            await self.random_delay(3, 5)
            await self.page.evaluate('window.scrollBy(0, document.body.scrollHeight)')
            await asyncio.sleep(2)
            
            # 提取评论
            reviews_data = await self.page.evaluate('''() => {
                const reviews = [];
                const elems = document.querySelectorAll('[data-hook="review"], .review');
                elems.forEach(elem => {
                    const titleElem = elem.querySelector('[data-hook="review-title"] span, .review-title');
                    const contentElem = elem.querySelector('[data-hook="review-body"] span, .review-text');
                    const authorElem = elem.querySelector('.a-profile-name');
                    const ratingElem = elem.querySelector('.a-icon-alt');
                    const dateElem = elem.querySelector('.review-date');
                    
                    reviews.push({
                        id: elem.id || '',
                        author: authorElem ? authorElem.textContent.trim() : '',
                        rating: ratingElem ? parseFloat(ratingElem.textContent) || 0 : 0,
                        title: titleElem ? titleElem.textContent.trim() : '',
                        content: contentElem ? contentElem.textContent.trim() : '',
                        date: dateElem ? dateElem.textContent.trim() : '',
                        verified: elem.textContent.includes('Verified Purchase'),
                        images: []
                    });
                });
                return reviews;
            }''')
            
            if not reviews_data:
                print(f"     ⚠️  无更多评论")
                break
            
            for r in reviews_data:
                if len(reviews) >= max_count:
                    break
                reviews.append(r)
            
            print(f"     ✅ 本批找到 {len(reviews_data)} 条，累计 {len(reviews)}/{max_count}")
            page_num += 1
        
        return reviews
    
    async def scrape_reviews(self, asin: str, total_reviews: int = 10) -> Dict:
        """
        爬取评论 - 按星级比例分配
        
        参数：
        - total_reviews: 用户指定的总评论数，默认 10 条
        """
        print("\n=== 爬取评论 ===")
        print(f"   目标总数：{total_reviews}条")
        
        # 先访问全部评论页面获取分布
        reviews_url = self.get_reviews_url(asin)
        print(f"📝 访问评论页面：{reviews_url}")
        
        await self.page.goto(reviews_url, wait_until='domcontentloaded', timeout=60000)
        await self.random_delay(5, 8)
        
        # 截图
        screenshot_path = self.data_dir / f'{asin}_reviews.png'
        await self.page.screenshot(path=str(screenshot_path))
        print(f"📸 评论页面截图：{screenshot_path}")
        
        # 获取评论分布
        soup = BeautifulSoup(await self.page.content(), 'html.parser')
        dist = {}
        for row in soup.select('.a-histogram-row'):
            label = row.select_one('.a-label')
            count = row.select_one('.a-size-base')
            if label and count:
                match = re.search(r'([\d,]+)', count.get_text())
                if match:
                    dist[label.get_text(strip=True).lower().replace(' ', '_')] = int(match.group(1).replace(',', ''))
        
        print(f"   评论分布：{dist}")
        if not dist:
            dist = {'all_stars': 100}
        
        # 计算各星级分配数量
        allocation = self.calculate_star_allocation(dist, total_reviews)
        
        # 按分配爬取各星级评论
        all_reviews = []
        for star_num, max_count in allocation.items():
            if max_count <= 0:
                continue
            star_reviews = await self.scrape_reviews_by_star(asin, star_num, max_count)
            all_reviews.extend(star_reviews)
            await self.random_delay(2, 3)  # 星级间切换延迟
        
        print(f"\n✅ 评论爬取完成：共{len(all_reviews)}条")
        
        return {
            'total_reviews': sum(dist.values()),
            'rating_distribution': dist,
            'allocation': allocation,
            'crawled_count': len(all_reviews),
            'reviews': all_reviews
        }
    
    async def close(self):
        print("\n🔒 关闭浏览器...")
        if self.context:
            await self.context.close()
    
    async def scrape(self, asin: str, total_reviews: int = 10) -> Dict:
        """主爬取流程"""
        result = {
            'crawl_info': {
                'asin': asin,
                'site': self.site,
                'crawl_timestamp': datetime.now(timezone.utc).isoformat(),
                'product_url': self.get_product_url(asin),
                'reviews_url': self.get_reviews_url(asin),
                'user_agent': self.config['user_agent']
            }
        }
        
        if not await self.init_browser():
            print("❌ 浏览器初始化失败")
            return result
        
        try:
            print(f"\n=== 爬取商品详情：{asin} ===")
            result['product'] = await self.scrape_product(asin)
            
            print(f"\n=== 爬取评论：{asin} ===")
            result['reviews'] = await self.scrape_reviews(asin, total_reviews)
            
            # 保存数据
            output = self.data_dir / f'{asin}.json'
            with open(output, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            print(f"\n✅ 数据已保存：{output}")
            
            # 生成摘要报告
            self._generate_report(result)
            
            return result
        finally:
            await self.close()
    
    def _generate_report(self, result: Dict):
        """生成爬取报告"""
        report_path = self.data_dir / f'{result["crawl_info"]["asin"]}_report.md'
        
        product = result.get('product', {})
        reviews = result.get('reviews', {})
        
        md = f"""# {product.get('title', 'Unknown')} - 爬取报告

## 基本信息

- **ASIN**: {result['crawl_info']['asin']}
- **站点**: {result['crawl_info']['site']}
- **爬取时间**: {result['crawl_info']['crawl_timestamp']}
- **商品链接**: [{result['crawl_info']['product_url']}]({result['crawl_info']['product_url']})

## 商品数据

- **标题**: {product.get('title', '')}
- **价格**: {product.get('price', {}).get('value', 0)} {product.get('price', {}).get('currency', '')}
- **评分**: {product.get('rating', {}).get('average', 0)} / 5
- **评论数**: {product.get('rating', {}).get('count', 0)}
- **品牌**: {product.get('brand', '')}
- **库存**: {product.get('availability', '')}

## 评论数据

- **总评论数**: {reviews.get('total_reviews', 0)}
- **实际爬取**: {reviews.get('crawled_count', 0)}条
- **星级分布**:
"""
        dist = reviews.get('rating_distribution', {})
        for key, val in dist.items():
            md += f"  - {key}: {val}\n"
        
        md += f"\n- **爬取分配**:\n"
        alloc = reviews.get('allocation', {})
        for star, count in alloc.items():
            md += f"  - {star}星级：{count}条\n"
        
        md += f"""
## 文件列表

- 商品数据：`{result['crawl_info']['asin']}.json`
- 商品截图：`{result['crawl_info']['asin']}_product.png`
- 评论截图：`{result['crawl_info']['asin']}_reviews.png`
"""
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(md)
        print(f"📄 报告已生成：{report_path}")


async def main():
    import argparse
    parser = argparse.ArgumentParser(description='Amazon 商品数据爬取工具')
    parser.add_argument('--site', default='UK', help='站点：UK, US, DE, JP')
    parser.add_argument('--asin', required=True, help='商品 ASIN')
    parser.add_argument('--reviews', type=int, default=10, help='爬取评论总数（默认 10 条）')
    args = parser.parse_args()
    
    scraper = AmazonScraper(str(Path.home() / '.openclaw' / 'workspace'), args.site)
    result = await scraper.scrape(args.asin, args.reviews)
    print(f"\n{'='*60}")
    print(f"爬取完成！")
    print(f"  商品：{result['product']['title'][:50]}...")
    print(f"  评论：{result['reviews']['crawled_count']}条")
    print(f"  数据：{scraper.data_dir / args.asin}.json")


if __name__ == '__main__':
    asyncio.run(main())
