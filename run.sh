#!/bin/bash
# ArXiv Agent 启动脚本

# 设置环境变量（请替换为你的实际API密钥）
# export GLM_API_KEY="your-glm-api-key-here"

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到 python3，请先安装Python 3"
    exit 1
fi

# 安装依赖
echo "安装依赖..."
pip3 install -r requirements.txt -q

# 运行Agent
echo "启动ArXiv Agent..."
python3 arxiv_agent.py
