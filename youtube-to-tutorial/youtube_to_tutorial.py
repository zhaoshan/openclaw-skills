#!/usr/bin/env python3
"""
YouTube 视频转图文教程自动化工具
输出到用户根目录 ~/youtube-to-tutorial/

优化版本 v2：
- 基于视频时长动态计算章节数，确保完整覆盖
- 精确时间戳修正，避免批次间时间错乱
- 优化 LLM Prompt，摘要 150-300 字，保留核心信息
- 改进去重逻辑，避免过度合并
- 增加调试日志，便于问题定位
"""

import argparse
import json
import os
import re
import subprocess
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv

# 加载 .env 文件 - 优先当前目录，其次上级目录
env_paths = [
    Path(__file__).parent / '.env',
    Path(__file__).parent.parent / '.env',
    Path.home() / '.openclaw' / '.env',
]
for env_path in env_paths:
    if env_path.exists():
        load_dotenv(env_path)
        print(f"📄 加载环境变量：{env_path}")
        break

class YouTubeToTutorial:
    def __init__(self, output_dir=None):
        self.base_output_dir = Path.home() / 'youtube-to-tutorial'
        self.base_output_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir = None
        self.work_dir = None
        self.api_key = os.environ.get('DASHSCOPE_API_KEY')
        if not self.api_key:
            raise ValueError("DASHSCOPE_API_KEY 环境变量未设置")
        
    def create_video_dir(self, video_id, video_title):
        """为每个视频创建独立文件夹"""
        safe_title = re.sub(r'[<>:"/\\|?*]', '', video_title)
        safe_title = safe_title[:50]
        dir_name = f"{safe_title}-{video_id}"
        self.output_dir = self.base_output_dir / dir_name
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.work_dir = self.output_dir
        print(f"📁 输出目录：{self.output_dir}")
        
    def check_existing_files(self):
        """检查是否已有视频和字幕文件"""
        video_path = self.output_dir / "video.mp4"
        subtitle_path = None
        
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
        """获取视频信息（标题、ID、时长）"""
        video_id = url.split('v=')[-1].split('&')[0] if 'v=' in url else url.split('/')[-1]
        
        cmd = ['yt-dlp', '--dump-json', url]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        
        try:
            info = json.loads(result.stdout)
            title = info.get('title', 'Unknown Video')
            duration = info.get('duration', 0)  # 秒
            return video_id, title, duration
        except:
            return video_id, "Unknown Video", 0
        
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
    
    def download_subtitle(self, url, lang="zh-Hans"):
        """Step 1: 下载字幕"""
        print("\n📝 Step 1: 下载字幕")
        
        cmd = [
            'yt-dlp', '--skip-download', '--write-auto-subs',
            '--sub-langs', lang,
            '-o', str(self.work_dir / "subtitle"), url
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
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
    
    def time_to_seconds(self, time_str):
        """时间字符串转秒数"""
        parts = time_str.split(':')
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    
    def seconds_to_time(self, seconds):
        """秒数转时间字符串"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = seconds % 60
        return f"{hours:02d}:{minutes:02d}:{secs:05.2f}"
    
    def analyze_with_llm(self, subtitles, video_duration, max_chapters=15):
        """LLM 分析字幕 - 基于视频时长动态分段 + 精确时间戳"""
        print("\n🤖 Step 2: LLM 分析字幕并分段")
        print(f"   视频时长：{video_duration}秒 ({video_duration/60:.1f}分钟)")
        print(f"   字幕数量：{len(subtitles)}条")
        
        # 基于视频时长动态计算章节数 - 每 2-3 分钟一章
        if video_duration > 0:
            calculated_chapters = max(5, min(int(video_duration / 180), max_chapters))
            print(f"   动态计算章节数：{calculated_chapters} (基于视频时长)")
        else:
            calculated_chapters = max_chapters
        
        # 合并字幕，每 5 条一组（保留更多上下文）
        chunks = []
        for i in range(0, len(subtitles), 5):
            chunk = subtitles[i:i+5]
            if chunk:
                chunks.append({
                    'start_time': chunk[0]['start'],
                    'end_time': chunk[-1]['end'],
                    'text': ' '.join([s['text'] for s in chunk]),
                    'start_seconds': self.time_to_seconds(chunk[0]['start']),
                    'end_seconds': self.time_to_seconds(chunk[-1]['end'])
                })
        
        print(f"   合并后组数：{len(chunks)}组")
        
        # 基于组数分批处理，每批 60 组（保证 LLM 上下文不超限）
        batch_size = 60
        total_batches = max(1, (len(chunks) + batch_size - 1) // batch_size)
        
        # 每批章节数 = 总章节数 / 批次数，但至少 5 章
        chapters_per_batch = max(5, calculated_chapters // total_batches)
        
        print(f"   分批处理：{total_batches}批，每批约{chapters_per_batch}章")
        
        all_chapters = []
        
        for batch_idx in range(total_batches):
            start_idx = batch_idx * batch_size
            end_idx = min((batch_idx + 1) * batch_size, len(chunks))
            batch_chunks = chunks[start_idx:end_idx]
            
            batch_start_time = batch_chunks[0]['start_time']
            batch_end_time = batch_chunks[-1]['end_time']
            batch_start_seconds = batch_chunks[0]['start_seconds']
            batch_end_seconds = batch_chunks[-1]['end_seconds']
            
            subtitle_text = '\n'.join([
                f"[{c['start_time']}] {c['text']}" for c in batch_chunks
            ])
            
            prompt = f"""分析以下视频字幕片段（时间范围：{batch_start_time} - {batch_end_time}），将内容划分为 {chapters_per_batch} 个章节。

**重要要求：**
1. **摘要长度**：每个章节摘要 150-300 字之间，不要过短也不要过长
2. **保留核心信息**：
   - 核心概念、知识点用**粗体**标注
   - 关键步骤用列表呈现（1. 2. 3.）
   - 重要结论、洞察必须包含
   - 代码/命令要简要说明作用
3. **避免空洞**：不要写"本章节介绍了..."这种套话，直接呈现内容
4. **时间戳准确**：根据字幕内容判断章节的准确开始和结束时间
5. **章节连贯**：确保章节之间时间连续，不要遗漏中间内容

字幕内容：
{subtitle_text}

输出 JSON 数组，每个章节包含：
- chapter_title: 章节标题（简洁，不超过 15 字）
- start_time: 开始时间 (HH:MM:SS) - 根据字幕内容判断
- end_time: 结束时间 (HH:MM:SS) - 根据字幕内容判断
- key_frame_time: 关键帧时间 (HH:MM:SS) - 选择最能代表本章内容的时刻
- summary: 章节摘要（150-300 字，保留核心知识点）

只输出 JSON 数组，不要其他文字。"""

            url = "https://coding.dashscope.aliyuncs.com/v1/chat/completions"
            
            data = {
                "model": "qwen3.5-plus",
                "messages": [
                    {"role": "system", "content": "只输出 JSON 数组。摘要 150-300 字，保留核心信息。章节时间要连续。"},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.7,
                "max_tokens": 8192
            }
            
            try:
                req = urllib.request.Request(
                    url,
                    data=json.dumps(data).encode('utf-8'),
                    headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {self.api_key}'},
                    method='POST'
                )
                
                with urllib.request.urlopen(req, timeout=300) as response:
                    result = json.loads(response.read().decode('utf-8'))
                
                batch_content = result['choices'][0]['message']['content'].strip()
                if batch_content.startswith('```json'):
                    batch_content = batch_content[7:]
                if batch_content.endswith('```'):
                    batch_content = batch_content[:-3]
                
                batch_chapters = json.loads(batch_content.strip())
                
                # 验证并修正时间戳
                for ch in batch_chapters:
                    ch_seconds = self.time_to_seconds(ch['start_time'])
                    # 如果时间戳远小于批次起始时间，修正
                    if ch_seconds < batch_start_seconds - 120:
                        print(f"   ⚠️ 修正时间戳：{ch['chapter_title']} {ch['start_time']} -> {batch_start_time}")
                        ch['start_time'] = batch_start_time
                    # 如果时间戳大于批次结束时间，修正
                    if ch_seconds > batch_end_seconds + 60:
                        ch['end_time'] = batch_end_time
                
                all_chapters.extend(batch_chapters)
                print(f"   ✅ 批次 {batch_idx + 1}/{total_batches}: {len(batch_chapters)} 个章节")
                
            except Exception as e:
                print(f"   ⚠️ 批次 {batch_idx + 1} LLM 失败：{e}")
                fallback_chapters = self._default_chapters_for_batch(batch_chunks, chapters_per_batch)
                all_chapters.extend(fallback_chapters)
                print(f"   → 使用默认分段：{len(fallback_chapters)} 个章节")
        
        if all_chapters:
            # 按开始时间排序
            all_chapters.sort(key=lambda x: self.time_to_seconds(x['start_time']))
            
            # 优化去重逻辑：只合并高度重叠的章节（重叠>80%）
            unique_chapters = []
            for ch in all_chapters:
                if not unique_chapters:
                    unique_chapters.append(ch)
                    continue
                
                last_ch = unique_chapters[-1]
                ch_start = self.time_to_seconds(ch['start_time'])
                ch_end = self.time_to_seconds(ch['end_time']) if 'end_time' in ch else ch_start + 60
                last_start = self.time_to_seconds(last_ch['start_time'])
                last_end = self.time_to_seconds(last_ch['end_time']) if 'end_time' in last_ch else last_start + 60
                
                # 计算重叠度
                overlap_start = max(ch_start, last_start)
                overlap_end = min(ch_end, last_end)
                overlap = max(0, overlap_end - overlap_start)
                
                # 只有重叠度>80% 才跳过（之前是任何重叠都跳过）
                ch_duration = max(60, ch_end - ch_start)
                if overlap / ch_duration < 0.8:
                    unique_chapters.append(ch)
                else:
                    print(f"   ⚠️ 跳过重复章节：{ch['chapter_title']} (重叠{overlap:.0f}秒)")
            
            print(f"✅ 分析完成：共 {len(unique_chapters)} 个章节（去重后）")
            
            # 检查覆盖度
            if unique_chapters:
                first_start = self.time_to_seconds(unique_chapters[0]['start_time'])
                last_end = self.time_to_seconds(unique_chapters[-1]['end_time']) if 'end_time' in unique_chapters[-1] else first_start
                coverage = (last_end - first_start) / max(1, video_duration) * 100
                print(f"   覆盖度：{first_start:.0f}秒 - {last_end:.0f}秒 ({coverage:.1f}% of {video_duration}秒)")
            
            return unique_chapters
        else:
            print("⚠️ 使用默认分段")
            return self._default_chapters(subtitles)
    
    def _default_chapters_for_batch(self, chunks, num_chapters):
        """为单批字幕生成默认分段"""
        if not chunks:
            return []
        
        total = len(chunks)
        chunk_size = max(1, total // num_chapters)
        chapters = []
        
        for i in range(num_chapters):
            start_idx = i * chunk_size
            end_idx = min((i + 1) * chunk_size, total) if i < num_chapters - 1 else total
            
            if start_idx >= total:
                break
            
            chunk_list = chunks[start_idx:end_idx]
            chapter_text = ' '.join([c['text'] for c in chunk_list])
            
            if len(chapter_text) > 400:
                chapter_text = chapter_text[:400] + "..."
            
            chapters.append({
                "chapter_title": f"第{i+1}部分",
                "start_time": chunk_list[0]['start_time'],
                "end_time": chunk_list[-1]['end_time'],
                "key_frame_time": chunk_list[len(chunk_list)//2]['start_time'],
                "summary": f"主要内容：\n\n- {chapter_text}"
            })
        
        return chapters
    
    def _default_chapters(self, subtitles):
        """默认分段（ fallback ）"""
        total = len(subtitles)
        num_chapters = min(10, max(5, total // 20))
        chunk_size = max(1, total // num_chapters)
        chapters = []
        
        for i in range(num_chapters):
            start_idx = i * chunk_size
            end_idx = min((i + 1) * chunk_size, total) if i < num_chapters - 1 else total
            
            if start_idx >= total:
                break
            
            chunk = subtitles[start_idx:end_idx]
            chapter_text = ' '.join([s['text'] for s in chunk])
            
            if len(chapter_text) > 400:
                chapter_text = chapter_text[:400] + "..."
            
            chapters.append({
                "chapter_title": f"第{i+1}部分",
                "start_time": chunk[0]['start'],
                "end_time": chunk[-1]['end'],
                "key_frame_time": chunk[len(chunk)//2]['start'],
                "summary": f"主要内容：\n\n- {chapter_text}"
            })
        
        return chapters
    
    def capture_frames(self, video_path, chapters):
        """Step 3: 截取关键帧"""
        print("\n📸 Step 3: 截取关键帧")
        
        if not os.path.exists(video_path):
            print("⚠️ 视频文件不存在，跳过截图")
            return
        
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
    
    def process(self, url, max_chapters=15):
        """完整流程"""
        print("=" * 60)
        print("🎬 YouTube 视频转图文教程")
        print("=" * 60)
        
        print("\n📺 获取视频信息...")
        video_id, video_title, video_duration = self.get_video_info(url)
        print(f"   视频 ID: {video_id}")
        print(f"   视频标题：{video_title[:50]}...")
        print(f"   视频时长：{video_duration}秒 ({video_duration/60:.1f}分钟)")
        
        self.create_video_dir(video_id, video_title)
        
        existing_video, existing_subtitle = self.check_existing_files()
        
        if existing_video and existing_subtitle:
            video_path = existing_video
            subtitle_path = existing_subtitle
        else:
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
        
        subtitles = self.parse_subtitle(subtitle_path)
        chapters = self.analyze_with_llm(subtitles, video_duration, max_chapters)
        
        if os.path.exists(video_path):
            self.capture_frames(video_path, chapters)
        else:
            print("⚠️ 视频文件不存在，跳过截图")
        
        tutorial_path = self.generate_markdown(chapters, video_title, url)
        
        print("\n" + "=" * 60)
        print("✅ 教程生成完成！")
        print(f"   位置：{self.output_dir}")
        print(f"   教程：{tutorial_path}")
        print(f"   章节：{len(chapters)} 个")
        print("=" * 60)
        
        if os.path.exists(video_path):
            video_size = os.path.getsize(video_path) / 1024 / 1024
            print(f"\n💾 视频文件大小：{video_size:.1f} MB")
            print("   提示：可手动删除 video.mp4 释放空间")
        
        return True

def main():
    parser = argparse.ArgumentParser(description='YouTube 视频转图文教程')
    parser.add_argument('--url', required=True, help='YouTube 视频链接')
    parser.add_argument('--max-chapters', type=int, default=15, help='最大章节数（默认 15）')
    args = parser.parse_args()
    
    converter = YouTubeToTutorial()
    converter.process(args.url, max_chapters=args.max_chapters)

if __name__ == '__main__':
    main()
