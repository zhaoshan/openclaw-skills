#!/usr/bin/env python3
"""
YouTube 视频转图文教程自动化工具
输出到用户根目录 ~/youtube-to-tutorial/

优化：
- 检查已有视频/字幕文件，避免重复下载
- 章节总结保留更多重要信息
"""

import argparse
import json
import os
import re
import subprocess
import urllib.request
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv()

class YouTubeToTutorial:
    def __init__(self, output_dir=None):
        # 使用用户根目录作为输出目录
        self.base_output_dir = Path.home() / 'youtube-to-tutorial'
        self.base_output_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir = None  # 每个视频独立文件夹
        self.work_dir = None
        self.api_key = os.environ.get('DASHSCOPE_API_KEY')
        if not self.api_key:
            raise ValueError("DASHSCOPE_API_KEY 环境变量未设置，请在 .env 文件中配置")
        
    def create_video_dir(self, video_id, video_title):
        """为每个视频创建独立文件夹"""
        # 清理标题中的非法字符
        safe_title = re.sub(r'[<>:"/\\|?*]', '', video_title)
        safe_title = safe_title[:50]  # 限制长度
        # 文件夹名：标题摘要 - 视频 ID
        dir_name = f"{safe_title}-{video_id}"
        self.output_dir = self.base_output_dir / dir_name
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.work_dir = self.output_dir  # 直接在输出目录工作，便于复用文件
        print(f"📁 输出目录：{self.output_dir}")
        
    def check_existing_files(self):
        """检查是否已有视频和字幕文件"""
        video_path = self.output_dir / "video.mp4"
        subtitle_path = None
        
        # 查找字幕文件（支持多种命名格式，如 subtitle.vtt, subtitle.zh-Hans.vtt 等）
        import glob
        for pattern in ['subtitle*.vtt', 'subtitle*.srt']:
            matches = glob.glob(str(self.output_dir / pattern))
            if matches:
                subtitle_path = matches[0]
                break
        
        has_video = video_path.exists()
        has_subtitle = subtitle_path is not None
        
        if has_video and has_subtitle:
            print(f"✅ 检测到已有视频和字幕，跳过下载")
            print(f"   视频：{video_path}")
            print(f"   字幕：{subtitle_path}")
            return str(video_path), subtitle_path
        elif has_video and not has_subtitle:
            print(f"⚠️ 检测到已有视频但无字幕")
            return str(video_path), None
        else:
            return None, None
        
    def get_video_info(self, url):
        """获取视频信息（标题、ID）"""
        video_id = url.split('v=')[-1].split('&')[0] if 'v=' in url else url.split('/')[-1]
        
        # 使用 yt-dlp 获取视频信息
        cmd = ['yt-dlp', '--dump-json', url]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        
        try:
            info = json.loads(result.stdout)
            title = info.get('title', 'Unknown Video')
            return video_id, title
        except:
            return video_id, "Unknown Video"
        
    def download_video(self, url):
        """Step 1: 下载视频"""
        print("\n📥 Step 1: 下载视频")
        video_path = str(self.work_dir / "video.mp4")
        
        cmd = ['yt-dlp', '-f', 'best[height<=1080]', '-o', video_path, url]
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0 and os.path.exists(video_path):
            size = os.path.getsize(video_path) / 1024 / 1024
            print(f"✅ 视频下载完成：{size:.1f} MB")
            return video_path
        else:
            print(f"❌ 下载失败")
            return None
    
    def download_subtitle(self, url, lang="zh-Hans-zh-Hans"):
        """Step 1: 下载字幕"""
        print("\n📝 Step 1: 下载字幕")
        
        cmd = [
            'yt-dlp', '--skip-download', '--write-auto-subs',
            '--sub-langs', lang,
            '-o', str(self.work_dir / "subtitle"), url
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        # 查找字幕文件（支持多种命名格式）
        import glob
        for pattern in ['subtitle*.vtt', 'subtitle*.srt']:
            matches = glob.glob(str(self.work_dir / pattern))
            if matches:
                self.subtitle_path = matches[0]
                print(f"✅ 字幕下载完成：{matches[0]}")
                return matches[0]
        
        print("❌ 未找到字幕")
        return None
    
    def parse_subtitle(self, subtitle_path):
        """解析字幕"""
        print("\n🔍 解析字幕...")
        
        with open(subtitle_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        pattern = r'(\d{2}:\d{2}:\d{2}[,.]\d{3}) --> (\d{2}:\d{2}:\d{2}[,.]\d{3})\n(.*?)(?=\n\d{2}:|\Z)'
        matches = re.findall(pattern, content, re.DOTALL)
        
        subtitles = []
        for start, end, text in matches:
            text = re.sub(r'<[^>]+>', '', text).strip()
            text = ' '.join(text.split('\n'))
            if text:
                subtitles.append({
                    'start': start.replace(',', '.')[:8],
                    'end': end.replace(',', '.')[:8],
                    'text': text
                })
        
        print(f"✅ 解析完成：{len(subtitles)} 条字幕")
        return subtitles
    
    def analyze_with_llm(self, subtitles, max_chapters=10):
        """LLM 分析字幕 - 优化版：保留更多重要信息"""
        print("\n🤖 Step 2: LLM 分析字幕并分段")
        
        # 合并字幕，保留更多上下文
        chunks = []
        for i in range(0, len(subtitles), 5):  # 每 5 条一组，保留更多细节
            chunk = subtitles[i:i+5]
            text = ' '.join([s['text'] for s in chunk])
            chunks.append(f"[{chunk[0]['start']}] {text}")
        
        # 增加上下文窗口，最多 80 组
        full_text = '\n'.join(chunks[:80])
        
        prompt = f"""分析以下视频字幕，将内容划分为 {max_chapters} 个章节。

**要求：**
1. 每个章节的 summary 必须详细，包含：
   - 核心概念/知识点（用粗体标注）
   - 关键步骤或方法（用列表呈现）
   - 重要结论或洞察
   - 如有代码/命令，简要说明其作用
2. 不要遗漏重要信息，宁可详细不要简略
3. summary 使用 Markdown 格式，便于阅读

字幕内容：
{full_text}

输出 JSON 数组，每个章节包含：
- chapter_title: 章节标题（简洁明了）
- start_time: 开始时间 (HH:MM:SS)
- end_time: 结束时间 (HH:MM:SS)
- key_frame_time: 关键帧时间 (HH:MM:SS，选在章节中间位置)
- summary: 详细总结（Markdown 格式，包含要点列表）

只输出 JSON，不要其他文字。"""

        url = "https://coding.dashscope.aliyuncs.com/v1/chat/completions"
        
        data = {
            "model": "qwen3.5-plus",
            "messages": [
                {"role": "system", "content": "只输出 JSON 数组。每个章节的 summary 要详细，保留重要信息。"},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.7,
            "max_tokens": 8192  # 增加 token 上限以支持更详细的总结
        }
        
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(data).encode('utf-8'),
                headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {self.api_key}'},
                method='POST'
            )
            
            with urllib.request.urlopen(req, timeout=180) as response:
                result = json.loads(response.read().decode('utf-8'))
            
            content = result['choices'][0]['message']['content'].strip()
            if content.startswith('```json'):
                content = content[7:]
            if content.endswith('```'):
                content = content[:-3]
            
            chapters = json.loads(content.strip())
            print(f"✅ 分析完成：{len(chapters)} 个章节")
            return chapters
            
        except Exception as e:
            print(f"⚠️ LLM 失败：{e}")
            return self._default_chapters(subtitles)
    
    def _default_chapters(self, subtitles):
        """默认分段"""
        total = len(subtitles)
        chunk_size = total // 5
        chapters = []
        
        for i in range(5):
            start_idx = i * chunk_size
            end_idx = min((i + 1) * chunk_size, total)
            mid_idx = (start_idx + end_idx) // 2
            
            # 提取该章节的字幕内容作为 summary
            chapter_text = ' '.join([s['text'] for s in subtitles[start_idx:end_idx]])
            if len(chapter_text) > 500:
                chapter_text = chapter_text[:500] + "..."
            
            chapters.append({
                "chapter_title": f"第{i+1}部分",
                "start_time": subtitles[start_idx]['start'],
                "end_time": subtitles[end_idx-1]['end'] if end_idx > start_idx else subtitles[-1]['end'],
                "key_frame_time": subtitles[mid_idx]['start'],
                "summary": f"主要内容：\n\n- {chapter_text}"
            })
        
        return chapters
    
    def capture_frames(self, video_path, chapters):
        """Step 3: 截取关键帧"""
        print("\n📸 Step 3: 截取关键帧")
        
        for i, chapter in enumerate(chapters, 1):
            time_str = chapter['key_frame_time']
            output_file = self.output_dir / f"image_{i:02d}.jpg"
            
            cmd = [
                'ffmpeg', '-ss', time_str, '-i', video_path,
                '-vframes', '1', '-q:v', '2', '-y', str(output_file)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode == 0:
                print(f"✅ [{i}/{len(chapters)}] {time_str} -> {output_file.name}")
            else:
                print(f"❌ [{i}/{len(chapters)}] {time_str} 失败")
    
    def generate_markdown(self, chapters, video_title, video_url):
        """Step 4: 生成 Markdown"""
        print("\n📝 Step 4: 生成 Markdown 教程")
        
        md = f"""# {video_title}

> 来源：[YouTube 视频]({video_url})
> 生成时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## 目录

"""
        for i, ch in enumerate(chapters, 1):
            anchor = ch['chapter_title'].lower().replace(' ', '-').replace('.', '')
            md += f"{i}. [{ch['chapter_title']}](#{i}-{anchor})\n"
        
        md += "\n---\n\n"
        
        for i, ch in enumerate(chapters, 1):
            md += f"## {i}. {ch['chapter_title']}\n\n"
            md += f"⏱️ 时间：{ch['start_time']} - {ch['end_time']}\n\n"
            md += f"![关键帧](./image_{i:02d}.jpg)\n\n"
            md += f"**章节总结：**\n\n{ch['summary']}\n\n"
            md += "---\n\n"
        
        output_file = self.output_dir / "Tutorial.md"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(md)
        
        print(f"✅ 教程生成完成：{output_file}")
        return str(output_file)
    
    def process(self, url, max_chapters=10):
        """完整流程"""
        print("=" * 60)
        print("🎬 YouTube 视频转图文教程")
        print("=" * 60)
        
        # 获取视频信息
        print("\n📺 获取视频信息...")
        video_id, video_title = self.get_video_info(url)
        print(f"   视频 ID: {video_id}")
        print(f"   视频标题：{video_title[:50]}...")
        
        # 创建视频目录
        self.create_video_dir(video_id, video_title)
        
        # 检查是否有已有文件
        existing_video, existing_subtitle = self.check_existing_files()
        
        if existing_video and existing_subtitle:
            # 使用已有文件
            video_path = existing_video
            subtitle_path = existing_subtitle
        else:
            # 需要下载
            if existing_video:
                video_path = existing_video
            else:
                video_path = self.download_video(url)
                if not video_path:
                    print("❌ 视频下载失败，退出")
                    return False
            
            if existing_subtitle:
                subtitle_path = existing_subtitle
            else:
                subtitle_path = self.download_subtitle(url)
                if not subtitle_path:
                    print("⚠️ 未找到字幕，尝试继续...")
                    return False
        
        # Step 2: 解析和分析
        subtitles = self.parse_subtitle(subtitle_path)
        chapters = self.analyze_with_llm(subtitles, max_chapters)
        
        # Step 3: 截图（仅在视频存在时）
        if os.path.exists(video_path):
            self.capture_frames(video_path, chapters)
        else:
            print("⚠️ 视频文件不存在，跳过截图")
        
        # Step 4: 生成 Markdown
        tutorial_path = self.generate_markdown(chapters, video_title, url)
        
        # Step 5: 完成
        print("\n" + "=" * 60)
        print("✅ 教程生成完成！")
        print(f"   位置：{self.output_dir}")
        print(f"   教程：{tutorial_path}")
        print(f"   章节：{len(chapters)} 个")
        print("=" * 60)
        
        # 询问是否删除视频
        if os.path.exists(video_path):
            video_size = os.path.getsize(video_path) / 1024 / 1024
            print(f"\n💾 视频文件大小：{video_size:.1f} MB")
            print("   提示：可手动删除 video.mp4 释放空间")
        
        return True

def main():
    parser = argparse.ArgumentParser(description='YouTube 视频转图文教程')
    parser.add_argument('--url', required=True, help='YouTube 视频链接')
    parser.add_argument('--max-chapters', type=int, default=10, help='最大章节数')
    args = parser.parse_args()
    
    converter = YouTubeToTutorial()
    converter.process(args.url, max_chapters=args.max_chapters)

if __name__ == '__main__':
    main()
