#!/usr/bin/env python3
"""
几何图形生成器 - 为数学/物理教学视频生成配图
使用 macOS 系统中文字体
智能配图：根据内容生成匹配的图形
"""

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np
from pathlib import Path
import os

# 配置中文字体
def setup_chinese_font():
    font_paths = [
        '/System/Library/Fonts/STHeiti Medium.ttc',
        '/System/Library/Fonts/Hiragino Sans GB.ttc',
    ]
    for font_path in font_paths:
        if os.path.exists(font_path):
            try:
                font = fm.FontProperties(fname=font_path)
                plt.rcParams['font.sans-serif'] = [font_path, 'STHeiti', 'Hiragino Sans GB']
                plt.rcParams['axes.unicode_minus'] = False
                print(f"   ✅ 使用中文字体：{font_path}")
                return font
            except:
                continue
    print("   ⚠️ 未找到中文字体，使用默认字体")
    return None

CHINESE_FONT = setup_chinese_font()

class GeometryGenerator:
    def __init__(self, output_dir):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
    def generate_image(self, slide_data, slide_num):
        """根据幻灯片数据生成配图"""
        image_type = slide_data.get('image_type', '')
        image_desc = slide_data.get('image_description', '')
        
        # 智能判断是否需要配图
        if not self._should_generate_image(slide_data):
            print(f"   ⚠️ 跳过第 {slide_num} 页（无需配图）")
            return None
        
        # 根据内容智能选择图形类型
        content_type = self._get_image_type_from_content(slide_data)
        
        try:
            img_path = self.output_dir / f"image_{slide_num}.png"
            
            # 根据内容类型生成对应的图形
            if content_type == 'physics_force':
                self._draw_force_diagram(slide_data, img_path)
            elif content_type == 'right_triangle':
                self._draw_right_triangle(slide_data, img_path)
            elif content_type == 'circle':
                self._draw_circle(slide_data, img_path)
            elif content_type == 'function_graph':
                self._draw_function(slide_data, img_path)
            elif content_type == 'formula':
                self._draw_formula(slide_data, img_path)
            elif content_type == 'flowchart':
                self._draw_flowchart(slide_data, img_path)
            elif content_type == 'chart':
                self._draw_chart(slide_data, img_path)
            else:
                self._draw_generic(slide_data, img_path)
            
            return str(img_path)
        except Exception as e:
            print(f"  ⚠️ 图形生成失败：{e}")
            return None
    
    def _should_generate_image(self, slide_data):
        """智能判断是否需要配图"""
        image_type = slide_data.get('image_type', '')
        image_desc = slide_data.get('image_description', '').lower()
        title = slide_data.get('title', '').lower()
        bullets = ' '.join(slide_data.get('bullet_points', [])).lower()
        
        if image_type == '无':
            return False
        
        if image_type == '标题':
            return True
        
        content = f"{title} {image_desc} {bullets}"
        keywords = ['三角形', '直角', '圆', '力', '加速度', '函数', '图像', '公式', '图表', '流程']
        for kw in keywords:
            if kw in content:
                return True
        
        return image_desc and len(image_desc) > 5
    
    def _get_image_type_from_content(self, slide_data):
        """根据内容智能判断图片类型"""
        title = slide_data.get('title', '').lower()
        desc = slide_data.get('image_description', '').lower()
        bullets = ' '.join(slide_data.get('bullet_points', [])).lower()
        content = f"{title} {desc} {bullets}"
        
        # 物理力学
        if any(k in content for k in ['力', '受力', '牛顿', '加速度', 'f=', '物体', '运动']):
            return 'physics_force'
        
        # 几何图形
        if any(k in content for k in ['三角形', '直角', '勾股']):
            return 'right_triangle'
        if any(k in content for k in ['圆', '半径']):
            return 'circle'
        
        # 函数图像
        if any(k in content for k in ['函数', '图像', '曲线']):
            return 'function_graph'
        
        # 公式
        if any(k in content for k in ['公式', '定理', '方程']):
            return 'formula'
        
        return 'generic'
    
    def _draw_force_diagram(self, slide_data, output_path):
        """绘制力的示意图（物理）"""
        fig, ax = plt.subplots(figsize=(8, 6), dpi=150)
        
        # 绘制一个方块（物体）
        rect = plt.Rectangle((-1, -0.5), 2, 1, fill=True, facecolor='#E8F4F8', edgecolor='blue', linewidth=2)
        ax.add_patch(rect)
        ax.text(0, 0, 'Object\n(m)', ha='center', va='center', fontsize=14, fontweight='bold')
        
        # 绘制力 F
        ax.annotate('', xy=(3, 0), xytext=(1, 0),
                   arrowprops=dict(arrowstyle='->', color='red', lw=3))
        ax.text(2.5, 0.3, 'F (Force)', fontsize=14, color='red')
        
        # 绘制加速度 a
        ax.annotate('', xy=(0, -2), xytext=(0, -0.5),
                   arrowprops=dict(arrowstyle='->', color='green', lw=3))
        ax.text(0.3, -1.5, 'a (acceleration)', fontsize=12, color='green')
        
        ax.set_xlim(-3, 5)
        ax.set_ylim(-3, 3)
        ax.set_aspect('equal')
        ax.axis('off')
        ax.set_title('Newton\'s Second Law: F = ma', fontsize=16, pad=20)
        
        self._save_figure(fig, output_path)
    
    def _draw_right_triangle(self, slide_data, output_path):
        """绘制直角三角形"""
        fig, ax = plt.subplots(figsize=(8, 6), dpi=150)
        
        A = np.array([0, 0])
        B = np.array([4, 0])
        C = np.array([0, 3])
        
        triangle = plt.Polygon([A, B, C], fill=False, edgecolor='blue', linewidth=3)
        ax.add_patch(triangle)
        
        ax.plot(A[0], A[1], 'ro', markersize=8)
        ax.plot(B[0], B[1], 'ro', markersize=8)
        ax.plot(C[0], C[1], 'ro', markersize=8)
        
        ax.text(2, -0.4, 'a', ha='center', fontsize=14)
        ax.text(-0.4, 1.5, 'b', va='center', fontsize=14, rotation=90)
        ax.text(2.2, 1.7, 'c', fontsize=14)
        
        ax.text(-0.3, -0.3, 'A', fontsize=12)
        ax.text(4.2, -0.3, 'B', fontsize=12)
        ax.text(-0.3, 3.2, 'C', fontsize=12)
        
        rect_size = 0.4
        ax.plot([0, rect_size, rect_size], [rect_size, rect_size, 0], 'k-', linewidth=1)
        
        ax.set_xlim(-1.5, 5)
        ax.set_ylim(-1, 4)
        ax.set_aspect('equal')
        ax.axis('off')
        ax.set_title('Right Triangle: a² + b² = c²', fontsize=16, pad=20)
        
        self._save_figure(fig, output_path)
    
    def _draw_circle(self, slide_data, output_path):
        """绘制圆"""
        fig, ax = plt.subplots(figsize=(8, 6), dpi=150)
        
        circle = plt.Circle((0, 0), 2, fill=False, edgecolor='blue', linewidth=3)
        ax.add_patch(circle)
        
        ax.plot([0, 2], [0, 0], 'r--', linewidth=2)
        ax.text(1, 0.2, 'r', ha='center', fontsize=14)
        ax.plot(0, 0, 'ro', markersize=8)
        ax.text(0, -0.3, 'O', ha='center', fontsize=12)
        
        ax.set_xlim(-3, 3)
        ax.set_ylim(-3, 3)
        ax.set_aspect('equal')
        ax.axis('off')
        ax.set_title('Circle', fontsize=16, pad=20)
        
        self._save_figure(fig, output_path)
    
    def _draw_function(self, slide_data, output_path):
        """绘制函数图像"""
        fig, ax = plt.subplots(figsize=(8, 6), dpi=150)
        
        x = np.linspace(-3, 3, 400)
        y = x ** 2
        
        ax.plot(x, y, 'b-', linewidth=2)
        ax.axhline(y=0, color='k', linewidth=0.5)
        ax.axvline(x=0, color='k', linewidth=0.5)
        ax.grid(True, alpha=0.3)
        ax.set_title('y = x²', fontsize=16, pad=20)
        ax.set_xlabel('x')
        ax.set_ylabel('y')
        
        self._save_figure(fig, output_path)
    
    def _draw_formula(self, slide_data, output_path):
        """生成公式展示图"""
        fig, ax = plt.subplots(figsize=(8, 4), dpi=150)
        ax.axis('off')
        
        formula = slide_data.get('bullet_points', ['Formula'])[0]
        formula = formula.replace('$', '').replace('^', '**')
        
        ax.text(0.5, 0.5, formula, ha='center', va='center', fontsize=24)
        ax.set_title('Formula', fontsize=18, pad=20)
        
        self._save_figure(fig, output_path)
    
    def _draw_flowchart(self, slide_data, output_path):
        """生成流程图"""
        fig, ax = plt.subplots(figsize=(8, 5), dpi=150)
        ax.axis('off')
        
        boxes = [(0.5, 0.7, 'Step 1'), (0.5, 0.5, 'Step 2'), (0.5, 0.3, 'Step 3')]
        
        for i, (x, y, text) in enumerate(boxes):
            rect = plt.Rectangle((x-0.15, y-0.08), 0.3, 0.16, 
                                 fill=True, facecolor='#667eea', edgecolor='white', linewidth=2)
            ax.add_patch(rect)
            ax.text(x, y, text, ha='center', va='center', fontsize=12, color='white', fontweight='bold')
            if i < len(boxes) - 1:
                ax.annotate('', xy=(x, y-0.15), xytext=(x, y+0.08),
                           arrowprops=dict(arrowstyle='->', color='gray', lw=2))
        
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_title('Flow Chart', fontsize=16, pad=20)
        
        self._save_figure(fig, output_path)
    
    def _draw_chart(self, slide_data, output_path):
        """生成统计图表"""
        fig, ax = plt.subplots(figsize=(8, 5), dpi=150)
        
        categories = ['A', 'B', 'C', 'D']
        values = [23, 45, 56, 78]
        
        ax.bar(categories, values, color=['#667eea', '#764ba2', '#f093fb', '#f5576c'])
        ax.set_ylabel('Value')
        ax.set_title('Data Comparison', fontsize=16, pad=20)
        ax.grid(axis='y', alpha=0.3)
        
        self._save_figure(fig, output_path)
    
    def _draw_generic(self, slide_data, output_path):
        """通用示意图"""
        fig, ax = plt.subplots(figsize=(8, 5), dpi=150)
        ax.axis('off')
        
        title = slide_data.get('title', 'Lesson')
        ax.text(0.5, 0.5, title, ha='center', va='center', fontsize=24, fontweight='bold', color='#333')
        ax.axhline(y=0.4, xmin=0.2, xmax=0.8, color='#667eea', linewidth=3)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        
        self._save_figure(fig, output_path)
    
    def _save_figure(self, fig, output_path):
        """保存图形"""
        plt.tight_layout()
        plt.savefig(str(output_path), dpi=150, bbox_inches='tight', facecolor='white', edgecolor='none')
        plt.close(fig)
        print(f"   ✅ 生成图片：{output_path.name}")


def generate_images_for_lesson(lesson_data, output_dir):
    """为整个教案生成所有配图"""
    generator = GeometryGenerator(output_dir)
    image_paths = {}
    for slide in lesson_data:
        slide_num = slide.get('slide_number', 0)
        img_path = generator.generate_image(slide, slide_num)
        if img_path:
            image_paths[slide_num] = img_path
    return image_paths
