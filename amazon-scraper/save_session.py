#!/usr/bin/env python3
"""
保存亚马逊登录会话到 storage_state.json

使用方法：
1. 运行脚本：python3 save_session.py --site UK
2. 浏览器打开，手动登录亚马逊
3. 登录后按回车保存会话
"""

import json, asyncio
from pathlib import Path
from playwright.async_api import async_playwright


async def save_session(site: str = 'UK'):
    SITES_CONFIG = {
        'UK': {'domain': 'www.amazon.co.uk', 'timezone': 'Europe/London'},
        'US': {'domain': 'www.amazon.com', 'timezone': 'America/New_York'},
        'DE': {'domain': 'www.amazon.de', 'timezone': 'Europe/Berlin'},
        'JP': {'domain': 'www.amazon.co.jp', 'timezone': 'Asia/Tokyo'}
    }
    
    config = SITES_CONFIG.get(site, SITES_CONFIG['UK'])
    sessions_dir = Path.home() / '.openclaw' / 'skills' / 'amazon-scraper' / 'sessions' / site
    sessions_dir.mkdir(parents=True, exist_ok=True)
    storage_file = sessions_dir / 'storage_state.json'
    
    print(f"\n🌐 亚马逊会话保存工具 - {site}站点")
    print(f"📂 保存路径：{storage_file}")
    print(f"\n步骤：")
    print(f"1. 浏览器将打开亚马逊登录页面")
    print(f"2. 完成登录（可能需要验证码）")
    print(f"3. 看到亚马逊首页后，在终端按回车保存会话")
    print(f"\n按回车继续...")
    input()
    
    print("\n🚀 启动浏览器...")
    playwright = await async_playwright().start()
    
    browser = await playwright.chromium.launch(headless=False)
    context = await browser.new_context(
        viewport={'width': 1920, 'height': 1080},
        timezone_id=config['timezone'],
        locale='en_GB' if site == 'UK' else 'en_US' if site == 'US' else 'de_DE' if site == 'DE' else 'ja_JP'
    )
    
    page = await context.new_page()
    
    print(f"🌐 访问亚马逊：https://{config['domain']}")
    await page.goto(f"https://{config['domain']}")
    
    print("\n⏳ 等待登录...（完成后在终端按回车）")
    print(f"   提示：登录成功后应显示账户菜单和欢迎信息")
    
    # 等待用户确认登录完成
    while True:
        user_input = input("\n是否已登录？输入 'y' 保存会话，'n' 重新尝试，'q' 退出：").lower()
        
        if user_input == 'y':
            # 保存会话
            storage_state = await context.storage_state()
            with open(storage_file, 'w', encoding='utf-8') as f:
                json.dump(storage_state, f, indent=2)
            
            print(f"\n✅ 会话已保存：{storage_file}")
            
            # 验证会话
            amazon_cookies = [c for c in storage_state['cookies'] if 'amazon' in c.get('domain', '')]
            print(f"   包含 {len(amazon_cookies)} 个亚马逊 cookies")
            
            # 检查关键 cookies
            session_cookies = [c for c in amazon_cookies if 'session' in c.get('name', '').lower()]
            print(f"   Session cookies: {len(session_cookies)} 个")
            
            break
        elif user_input == 'n':
            await page.reload()
            print("   页面已刷新，请重新登录")
        elif user_input == 'q':
            print("已取消")
            break
    
    await browser.close()
    print("\n👋 完成！")


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='保存亚马逊登录会话')
    parser.add_argument('--site', default='UK', help='站点：UK, US, DE, JP')
    args = parser.parse_args()
    
    asyncio.run(save_session(args.site))
