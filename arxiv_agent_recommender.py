#!/usr/bin/env python3
"""
ArXiv智能推荐Agent - 按主题分类推荐优质论文
功能：
1. 获取cs.IG最新论文
2. 使用GLM-4评估论文质量并分类
3. 按主题排序推荐（AI Agent设计应用、模型架构设计）
4. 发送中文摘要到飞书
"""

import os
import re
import json
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import List, Dict, Optional, Tuple
import requests
import urllib.request
import urllib.parse

# ==================== 配置 ====================
FEISHU_WEBHOOK = "https://open.feishu.cn/open-apis/bot/v2/hook/8d518060-71a9-4e32-aec3-a6d5c74056fc"
BOT_PREFIX = "route_agent小助手-智能推荐"
GLM_API_KEY = os.environ.get("GLM_API_KEY", "e2b96d2e0fba4d52a5107a22ad09fc28.nbq23jPe3XhkeB8s")
GLM_API_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
ARXIV_API_URL = "http://export.arxiv.org/api/query"

# 主题配置
TOPICS = {
    "ai_agent": {
        "name": "🤖 AI Agent设计与应用",
        "keywords": ["agent", "multi-agent", "autonomous", "llm agent", "tool use", "planning", "reasoning", "action"],
        "max_papers": 30
    },
    "model_architecture": {
        "name": "🏗️ 模型架构设计",
        "keywords": ["architecture", "transformer", "attention", "moe", "mixture of experts", "efficient", "scaling", "distillation"],
        "max_papers": 30
    }
}


class ArxivClient:
    """arXiv API客户端"""
    
    def __init__(self):
        self.base_url = ARXIV_API_URL
    
    def get_latest_papers(self, category: str = "cs.IG", max_results: int = 200) -> List[Dict]:
        """获取最新论文"""
        query_params = {
            "search_query": f"cat:{category}",
            "start": 0,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending"
        }
        
        url = f"{self.base_url}?{urllib.parse.urlencode(query_params)}"
        print(f"📥 正在获取 [{category}] 论文...")
        
        try:
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
            req = urllib.request.Request(url, headers=headers)
            
            with urllib.request.urlopen(req, timeout=30) as response:
                data = response.read().decode('utf-8')
                papers = self._parse_feed(data)
                print(f"✅ 获取到 {len(papers)} 篇论文")
                return papers
        except Exception as e:
            print(f"❌ 获取失败: {e}")
            return []
    
    def _parse_feed(self, xml_data: str) -> List[Dict]:
        """解析Atom XML"""
        papers = []
        try:
            root = ET.fromstring(xml_data)
            ns = {'atom': 'http://www.w3.org/2005/Atom'}
            
            for entry in root.findall('atom:entry', ns):
                paper = {}
                
                title_elem = entry.find('atom:title', ns)
                paper['title'] = self._clean_text(title_elem.text) if title_elem is not None else ""
                
                summary_elem = entry.find('atom:summary', ns)
                paper['summary'] = self._clean_text(summary_elem.text) if summary_elem is not None else ""
                
                authors = []
                affiliations = []
                for author in entry.findall('atom:author', ns):
                    name_elem = author.find('atom:name', ns)
                    if name_elem is not None:
                        authors.append(name_elem.text)
                        # 尝试从作者名推断机构（简化处理）
                        if any(x in name_elem.text.lower() for x in ['google', 'openai', 'microsoft', 'deepmind', 'meta', 'stanford', 'mit', 'berkeley']):
                            affiliations.append("top_tier")
                paper['authors'] = authors
                paper['affiliations'] = affiliations
                
                published_elem = entry.find('atom:published', ns)
                paper['published'] = published_elem.text if published_elem is not None else ""
                
                paper['url'] = ""
                for link in entry.findall('atom:link', ns):
                    if link.get('type') == 'text/html':
                        paper['url'] = link.get('href', '')
                        break
                
                id_elem = entry.find('atom:id', ns)
                if id_elem is not None:
                    paper['arxiv_id'] = id_elem.text.split('/')[-1]
                
                papers.append(paper)
            
            return papers
        except Exception as e:
            print(f"解析XML失败: {e}")
            return []
    
    def _clean_text(self, text: str) -> str:
        if not text:
            return ""
        return ' '.join(text.split())


class PaperEvaluator:
    """论文评估器 - 使用GLM评估质量和分类"""
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or GLM_API_KEY
        self.api_url = GLM_API_URL
    
    def evaluate_and_classify(self, paper: Dict) -> Optional[Dict]:
        """评估单篇论文并分类"""
        if not self.api_key:
            return None
        
        prompt = f"""请评估以下论文，判断其质量和所属主题。

标题: {paper['title']}
摘要: {paper['summary']}
作者: {', '.join(paper['authors'][:5])}

请从以下维度评估（1-10分）：
1. 创新性 (novelty)
2. 实用性 (practicality)  
3. 技术深度 (technical_depth)
4. 影响力潜力 (impact)

然后判断该论文最可能属于哪个主题：
- ai_agent: AI Agent设计与应用
- model_architecture: 模型架构设计
- other: 其他

请以JSON格式返回：
{{
    "scores": {{
        "novelty": 8,
        "practicality": 7,
        "technical_depth": 8,
        "impact": 7
    }},
    "total_score": 30,
    "topic": "ai_agent",
    "confidence": 0.85,
    "reason": "简要说明分类理由"
}}
"""
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            data = {
                "model": "glm-4-flash",
                "messages": [
                    {"role": "system", "content": "你是一个专业的学术论文评审专家，擅长评估计算机科学领域论文的质量和创新性。请严格按照JSON格式返回结果。"},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3,
                "max_tokens": 1024
            }
            
            response = requests.post(self.api_url, headers=headers, json=data, timeout=60)
            
            if response.status_code == 200:
                result = response.json()
                content = result['choices'][0]['message']['content']
                return self._parse_evaluation(content, paper)
            else:
                print(f"API请求失败: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"评估出错: {e}")
            return None
    
    def _parse_evaluation(self, content: str, paper: Dict) -> Dict:
        """解析评估结果"""
        try:
            # 提取JSON
            json_match = re.search(r'\{[\s\S]*\}', content)
            if json_match:
                eval_data = json.loads(json_match.group())
                return {
                    'paper': paper,
                    'scores': eval_data.get('scores', {}),
                    'total_score': eval_data.get('total_score', 0),
                    'topic': eval_data.get('topic', 'other'),
                    'confidence': eval_data.get('confidence', 0),
                    'reason': eval_data.get('reason', '')
                }
        except:
            pass
        
        # 默认返回
        return {
            'paper': paper,
            'scores': {'novelty': 5, 'practicality': 5, 'technical_depth': 5, 'impact': 5},
            'total_score': 20,
            'topic': 'other',
            'confidence': 0.5,
            'reason': '解析失败，使用默认评分'
        }
    
    def translate_summary(self, paper: Dict) -> str:
        """翻译论文摘要"""
        prompt = f"""请将以下论文标题和摘要翻译成中文，并提供简要总结。

标题: {paper['title']}
摘要: {paper['summary']}

请按以下格式：
【中文标题】：翻译后的标题
【核心内容】：200字以内的核心内容总结
【创新点】：主要创新点
"""
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            data = {
                "model": "glm-4-flash",
                "messages": [
                    {"role": "system", "content": "你是学术论文翻译专家。"},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3,
                "max_tokens": 1024
            }
            
            response = requests.post(self.api_url, headers=headers, json=data, timeout=60)
            
            if response.status_code == 200:
                result = response.json()
                return result['choices'][0]['message']['content']
            
        except Exception as e:
            print(f"翻译出错: {e}")
        
        return f"翻译失败\n\n原文标题: {paper['title']}\n\n原文摘要: {paper['summary'][:200]}..."


class FeishuBot:
    """飞书机器人"""
    
    def __init__(self, webhook_url: str, prefix: str = ""):
        self.webhook_url = webhook_url
        self.prefix = prefix
    
    def send_topic_report(self, topic_key: str, topic_name: str, papers: List[Dict]):
        """发送主题报告"""
        if not papers:
            return
        
        elements = []
        today_str = datetime.now().strftime("%Y年%m月%d日")
        
        # 标题
        header = {
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": f"**{topic_name}**\n*{self.prefix} - {today_str}*\n📊 共推荐 {len(papers)} 篇优质论文\n\n"
            }
        }
        elements.append(header)
        
        # 论文列表
        for i, item in enumerate(papers, 1):
            paper = item['paper']
            scores = item['scores']
            
            authors_str = ", ".join(paper['authors'][:3])
            if len(paper['authors']) > 3:
                authors_str += " 等"
            
            # 评分星星
            score = item.get('total_score', 0)
            stars = "⭐" * min(int(score / 6), 5)
            
            paper_content = f"""**{i}. {paper['title']}** {stars}

> **作者**: {authors_str}
> **评分**: 创新{scores.get('novelty', 0)}/实用{scores.get('practicality', 0)}/深度{scores.get('technical_depth', 0)}/影响{scores.get('impact', 0)}
> **链接**: [{paper['arxiv_id']}]({paper['url']})

{item.get('translation', '翻译加载中...')}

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
        
        card = {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {
                    "tag": "plain_text",
                    "content": f"{self.prefix} - {topic_name}"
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
    
    def _send_request(self, payload: Dict):
        """发送请求"""
        try:
            headers = {"Content-Type": "application/json"}
            response = requests.post(self.webhook_url, headers=headers, json=payload, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                if result.get('code') == 0:
                    print(f"✅ {payload.get('topic', '消息')} 发送成功")
                else:
                    print(f"❌ 飞书错误: {result}")
            else:
                print(f"❌ HTTP错误: {response.status_code}")
        except Exception as e:
            print(f"❌ 发送出错: {e}")


def main():
    """主函数"""
    print("=" * 60)
    print("🚀 ArXiv智能推荐Agent启动")
    print("=" * 60)
    
    # 初始化
    arxiv_client = ArxivClient()
    evaluator = PaperEvaluator()
    bot = FeishuBot(FEISHU_WEBHOOK, BOT_PREFIX)
    
    # 1. 获取论文
    print("\n📥 步骤1: 获取论文...")
    papers = arxiv_client.get_latest_papers("cs.AI", max_results=200)
    
    if not papers:
        print("❌ 未获取到论文")
        return
    
    # 获取最新日期的论文
    if not papers:
        print("❌ 未获取到论文")
        return
    latest_date = max(p['published'][:10] for p in papers if p.get('published'))
    papers = [p for p in papers if p.get('published', '').startswith(latest_date)]
    print(f"📅 最新日期 {latest_date} 共有 {len(papers)} 篇论文")
    
    # 2. 评估和分类
    print(f"\n🤖 步骤2: 评估和分类论文 (共{len(papers)}篇)...")
    
    topic_papers = {
        "ai_agent": [],
        "model_architecture": [],
        "other": []
    }
    
    for i, paper in enumerate(papers, 1):
        print(f"  评估 {i}/{len(papers)}: {paper['title'][:50]}...", end=" ")
        
        result = evaluator.evaluate_and_classify(paper)
        if result:
            topic = result.get('topic', 'other')
            if topic in topic_papers:
                # 添加翻译
                result['translation'] = evaluator.translate_summary(paper)
                topic_papers[topic].append(result)
                print(f"✅ [{topic}] 评分:{result.get('total_score', 0)}")
            else:
                print(f"⚠️ 未知主题")
        else:
            print(f"❌ 评估失败")
    
    # 3. 排序并选择Top论文
    print("\n📊 步骤3: 排序推荐...")
    
    for topic_key, topic_info in TOPICS.items():
        papers_list = topic_papers.get(topic_key, [])
        # 按总分排序
        papers_list.sort(key=lambda x: x.get('total_score', 0), reverse=True)
        # 取前N个
        top_papers = papers_list[:topic_info['max_papers']]
        
        print(f"  {topic_info['name']}: 共{len(papers_list)}篇，推荐Top{len(top_papers)}")
        
        if top_papers:
            bot.send_topic_report(topic_key, topic_info['name'], top_papers)
    
    print("\n✅ 智能推荐完成!")


if __name__ == "__main__":
    main()
