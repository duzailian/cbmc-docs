#!/usr/bin/env python3
"""
CBMC HTML文档转换为PDF工具
将html文件夹下的所有HTML文档转换为单个PDF文件
"""

import os
import sys
import time
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import re

class CBMCToPDFConverter:
    def __init__(self, html_dir="html", output_pdf="cbmc_documentation.pdf"):
        self.html_dir = Path(html_dir)
        self.output_pdf = output_pdf
        self.styles = getSampleStyleSheet()
        self.setup_styles()

    def setup_styles(self):
        """设置PDF样式"""
        # 检查并添加自定义样式（使用唯一名称避免冲突）
        if 'CBMC_Title' not in self.styles:
            self.styles.add(ParagraphStyle(
                name='CBMC_Title',
                parent=self.styles['Heading1'],
                fontSize=18,
                spaceAfter=12,
                textColor='#2C3E50'
            ))

        if 'CBMC_Subtitle' not in self.styles:
            self.styles.add(ParagraphStyle(
                name='CBMC_Subtitle',
                parent=self.styles['Heading2'],
                fontSize=14,
                spaceAfter=8,
                textColor='#34495E'
            ))

        if 'CBMC_Code' not in self.styles:
            self.styles.add(ParagraphStyle(
                name='CBMC_Code',
                parent=self.styles['Code'],
                fontSize=9,
                fontName='Courier',
                textColor='#2C3E50',
                backColor='#F8F9FA',
                borderPadding=5,
                leftIndent=10
            ))

        if 'CBMC_NormalText' not in self.styles:
            self.styles.add(ParagraphStyle(
                name='CBMC_NormalText',
                parent=self.styles['Normal'],
                fontSize=10,
                spaceAfter=6,
                textColor='#2C3E50'
            ))

    def clean_html_content(self, html_content):
        """清理HTML内容，移除不需要的元素"""
        soup = BeautifulSoup(html_content, 'html.parser')

        # 移除不需要的元素
        elements_to_remove = [
            'script', 'style', 'nav', 'header', 'footer',
            '.navpath', '.footer', '#side-nav', '#top'
        ]

        for element in elements_to_remove:
            for tag in soup.select(element):
                tag.decompose()

        # 移除所有链接的href属性，避免PDF中的链接问题
        for a_tag in soup.find_all('a'):
            if 'href' in a_tag.attrs:
                del a_tag.attrs['href']

        return soup

    def extract_main_content(self, soup):
        """提取主要内容区域"""
        # 尝试查找主要内容区域
        content_selectors = [
            '.contents', '.textblock', '.doc-content',
            '#doc-content', '.page-content', 'main'
        ]

        for selector in content_selectors:
            content = soup.select_one(selector)
            if content:
                return content

        # 如果没有找到特定区域，返回整个body
        return soup.find('body') or soup

    def html_to_paragraphs(self, html_content, base_url=""):
        """将HTML内容转换为ReportLab段落"""
        soup = self.clean_html_content(html_content)
        main_content = self.extract_main_content(soup)

        if not main_content:
            return []

        elements = []

        # 处理标题
        for i in range(1, 6):
            for header in main_content.find_all(f'h{i}'):
                text = header.get_text().strip()
                if text:
                    style_name = f'Heading{i}'
                    elements.append(Paragraph(text, self.styles[style_name]))

        # 处理段落
        for p in main_content.find_all('p'):
            text = p.get_text().strip()
            if text:
                elements.append(Paragraph(text, self.styles['CBMC_NormalText']))

        # 处理列表
        for ul in main_content.find_all('ul'):
            for li in ul.find_all('li'):
                text = f"• {li.get_text().strip()}"
                elements.append(Paragraph(text, self.styles['CBMC_NormalText']))

        # 处理代码块
        for pre in main_content.find_all('pre'):
            text = pre.get_text().strip()
            if text:
                elements.append(Paragraph(text, self.styles['CBMC_Code']))

        # 添加间距
        if elements:
            elements.append(Spacer(1, 12))

        return elements

    def get_all_html_files(self):
        """获取所有HTML文件"""
        html_files = list(self.html_dir.glob("*.html"))
        html_files.sort()

        # 将index.html放在第一位
        index_file = self.html_dir / "index.html"
        if index_file in html_files:
            html_files.remove(index_file)
            html_files.insert(0, index_file)

        return html_files

    def convert_file(self, file_path):
        """转换单个HTML文件"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                html_content = f.read()

            print(f"正在转换: {file_path.name}")

            # 获取文件名作为标题
            title = file_path.stem.replace('_', ' ').title()
            elements = []

            # 添加文件标题
            elements.append(Paragraph(title, self.styles['CBMC_Title']))
            elements.append(Spacer(1, 12))

            # 转换内容
            content_elements = self.html_to_paragraphs(html_content)
            elements.extend(content_elements)

            # 添加分页符
            elements.append(PageBreak())

            return elements

        except Exception as e:
            print(f"转换文件 {file_path} 时出错: {e}")
            return []

    def create_pdf(self):
        """创建PDF文档"""
        print("开始转换CBMC文档为PDF...")

        # 获取所有HTML文件
        html_files = self.get_all_html_files()
        print(f"找到 {len(html_files)} 个HTML文件")

        if not html_files:
            print("没有找到HTML文件")
            return False

        # 创建PDF文档
        doc = SimpleDocTemplate(
            self.output_pdf,
            pagesize=A4,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=72
        )

        # 收集所有元素
        all_elements = []

        # 添加封面
        cover_elements = self.create_cover()
        all_elements.extend(cover_elements)

        # 转换每个文件
        for html_file in html_files:
            file_elements = self.convert_file(html_file)
            all_elements.extend(file_elements)

        # 生成PDF
        try:
            doc.build(all_elements)
            print(f"PDF生成成功: {self.output_pdf}")
            return True
        except Exception as e:
            print(f"生成PDF时出错: {e}")
            return False

    def create_cover(self):
        """创建封面"""
        elements = []

        # 标题
        elements.append(Spacer(1, 3*inch))
        elements.append(Paragraph("CBMC Documentation", self.styles['CBMC_Title']))
        elements.append(Spacer(1, 0.5*inch))
        elements.append(Paragraph("Complete API Reference", self.styles['CBMC_Subtitle']))
        elements.append(Spacer(1, inch))

        # 生成信息
        elements.append(Paragraph(f"Generated on: {time.strftime('%Y-%m-%d %H:%M:%S')}",
                                self.styles['CBMC_NormalText']))
        elements.append(Paragraph(f"Source: {self.html_dir}",
                                self.styles['CBMC_NormalText']))

        elements.append(PageBreak())
        return elements

def main():
    """主函数"""
    converter = CBMCToPDFConverter()

    if converter.create_pdf():
        print(f"\n转换完成！PDF文件已保存为: {converter.output_pdf}")
        print(f"文件大小: {Path(converter.output_pdf).stat().st_size / 1024 / 1024:.2f} MB")
    else:
        print("转换失败！")
        sys.exit(1)

if __name__ == "__main__":
    main()
