#!/usr/bin/env python3
"""
ArXiv论文获取与翻译Agent - cs.AI (人工智能)
功能：
1. 获取当天arXiv cs.AI标签的最新论文
2. 使用GLM-4-Flash翻译总结论文摘要
3. 发送结果到飞书机器人
"""

import os
import re
import json
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import requests
import urllib.request
import urllib.parse

# ==================== 配置 ====================
# 飞书机器人Webhook地址
FEISHU_WEBHOOK = "https://open.feishu.cn/open-apis/bot/v2/hook/67b13e64-2b1a-4112-9f1d-714018779b5f"
# 机器人前缀
BOT_PREFIX = "route_agent小助手-AI"
# GLM-4-Flash API配置
GLM_API_KEY = os.environ.get("GLM_API_KEY", "e2b96d2e0fba4d52a5107a22ad09fc28.nbq23jPe3XhkeB8s")
GLM_API_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
# arXiv API配置
ARXIV_API_URL = "http://export.arxiv.org/api/query"


# ==================== 论文获取模块 ====================

class ArxivClient:
    """arXiv API客户端"""
    
    def __init__(self):
        self.base_url = ARXIV_API_URL
    
    def get_today_cs_papers(self, categories: List[str] = None) -> List[Dict]:
        """
        获取当天指定分类的最新论文
        """
        if categories is None:
            categories = ["cs.AI"]
        
        all_papers = []
        
        for category in categories:
            papers = self._fetch_category(category)
            all_papers.extend(papers)
        
        # 去重（根据arxiv_id）
        seen_ids = set()
        unique_papers = []
        for paper in all_papers:
            if paper.get('arxiv_id') and paper['arxiv_id'] not in seen_ids:
                seen_ids.add(paper['arxiv_id'])
                unique_papers.append(paper)
        
        # 按发布日期排序
        unique_papers.sort(key=lambda x: x.get('published', ''), reverse=True)
        
        return unique_papers
    
    def _fetch_category(self, category: str) -> List[Dict]:
        """获取指定分类的论文"""
        query_params = {
            "search_query": f"cat:{category}",
            "start": 0,
            "max_results": 100,
            "sortBy": "submittedDate",
            "sortOrder": "descending"
        }
        
        url = f"{self.base_url}?{urllib.parse.urlencode(query_params)}"
        print(f"  正在获取 [{category}] ...")
        
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            req = urllib.request.Request(url, headers=headers)
            
            with urllib.request.urlopen(req, timeout=30) as response:
                data = response.read().decode('utf-8')
                papers = self._parse_feed(data)
                print(f"  ✓ [{category}] 获取到 {len(papers)} 篇")
                return papers
        except Exception as e:
            print(f"  ✗ [{category}] 获取失败: {e}")
            return []
    
    def _parse_feed(self, xml_data: str) -> List[Dict]:
        """解析arXiv返回的Atom XML"""
        papers = []
        
        try:
            root = ET.fromstring(xml_data)
            
            # Atom命名空间
            ns = {'atom': 'http://www.w3.org/2005/Atom'}
            
            for entry in root.findall('atom:entry', ns):
                paper = {}
                
                # 获取标题
                title_elem = entry.find('atom:title', ns)
                paper['title'] = self._clean_text(title_elem.text) if title_elem is not None else ""
                
                # 获取摘要
                summary_elem = entry.find('atom:summary', ns)
                paper['summary'] = self._clean_text(summary_elem.text) if summary_elem is not None else ""
                
                # 获取作者
                authors = []
                for author in entry.findall('atom:author', ns):
                    name_elem = author.find('atom:name', ns)
                    if name_elem is not None:
                        authors.append(name_elem.text)
                paper['authors'] = authors
                
                # 获取发布日期
                published_elem = entry.find('atom:published', ns)
                paper['published'] = published_elem.text if published_elem is not None else ""
                
                # 获取论文链接
                paper['url'] = ""
                for link in entry.findall('atom:link', ns):
                    if link.get('type') == 'text/html':
                        paper['url'] = link.get('href', '')
                        break
                
                # 获取arXiv ID
                id_elem = entry.find('atom:id', ns)
                if id_elem is not None:
                    arxiv_id = id_elem.text.split('/')[-1]
                    paper['arxiv_id'] = arxiv_id
                
                papers.append(paper)
            
            print(f"成功解析 {len(papers)} 篇论文")
            return papers
            
        except Exception as e:
            print(f"解析XML失败: {e}")
            return []
    
    def _clean_text(self, text: str) -> str:
        """清理文本中的多余空白"""
        if not text:
            return ""
        return ' '.join(text.split())


# ==================== 翻译总结模块 ====================

class GLMTranslator:
    """GLM-4-Flash翻译器"""
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or GLM_API_KEY
        self.api_url = GLM_API_URL
    
    def translate_and_summarize(self, title: str, abstract: str) -> Dict[str, str]:
        """
        使用GLM-4-Flash翻译并总结论文摘要
        """
        if not self.api_key:
            print("警告: 未设置GLM_API_KEY，跳过翻译")
            return {
                "translated_title": title,
                "summary": "未配置API密钥，无法翻译"
            }
        
        prompt = f"""请将以下学术论文的标题和摘要翻译成中文，并对论文进行简要总结。

标题: {title}

摘要: {abstract}

请按以下格式返回：
【中文标题】：翻译后的中文标题
【核心摘要】：对论文核心内容的简要总结（200字以内）
【关键词】：提取3-5个关键词
"""
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            data = {
                "model": "glm-4-flash",
                "messages": [
                    {"role": "system", "content": "你是一个专业的学术论文翻译助手，擅长将计算机科学领域的论文翻译成流畅的中文，并能准确提炼论文的核心内容。"},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3,
                "max_tokens": 1024
            }
            
            response = requests.post(
                self.api_url,
                headers=headers,
                json=data,
                timeout=60
            )
            
            if response.status_code == 200:
                result = response.json()
                content = result['choices'][0]['message']['content']
                return self._parse_translation(content, title)
            else:
                print(f"GLM API请求失败: {response.status_code} - {response.text}")
                return {
                    "translated_title": title,
                    "summary": f"翻译失败: HTTP {response.status_code}"
                }
                
        except Exception as e:
            print(f"调用GLM API出错: {e}")
            return {
                "translated_title": title,
                "summary": f"翻译出错: {str(e)}"
            }
    
    def _parse_translation(self, content: str, original_title: str) -> Dict[str, str]:
        """解析翻译结果"""
        result = {
            "translated_title": original_title,
            "summary": content
        }
        
        # 尝试提取中文标题
        title_match = re.search(r'【中文标题】[:：]\s*(.+?)(?:\n|$)', content)
        if title_match:
            result["translated_title"] = title_match.group(1).strip()
        
        return result


# ==================== 飞书消息发送模块 ====================

class FeishuBot:
    """飞书机器人客户端"""
    
    def __init__(self, webhook_url: str, prefix: str = ""):
        self.webhook_url = webhook_url
        self.prefix = prefix
    
    def send_papers_report(self, papers: List[Dict], translations: List[Dict]):
        """
        发送论文报告到飞书
        """
        if not papers:
            message = "今天没有找到cs.AI标签的新论文。"
            self._send_text(message)
            return
        
        # 构建富文本卡片内容
        elements = []
        
        # 标题
        today_str = datetime.now().strftime("%Y年%m月%d日")
        header = {
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": f"**📚 {self.prefix} - {today_str} arXiv cs.AI 论文速递**\n\n"
            }
        }
        elements.append(header)
        
        # 论文列表
        for i, (paper, trans) in enumerate(zip(papers, translations), 1):
            authors_str = ", ".join(paper['authors'][:3])
            if len(paper['authors']) > 3:
                authors_str += " 等"
            
            paper_content = f"""**{i}. {trans['translated_title']}**

> **原文标题**: {paper['title']}
> **作者**: {authors_str}
> **arXiv ID**: [{paper['arxiv_id']}]({paper['url']})
> **发布时间**: {paper['published'][:10]}

{trans['summary']}

---
"""
            paper_div = {
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": paper_content
                }
            }
            elements.append(paper_div)
        
        # 构建卡片
        card = {
            "config": {
                "wide_screen_mode": True
            },
            "header": {
                "title": {
                    "tag": "plain_text",
                    "content": f"{self.prefix} - arXiv论文日报"
                },
                "template": "blue"
            },
            "elements": elements
        }
        
        payload = {
            "msg_type": "interactive",
            "card": card
        }
        
        self._send_request(payload)
    
    def _send_text(self, message: str):
        """发送纯文本消息"""
        payload = {
            "msg_type": "text",
            "content": {
                "text": f"【{self.prefix}】{message}"
            }
        }
        self._send_request(payload)
    
    def _send_request(self, payload: Dict):
        """发送请求到飞书"""
        try:
            headers = {
                "Content-Type": "application/json"
            }
            
            response = requests.post(
                self.webhook_url,
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                if result.get('code') == 0:
                    print("✅ 消息发送成功")
                else:
                    print(f"❌ 飞书返回错误: {result}")
            else:
                print(f"❌ 发送失败: HTTP {response.status_code}")
                
        except Exception as e:
            print(f"❌ 发送请求出错: {e}")


# ==================== 主程序 ====================

def main():
    """主入口函数"""
    print("=" * 50)
    print("🚀 ArXiv论文获取与翻译Agent启动 (cs.AI)")
    print("=" * 50)
    
    # 检查API密钥（优先环境变量，其次使用代码中的默认值）
    glm_api_key = os.environ.get("GLM_API_KEY") or GLM_API_KEY
    if not glm_api_key:
        print("⚠️  警告: 未设置GLM_API_KEY")
        print("   请设置: export GLM_API_KEY='your-api-key'")
    else:
        print("✅ GLM API Key已配置")
    
    # 1. 获取论文
    print("\n📥 步骤1: 获取arXiv论文...")
    arxiv_client = ArxivClient()
    papers = arxiv_client.get_today_cs_papers()
    
    if not papers:
        print("未找到论文，发送空报告")
        bot = FeishuBot(FEISHU_WEBHOOK, BOT_PREFIX)
        bot.send_papers_report([], [])
        return
    
    print(f"找到 {len(papers)} 篇论文")
    
    # 自动检测最新日期，并获取该日期的前10篇论文
    if papers:
        latest_date = max(p['published'][:10] for p in papers if p.get('published'))
        papers = [p for p in papers if p.get('published', '').startswith(latest_date)]
        papers = papers[:10]  # 只取前10篇
        print(f"最新日期 {latest_date} 发表的论文: {len(papers)} 篇")
    else:
        print("未找到任何论文")
        return
    
    # 2. 翻译总结
    print("\n🤖 步骤2: 调用GLM-4-Flash翻译总结...")
    translator = GLMTranslator(glm_api_key)
    translations = []
    
    for i, paper in enumerate(papers, 1):
        print(f"  正在处理 {i}/{len(papers)}: {paper['title'][:50]}...")
        trans = translator.translate_and_summarize(paper['title'], paper['summary'])
        translations.append(trans)
    
    # 3. 发送到飞书
    print("\n📤 步骤3: 发送结果到飞书机器人...")
    bot = FeishuBot(FEISHU_WEBHOOK, BOT_PREFIX)
    bot.send_papers_report(papers, translations)
    
    print("\n✅ Agent执行完成!")


if __name__ == "__main__":
    main()
