#!/usr/bin/env python3
"""
Auto-Edu-Video - 自动化教学视频制作工具
修复：智能配图 + TTS 公式发音
"""

import argparse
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
load_dotenv()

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
        # 从环境变量获取 API 密钥
        api_key = os.environ.get('DASHSCOPE_API_KEY')
        if not api_key:
            raise ValueError("DASHSCOPE_API_KEY 环境变量未设置，请在 .env 文件中配置")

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
            'output': {'keep_intermediates': False}
        }
    
    def generate_lesson_script(self, topic, audience):
        print(f"📝 正在生成教案：{topic}（受众：{audience}）")
        
        prompt = f"""你是一个专业的数学/物理教学专家。请为"{topic}"这个知识点生成一份教学幻灯片脚本。

受众群体：{audience}

要求：
1. 输出严格的 JSON 数组格式
2. 每页幻灯片包含：
   - slide_number: 页码
   - title: 标题
   - bullet_points: 要点列表（2-4个，可包含LaTeX公式如$a^2+b^2=c^2$）
   - voiceover: 逐字稿（用于PPT展示，可包含LaTeX公式）
   - image_description: 配图描述（描述需要什么图形）
   - image_type: 图片类型（diagram/公式/图表/示意图/标题/无）
3. 公式使用 LaTeX 格式，用 $ 包裹
4. 语言生动有趣，适合{audience}理解
5. 8-10 页幻灯片
6. image_description 要具体描述图形内容，如"直角三角形，标注三边a,b,c"或"物体受力分析图，显示力F和加速度a"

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
        images_dir = self.work_dir / "generated_images"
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
                abs_path = os.path.abspath(image_path)
                md_content += f"""# {title}

<div class="columns">

<div>

{points}

</div>

<div class="image-container">

![]({abs_path})

</div>

</div>

---

"""
            else:
                md_content += f"""# {title}

{points}

---

"""
        
        md_path = self.work_dir / "slides.md"
        with open(md_path, 'w', encoding='utf-8') as f:
            f.write(md_content)
        
        json_path = self.work_dir / "lesson_data.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(lesson_data, f, ensure_ascii=False, indent=2)
        
        print(f"✅ Markdown 已保存")
        return md_path
    
    async def generate_tts_audio(self, lesson_data):
        print("🎙️  正在生成语音...")
        voice = self.config['tts']['voice']
        audio_files = []
        
        for slide in lesson_data:
            slide_num = slide['slide_number']
            # 使用 TTS 友好的语音文本（转换公式）
            voiceover = slide.get('voiceover_tts', slide.get('voiceover', ''))
            if not voiceover:
                voiceover = slide.get('voiceover', '')
            
            audio_path = self.work_dir / f"audio_{slide_num}.mp3"
            print(f"  生成第 {slide_num} 页语音...")
            try:
                communicate = edge_tts.Communicate(voiceover, voice)
                await communicate.save(str(audio_path))
                audio_files.append(audio_path)
            except Exception as e:
                print(f"  ⚠️ TTS 失败：{e}")
                # 创建静音音频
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
            img_path = self.work_dir / f"slide_{slide_num}.png"
            clip_path = self.work_dir / f"clip_{i}.mp4"
            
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
        output_path = self.output_dir / f"lesson_{timestamp}.mp4"
        
        list_file = self.work_dir / "clips.txt"
        with open(list_file, 'w') as f:
            for clip in clips:
                f.write(f"file '{clip}'\n")
        
        cmd = ['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(list_file), '-c', 'copy', str(output_path)]
        subprocess.run(cmd, capture_output=True)
        
        print(f"✅ 视频合成完成：{output_path}")
        return output_path
    
    def cleanup(self, keep=False):
        if keep:
            print(f"ℹ️  保留中间文件：{self.work_dir}")
            return
        
        print("🧹 清理中间文件...")
        for pattern in ['slide_*.png', 'audio_*.mp3', 'clip_*.mp4', 'clips.txt', 'slides.md']:
            for f in self.work_dir.glob(pattern):
                f.unlink()
        print("✅ 清理完成")
    
    def create(self, topic, audience="高中生", output_dir=None, keep=False):
        print(f"\n🎓 Auto-Edu-Video 启动")
        print(f"   主题：{topic}")
        print(f"   受众：{audience}")
        print(f"   模型：{self.config['llm']['model']}\n")
        
        base_output = Path(output_dir or "./output").resolve()
        base_output.mkdir(parents=True, exist_ok=True)
        import tempfile
        self.work_dir = Path(tempfile.mkdtemp(prefix=f"edu_video_{datetime.now().strftime('%Y%m%d_%H%M%S')}_"))
        self.output_dir = base_output
        
        try:
            # 1. 生成教案
            self.lesson_data = self.generate_lesson_script(topic, audience)
            
            # 2. 转换公式为 TTS 友好文本
            print("🔄 转换公式为语音文本...")
            self.lesson_data = FormulaConverter.convert_lesson_for_tts(self.lesson_data)
            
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
            
            # 8. 清理
            self.cleanup(keep=keep)
            
            print(f"\n🎉 完成！视频已保存至：{final_video}")
            print(f"   文件大小：{os.path.getsize(final_video) / 1024 / 1024:.2f} MB")
            if keep:
                print(f"   中间文件目录：{self.work_dir}")
            return str(final_video)
        except Exception as e:
            print(f"\n❌ 发生错误：{e}")
            import traceback
            traceback.print_exc()
            raise
        finally:
            if not keep:
                try:
                    shutil.rmtree(self.work_dir)
                except:
                    pass
    
    def render_slides_to_images(self, md_path):
        print("🖼️  正在渲染幻灯片图片...")
        cmd = ['marp', '--images', 'png', '--image-scale', '2', '--allow-local-files', str(md_path)]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60, cwd=str(self.work_dir))
            print(f"   Marp: {result.stdout.strip()[:200]}")
            
            for img in sorted(self.work_dir.glob("slides.*.png")):
                num_str = img.stem.split('.')[-1]
                num = int(num_str)
                new_name = self.work_dir / f"slide_{num}.png"
                img.rename(new_name)
            
            images = sorted(self.work_dir.glob("slide_*.png"))
            print(f"✅ 渲染完成，共 {len(images)} 张图片")
            return images
        except Exception as e:
            print(f"⚠️ Marp 失败：{e}")
            return []

def main():
    parser = argparse.ArgumentParser(description='自动化教学视频制作工具')
    parser.add_argument('--topic', required=True, help='教学主题')
    parser.add_argument('--audience', default='高中生', help='受众群体')
    parser.add_argument('--output', default='./output', help='输出目录')
    parser.add_argument('--keep', action='store_true', help='保留中间文件')
    args = parser.parse_args()
    
    creator = AutoEduVideo()
    creator.create(topic=args.topic, audience=args.audience, output_dir=args.output, keep=args.keep)

if __name__ == '__main__':
    main()
