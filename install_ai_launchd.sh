#!/bin/bash
# 安装macOS LaunchAgent定时任务 - arxiv_agent_ai每天早上10点执行

PLIST_NAME="com.aiworld.arxiv-ai.plist"
PLIST_SOURCE="/Users/reubenliu/ai_world/$PLIST_NAME"
LAUNCH_AGENTS_DIR="$HOME/Library/LaunchAgents"
PLIST_DEST="$LAUNCH_AGENTS_DIR/$PLIST_NAME"

echo "🚀 安装 arxiv_agent_ai 定时任务..."
echo "=================================="

# 创建日志目录
mkdir -p /Users/reubenliu/ai_world/logs

# 创建LaunchAgents目录
mkdir -p "$LAUNCH_AGENTS_DIR"

# 复制plist文件
cp "$PLIST_SOURCE" "$PLIST_DEST"
echo "✅ 复制 plist 文件到 $PLIST_DEST"

# 卸载旧任务（如果存在）
launchctl unload "$PLIST_DEST" 2>/dev/null

# 加载新任务
launchctl load "$PLIST_DEST"

# 验证
if launchctl list | grep -q "com.aiworld.arxiv-ai"; then
    echo "✅ 定时任务安装成功！"
    echo ""
    echo "📋 任务信息："
    echo "   执行脚本: /Users/reubenliu/ai_world/arxiv_agent_ai.py"
    echo "   执行时间: 每天早上 10:00"
    echo "   日志文件: /Users/reubenliu/ai_world/logs/arxiv_ai.log"
    echo "   错误日志: /Users/reubenliu/ai_world/logs/arxiv_ai_error.log"
    echo ""
    echo "🔧 管理命令："
    echo "   查看任务: launchctl list | grep arxiv-ai"
    echo "   手动运行: launchctl start com.aiworld.arxiv-ai"
    echo "   停止任务: launchctl stop com.aiworld.arxiv-ai"
    echo "   卸载任务: launchctl unload $PLIST_DEST"
else
    echo "❌ 定时任务安装失败"
fi
