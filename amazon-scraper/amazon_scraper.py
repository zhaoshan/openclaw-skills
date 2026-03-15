#!/usr/bin/env python3
"""Amazon 商品数据爬取工具 v9 - 修复 storage_state 加载逻辑"""

import json, random, asyncio, re, time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Dict, List
from playwright.async_api import async_playwright, BrowserContext, Page
from bs4 import BeautifulSoup


class AmazonScraper:
    SITES_CONFIG = {
        'UK': {
            'domain': 'www.amazon.co.uk', 'currency': 'GBP', 'language': 'en_GB',
            'user_agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
    }
    
    def __init__(self, workspace_path: str, site: str = 'UK'):
        self.workspace_path = Path(workspace_path)
        self.site = site
        self.config = self.SITES_CONFIG.get(site, self.SITES_CONFIG['UK'])
        self.data_dir = Path.home() / 'amazon-scraper' / self.site
        self.sessions_dir = Path.home() / '.openclaw' / 'skills' / 'amazon-scraper' / 'sessions' / site
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
    
    async def init_browser(self):
        print("\n=== 初始化浏览器 ===")
        playwright = await async_playwright().start()
        storage_file = self.sessions_dir / 'storage_state.json'
        user_data_dir = self.sessions_dir / 'user-data'
        
        print(f"📂 会话文件：{storage_file}")
        print(f"📂 用户数据目录：{user_data_dir}")
        print(f"📂 会话文件存在：{storage_file.exists()}")
        print(f"📂 用户数据目录存在：{user_data_dir.exists()}")
        
        if not storage_file.exists():
            print(f"❌ 会话文件不存在：{storage_file}")
            return False
        
        # 验证会话文件
        with open(storage_file, 'r', encoding='utf-8') as f:
            storage_data = json.load(f)
        
        cookies = storage_data.get('cookies', [])
        origins = storage_data.get('origins', [])
        print(f"✅ 会话包含 {len(cookies)} 个 cookies, {len(origins)} 个 origins")
        
        # 检查亚马逊相关的 cookies
        amazon_cookies = [c for c in cookies if 'amazon' in c.get('domain', '')]
        print(f"✅ 亚马逊相关 cookies: {len(amazon_cookies)} 个")
        for c in amazon_cookies[:5]:
            print(f"   - {c.get('name')}: {c.get('value')[:50]}... @ {c.get('domain')}")
        
        # 关键修复：使用 storage_state 启动浏览器
        print(f"\n🚀 启动 Chromium (使用 storage_state)...")
        
        # 方案 1：直接使用 storage_state（推荐）
        browser = await playwright.chromium.launch(
            headless=False,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage',
                '--no-sandbox'
            ]
        )
        
        # 从 storage_state 创建 context
        self.context = await browser.new_context(
            storage_state=storage_file,  # ← 关键：加载保存的会话
            user_agent=self.config['user_agent'],
            viewport={'width': 1920, 'height': 1080},
            locale=self.config['language'],
            timezone_id='Europe/London',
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
        await asyncio.sleep(5)  # 等待页面完全加载
        
        # 截图验证
        screenshot_path = self.data_dir / 'homepage.png'
        await self.page.screenshot(path=str(screenshot_path))
        print(f"📸 首页截图已保存：{screenshot_path}")
        
        # 检查多种登录状态指标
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
        print(f"   页面标题：{checks['pageTitle'][:50]}...")
        print(f"   当前 URL: {checks['currentUrl'][:80]}...")
        
        # 判断是否真正登录
        is_logged_in = checks['hasSessionCookie'] and (checks['hasNavAccount'] or not checks['hasSignInLink'])
        print(f"\n{'✅ 已登录' if is_logged_in else '⚠️  可能未登录，但继续尝试'}")
        
        return True
    
    async def random_delay(self, min_s: float = 2.0, max_s: float = 4.0):
        delay = random.uniform(min_s, max_s)
        print(f"⏳ 等待 {delay:.1f} 秒...")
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
        url = self.get_product_url(asin)
        print(f"\n📦 访问商品页面：{url}")
        
        # 在当前页面直接导航（保持登录状态）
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
            match = re.search(r'£([\d,]+\.\d+)', elem.get_text())
            if match: price['value'] = float(match.group(1).replace(',', ''))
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
    
    async def scrape_reviews(self, asin: str, max_reviews: int = 100) -> Dict:
        print("\n=== 爬取评论 ===")
        reviews_url = self.get_reviews_url(asin)
        print(f"📝 访问评论页面：{reviews_url}")
        
        # 在当前页面直接导航
        await self.page.goto(reviews_url, wait_until='domcontentloaded', timeout=60000)
        await self.random_delay(5, 8)  # 评论页面需要更长时间加载
        
        # 截图验证
        screenshot_path = self.data_dir / f'{asin}_reviews.png'
        await self.page.screenshot(path=str(screenshot_path))
        print(f"📸 评论页面截图：{screenshot_path}")
        
        # 检查页面 URL 是否正确
        current_url = self.page.url
        print(f"🔗 当前 URL: {current_url[:100]}...")
        
        # 检查登录状态
        login_check = await self.page.evaluate('''() => {
            return {
                hasSession: document.cookie.includes('session-id'),
                url: window.location.href,
                title: document.title
            };
        }''')
        print(f"🔐 评论页面登录状态：{'✅' if login_check['hasSession'] else '❌'}")
        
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
        
        print(f"评论分布：{dist}")
        if not dist: dist = {'all_stars': 100}
        
        # 爬取评论
        all_reviews = []
        target = min(max_reviews, sum(dist.values()) if dist else max_reviews)
        print(f"目标爬取：{target}条评论")
        
        page_num = 1
        while len(all_reviews) < target and page_num <= 15:
            url = self.get_reviews_url(asin, None, page_num)
            print(f"\n📄 爬取第{page_num}页：{url[:80]}...")
            
            await self.page.goto(url, wait_until='domcontentloaded', timeout=60000)
            await self.random_delay(3, 5)
            await self.page.evaluate('window.scrollBy(0, document.body.scrollHeight)')
            await asyncio.sleep(3)
            
            # 使用 JavaScript 提取评论
            reviews_data = await self.page.evaluate('''() => {
                const reviews = [];
                const elems = document.querySelectorAll('[data-hook="review"], .review');
                console.log(`找到 ${elems.length} 个评论元素`);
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
            
            print(f"  ✅ 找到 {len(reviews_data)} 条评论")
            
            if not reviews_data:
                print(f"  ⚠️  未找到评论，保存 HTML 调试")
                html_path = self.data_dir / f'reviews_page{page_num}.html'
                with open(html_path, 'w', encoding='utf-8') as f:
                    f.write(await self.page.content())
                print(f"  📄 HTML: {html_path}")
                break
            
            for r in reviews_data:
                if len(all_reviews) >= target: break
                all_reviews.append(r)
                print(f"    ✅ {r['title'][:50]}... ({r['rating']}星)")
            
            page_num += 1
        
        return {'total_reviews': sum(dist.values()), 'rating_distribution': dist, 'reviews': all_reviews}
    
    async def close(self):
        print("\n🔒 关闭浏览器...")
        if self.context: await self.context.close()
    
    async def scrape(self, asin: str, max_reviews: int = 100) -> Dict:
        result = {
            'crawl_info': {
                'asin': asin, 'site': self.site,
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
            result['reviews'] = await self.scrape_reviews(asin, max_reviews)
            
            output = self.data_dir / f'{asin}.json'
            with open(output, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            print(f"\n✅ 数据已保存：{output}")
            
            return result
        finally:
            await self.close()


async def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--site', default='UK')
    parser.add_argument('--asin', required=True)
    parser.add_argument('--max-reviews', type=int, default=20)
    args = parser.parse_args()
    
    scraper = AmazonScraper(str(Path.home() / '.openclaw' / 'workspace'), args.site)
    result = await scraper.scrape(args.asin, args.max_reviews)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    asyncio.run(main())
