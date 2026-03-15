#!/usr/bin/env python3
"""
Auto-Edu-Video - 自动化教学视频制作工具
优化：所有输出统一放到 ~/auto-edu-video/{主题}_{时间戳}/ 目录
"""

import argparse
import re
import json
import os
import subprocess
import asyncio
import edge_tts
from datetime import datetime
from pathlib import Path
import yaml
import urllib.request
import urllib.error
import shutil
import sys
from dotenv import load_dotenv

# 加载 .env 文件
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from image_generator import generate_images_for_lesson
from formula_converter import FormulaConverter

class AutoEduVideo:
    def __init__(self, config_path=None):
        self.work_dir = None
        self.output_dir = None
        self.config = self.load_config(config_path)
        self.lesson_data = None
        
    def load_config(self, config_path):
        api_key = os.environ.get('DASHSCOPE_API_KEY')
        if not api_key:
            raise ValueError("DASHSCOPE_API_KEY 环境变量未设置")

        if config_path and os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        return {
            'llm': {
                'base_url': 'https://coding.dashscope.aliyuncs.com/v1',
                'model': 'qwen3.5-plus',
                'api_key': api_key,
                'temperature': 0.7
            },
            'tts': {'voice': 'zh-CN-YunxiNeural'},
            'slides': {'width': 1920, 'height': 1080, 'theme': 'default'},
            'video': {'audio_bitrate': '192k'},
            'output': {'keep_intermediates': True}  # 默认保留中间文件
        }
    
    def create_output_dir(self, topic):
        """创建输出目录：~/auto-edu-video/{主题}_{时间戳}/"""
        base_dir = Path.home() / 'auto-edu-video'
        base_dir.mkdir(parents=True, exist_ok=True)
        
        # 清理主题中的非法字符
        safe_topic = re.sub(r'[<>:"/\\|？*]', '', topic)
        safe_topic = safe_topic.replace(' ', '_')[:30]  # 限制长度
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        dir_name = f"{safe_topic}_{timestamp}"
        output_dir = base_dir / dir_name
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建子目录分类存储
        (output_dir / "slides").mkdir(exist_ok=True)      # PPT 图片和 Markdown
        (output_dir / "images").mkdir(exist_ok=True)      # 生成的配图
        (output_dir / "audio").mkdir(exist_ok=True)       # TTS 音频
        (output_dir / "video").mkdir(exist_ok=True)       # 最终视频
        
        print(f"📁 输出目录：{output_dir}")
        return output_dir
    
    def generate_lesson_script(self, topic, audience):
        print(f"📝 正在生成教案：{topic}（受众：{audience}）")
        
        prompt = f"""你是一个专业的数学/物理教学专家。请为"{topic}"这个知识点生成一份教学幻灯片脚本。

受众群体：{audience}

要求：
1. 输出严格的 JSON 数组格式
2. 每页幻灯片包含：
   - slide_number: 页码
   - title: 标题
   - bullet_points: 要点列表（2-4 个，可包含 LaTeX 公式如$a^2+b^2=c^2$）
   - voiceover: 逐字稿（用于 PPT 展示，可包含 LaTeX 公式）
   - image_description: 配图描述（描述需要什么图形）
   - image_type: 图片类型（diagram/公式/图表/示意图/标题/无）
3. 公式使用 LaTeX 格式，用 $ 包裹
4. 语言生动有趣，适合{audience}理解
5. 8-10 页幻灯片
6. image_description 要具体描述图形内容

直接输出 JSON 数组，不要有任何其他文字。"""

        script = self.call_llm_api(prompt)
        try:
            script = script.strip()
            for prefix in ['```json', '```']:
                if script.startswith(prefix):
                    script = script[len(prefix):].strip()
            if script.endswith('```'):
                script = script[:-3].strip()
            start_idx = script.find('[')
            end_idx = script.rfind(']')
            if start_idx >= 0 and end_idx > start_idx:
                script = script[start_idx:end_idx+1]
            lesson_data = json.loads(script)
            if isinstance(lesson_data, list) and len(lesson_data) > 0:
                for slide in lesson_data:
                    if 'image_description' not in slide:
                        slide['image_description'] = ''
                    if 'image_type' not in slide:
                        slide['image_type'] = '无'
                print(f"✅ 教案生成完成，共 {len(lesson_data)} 页幻灯片")
                has_images = sum(1 for s in lesson_data if s.get('image_description') and s.get('image_type') != '无')
                print(f"   配图数量：{has_images} 页")
                return lesson_data
            raise ValueError("不是 JSON 数组")
        except Exception as e:
            print(f"❌ JSON 解析失败：{e}")
            return self.get_fallback_script(topic)
    
    def call_llm_api(self, prompt):
        api_key = self.config['llm']['api_key']
        base_url = self.config['llm']['base_url']
        model = self.config['llm']['model']
        url = f"{base_url}/chat/completions"
        headers = {'Content-Type': 'application/json', 'Authorization': f'Bearer {api_key}'}
        data = {
            "model": model,
            "messages": [
                {"role": "system", "content": "只输出 JSON 数组。"},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.7,
            "max_tokens": 4096
        }
        print(f"   调用模型：{model}")
        try:
            req = urllib.request.Request(url, data=json.dumps(data).encode('utf-8'), headers=headers, method='POST')
            with urllib.request.urlopen(req, timeout=120) as response:
                result = json.loads(response.read().decode('utf-8'))
            if 'choices' in result and len(result['choices']) > 0:
                print(f"   ✅ API 调用成功")
                return result['choices'][0]['message']['content']
            return self.get_fallback_script()
        except Exception as e:
            print(f"⚠️ API 调用失败：{e}")
            return self.get_fallback_script()
    
    def get_fallback_script(self, topic="示例主题"):
        return json.dumps([
            {"slide_number": 1, "title": f"{topic}", "bullet_points": ["今天学习"], "voiceover": f"大家好，今天学习{topic}。", "image_description": "标题", "image_type": "标题"},
            {"slide_number": 2, "title": "核心概念", "bullet_points": ["基本概念"], "voiceover": "首先了解基本概念。", "image_description": "概念图", "image_type": "diagram"},
        ], ensure_ascii=False)
    
    def generate_images(self, lesson_data):
        print("🎨 正在生成几何图形...")
        images_dir = self.output_dir / "images"
        image_paths = generate_images_for_lesson(lesson_data, str(images_dir))
        print(f"✅ 生成 {len(image_paths)} 张配图")
        return image_paths
    
    def create_slides_markdown(self, lesson_data, image_paths):
        print("📊 正在生成幻灯片 Markdown...")
        
        md_content = f"""---
marp: true
theme: {self.config['slides']['theme']}
size: {self.config['slides']['width']}:{self.config['slides']['height']}
paginate: true
math: mathjax
style: |
  section {{ padding: 30px 50px; }}
  .columns {{ display: grid; grid-template-columns: 1fr 1fr; gap: 30px; }}
  .image-container {{ display: flex; align-items: center; justify-content: center; }}
  .image-container img {{ max-width: 100%; max-height: 400px; object-fit: contain; }}
---

"""
        for slide in lesson_data:
            title = slide['title']
            points = '\n'.join([f"- {p}" for p in slide['bullet_points']])
            slide_num = slide.get('slide_number', 0)
            image_path = image_paths.get(slide_num)
            
            if image_path and os.path.exists(image_path):
                # 使用相对路径
                rel_path = f"../images/{os.path.basename(image_path)}"
                md_content += f"""# {title}

<div class="columns">

<div>

{points}

</div>

<div class="image-container">

![]({rel_path})

</div>

</div>

---

"""
            else:
                md_content += f"""# {title}

{points}

---

"""
        
        md_path = self.output_dir / "slides" / "slides.md"
        with open(md_path, 'w', encoding='utf-8') as f:
            f.write(md_content)
        
        json_path = self.output_dir / "lesson_data.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(lesson_data, f, ensure_ascii=False, indent=2)
        
        print(f"✅ Markdown 已保存：{md_path}")
        return md_path
    
    async def generate_tts_audio(self, lesson_data):
        print("🎙️  正在生成语音...")
        voice = self.config['tts']['voice']
        audio_files = []
        
        for slide in lesson_data:
            slide_num = slide['slide_number']
            voiceover = slide.get('voiceover_tts', slide.get('voiceover', ''))
            if not voiceover:
                voiceover = slide.get('voiceover', '')
            
            audio_path = self.output_dir / "audio" / f"audio_{slide_num}.mp3"
            print(f"  生成第 {slide_num} 页语音...")
            try:
                communicate = edge_tts.Communicate(voiceover, voice)
                await communicate.save(str(audio_path))
                audio_files.append(audio_path)
            except Exception as e:
                print(f"  ⚠️ TTS 失败：{e}")
                duration = 5
                cmd = ['ffmpeg', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-t', str(duration), '-c:a', 'aac', str(audio_path)]
                subprocess.run(cmd, capture_output=True)
                audio_files.append(audio_path)
        
        print(f"✅ 语音生成完成，共 {len(audio_files)} 个音频文件")
        return audio_files
    
    def get_audio_duration(self, audio_path):
        cmd = ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(audio_path)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        try:
            return float(result.stdout.strip())
        except:
            return 5.0
    
    def compile_video(self, lesson_data, audio_files):
        print("🎬 正在合成视频...")
        clips = []
        for i, (slide, audio_path) in enumerate(zip(lesson_data, audio_files), 1):
            slide_num = slide['slide_number']
            img_path = self.output_dir / "slides" / f"slide_{slide_num}.png"
            clip_path = self.output_dir / "video" / f"clip_{i}.mp4"
            
            if not img_path.exists():
                print(f"  ⚠️ 图片不存在：{img_path}")
                continue
            
            duration = self.get_audio_duration(audio_path)
            cmd = ['ffmpeg', '-y', '-loop', '1', '-i', str(img_path), '-i', str(audio_path),
                   '-c:v', 'libx264', '-tune', 'stillimage', '-c:a', 'aac', '-b:a', self.config['video']['audio_bitrate'],
                   '-vf', 'crop=trunc(iw/2)*2:trunc(ih/2)*2', '-t', str(duration), '-shortest', str(clip_path)]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode == 0:
                clips.append(clip_path)
                print(f"  合成片段 {i}/{len(lesson_data)} (时长：{duration:.1f}s)")
            else:
                print(f"  ⚠️ 片段 {i} 失败")
        
        if not clips:
            raise Exception("没有成功生成任何视频片段")
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_path = self.output_dir / "video" / f"lesson_{timestamp}.mp4"
        
        list_file = self.output_dir / "video" / "clips.txt"
        with open(list_file, 'w') as f:
            for clip in clips:
                f.write(f"file '{clip}'\n")
        
        cmd = ['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(list_file), '-c', 'copy', str(output_path)]
        subprocess.run(cmd, capture_output=True)
        
        print(f"✅ 视频合成完成：{output_path}")
        return output_path
    
    def create(self, topic, audience="高中生", output_dir=None, keep=True):
        print(f"\n🎓 Auto-Edu-Video 启动")
        print(f"   主题：{topic}")
        print(f"   受众：{audience}")
        print(f"   模型：{self.config['llm']['model']}\n")
        
        # 创建输出目录
        self.output_dir = self.create_output_dir(topic)
        self.work_dir = self.output_dir  # 工作目录即输出目录
        
        try:
            # 1. 生成教案
            self.lesson_data = self.generate_lesson_script(topic, audience)
            
            # 保存原始教案
            raw_json_path = self.output_dir / "lesson_raw.json"
            with open(raw_json_path, 'w', encoding='utf-8') as f:
                json.dump(self.lesson_data, f, ensure_ascii=False, indent=2)
            
            # 2. 转换公式为 TTS 友好文本
            print("🔄 转换公式为语音文本...")
            self.lesson_data = FormulaConverter.convert_lesson_for_tts(self.lesson_data)
            
            # 保存转换后的教案
            converted_json_path = self.output_dir / "lesson_converted.json"
            with open(converted_json_path, 'w', encoding='utf-8') as f:
                json.dump(self.lesson_data, f, ensure_ascii=False, indent=2)
            
            # 3. 生成配图
            image_paths = self.generate_images(self.lesson_data)
            
            # 4. 生成 Markdown
            md_path = self.create_slides_markdown(self.lesson_data, image_paths)
            
            # 5. 渲染 PPT
            images = self.render_slides_to_images(md_path)
            
            # 6. 生成 TTS 语音
            audio_files = asyncio.run(self.generate_tts_audio(self.lesson_data))
            
            # 7. 合成视频
            final_video = self.compile_video(self.lesson_data, audio_files)
            
            # 8. 生成 README 说明
            self._create_readme(topic, audience, final_video)
            
            print(f"\n🎉 完成！")
            print(f"   输出目录：{self.output_dir}")
            print(f"   最终视频：{final_video}")
            print(f"   文件大小：{os.path.getsize(final_video) / 1024 / 1024:.2f} MB")
            print(f"\n📂 目录结构：")
            print(f"   {self.output_dir}/")
            print(f"   ├── slides/       - PPT 图片和 Markdown")
            print(f"   ├── images/       - 生成的配图")
            print(f"   ├── audio/        - TTS 音频文件")
            print(f"   ├── video/        - 视频片段和最终视频")
            print(f"   ├── lesson_*.json - 教案数据")
            print(f"   └── README.md     - 说明文档")
            
            return str(final_video)
        except Exception as e:
            print(f"\n❌ 发生错误：{e}")
            import traceback
            traceback.print_exc()
            raise
    
    def _create_readme(self, topic, audience, video_path):
        """生成 README 说明文档"""
        readme_path = self.output_dir / "README.md"
        content = f"""# {topic} - 自动化教学视频

## 基本信息

- **主题**: {topic}
- **受众**: {audience}
- **生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- **最终视频**: `{video_path.name}`
- **视频大小**: {os.path.getsize(video_path) / 1024 / 1024:.2f} MB

## 目录结构

```
{self.output_dir.name}/
├── slides/           # PPT 相关
│   ├── slides.md     # Marp Markdown 源文件
│   └── slide_*.png   # 渲染后的 PPT 图片
├── images/           # AI 生成的配图
│   └── image_*.png   # 几何图形/示意图
├── audio/            # TTS 语音
│   └── audio_*.mp3   # 每页幻灯片的配音
├── video/            # 视频相关
│   ├── clip_*.mp4    # 单个片段
│   ├── clips.txt     # FFmpeg 拼接列表
│   └── lesson_*.mp4  # 最终合成视频
├── lesson_raw.json       # 原始教案（LLM 生成）
├── lesson_converted.json # 转换后教案（公式转语音）
└── README.md         # 本文件
```

## 使用说明

### 播放视频
```bash
open video/lesson_*.mp4
```

### 查看教案
```bash
cat lesson_converted.json | jq .
```

### 重新生成视频（保留中间文件）
```bash
cd video
ffmpeg -y -f concat -safe 0 -i clips.txt -c copy new_lesson.mp4
```

## 工具信息

- **LLM**: Qwen3.5-Plus
- **TTS**: Edge TTS (zh-CN-YunxiNeural)
- **PPT 渲染**: Marp CLI
- **视频合成**: FFmpeg
"""
        with open(readme_path, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"📄 已生成 README: {readme_path}")
    
    def render_slides_to_images(self, md_path):
        print("🖼️  正在渲染幻灯片图片...")
        cmd = ['marp', '--images', 'png', '--image-scale', '2', '--allow-local-files', str(md_path)]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60, cwd=str(self.output_dir / "slides"))
            print(f"   Marp: {result.stdout.strip()[:200]}")
            
            # 移动和重命名图片
            slides_dir = self.output_dir / "slides"
            for img in sorted(slides_dir.glob("slides.*.png")):
                num_str = img.stem.split('.')[-1]
                num = int(num_str)
                new_name = slides_dir / f"slide_{num}.png"
                img.rename(new_name)
            
            images = sorted(slides_dir.glob("slide_*.png"))
            print(f"✅ 渲染完成，共 {len(images)} 张图片")
            return images
        except Exception as e:
            print(f"⚠️ Marp 失败：{e}")
            return []

def main():
    parser = argparse.ArgumentParser(description='自动化教学视频制作工具')
    parser.add_argument('--topic', required=True, help='教学主题')
    parser.add_argument('--audience', default='高中生', help='受众群体')
    parser.add_argument('--output', default=None, help='输出目录（默认 ~/auto-edu-video/{主题}_{时间戳}）')
    parser.add_argument('--keep', action='store_true', default=True, help='保留中间文件（默认保留）')
    args = parser.parse_args()
    
    creator = AutoEduVideo()
    creator.create(topic=args.topic, audience=args.audience, output_dir=args.output, keep=args.keep)

if __name__ == '__main__':
    main()
