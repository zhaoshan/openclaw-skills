#!/usr/bin/env python3
"""
数学/物理公式转换器
将 LaTeX 公式转换为适合 TTS 朗读的文本
"""

import re

class FormulaConverter:
    """将数学公式转换为语音友好的文本"""
    
    @staticmethod
    def latex_to_tts(latex_text):
        """将 LaTeX 公式转换为 TTS 友好的文本"""
        if not latex_text:
            return latex_text
            
        text = latex_text
        
        # 移除 $ 符号（避免被读成"美元"）
        text = text.replace('$', ' ')
        
        # 转换上标
        text = re.sub(r'(\w+)\^\{([^}]+)\}', r'\1的\2次方', text)
        text = re.sub(r'(\w+)\^(\w)', r'\1的\2次方', text)
        
        # 转换下标
        text = re.sub(r'(\w+)_\{([^}]+)\}', r'\1\2', text)
        text = re.sub(r'(\w+)_(\w)', r'\1\2', text)
        
        # 转换常见数学符号
        replacements = {
            '=': '等于',
            '+': '加',
            '-': '减',
            '*': '乘',
            '\\times': '乘',
            '\\cdot': '乘',
            '/': '除以',
            '\\div': '除以',
            '\\frac': '分数',
            '\\sqrt': '根号',
            '\\pi': '派',
            '\\alpha': '阿尔法',
            '\\beta': '贝塔',
            '\\gamma': '伽马',
            '\\theta': '西塔',
            '\\Delta': '德尔塔',
            '\\sum': '求和',
            '\\int': '积分',
            '\\infty': '无穷',
            '\\rightarrow': '趋向于',
            '\\approx': '约等于',
            '\\neq': '不等于',
            '\\leq': '小于等于',
            '\\geq': '大于等于',
            '\\pm': '正负',
            '\\angle': '角',
            '\\triangle': '三角形',
            '\\circ': '度',
            '^': '的',
            '_': '',
            '{': '',
            '}': '',
            '\\': '',
        }
        
        for old, new in replacements.items():
            text = text.replace(old, new)
        
        # 清理多余空格
        text = re.sub(r'\s+', ' ', text).strip()
        
        return text
    
    @staticmethod
    def convert_lesson_for_tts(lesson_data):
        """为整个教案生成 TTS 友好的 voiceover"""
        for slide in lesson_data:
            voiceover = slide.get('voiceover', '')
            tts_voiceover = FormulaConverter.latex_to_tts(voiceover)
            slide['voiceover_tts'] = tts_voiceover
        return lesson_data


if __name__ == '__main__':
    test_cases = [
        "$a^2 + b^2 = c^2$",
        "根据公式 $F=ma$，力等于质量乘以加速度",
        "$\\Delta v = v_t - v_0$",
    ]
    
    for text in test_cases:
        converted = FormulaConverter.latex_to_tts(text)
        print(f"原文: {text}")
        print(f"TTS:  {converted}")
        print()
