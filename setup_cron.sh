#!/bin/bash
# 设置cs.IG Agent定时任务 - 每天早上9点执行

SCRIPT_PATH="/Users/reubenliu/ai_world/arxiv_agent_ig.py"
LOG_PATH="/Users/reubenliu/ai_world/logs"

# 创建日志目录
mkdir -p "$LOG_PATH"

# 获取当前用户的crontab
crontab -l > /tmp/current_cron 2>/dev/null || echo "# 新建crontab" > /tmp/current_cron

# 检查是否已存在该任务
if grep -q "arxiv_agent_ig.py" /tmp/current_cron; then
    echo "⚠️  cs.IG Agent定时任务已存在，跳过添加"
else
    # 添加新任务 - 每天早上9点执行
    echo "" >> /tmp/current_cron
    echo "# ArXiv cs.IG Agent - 每天早上9点执行" >> /tmp/current_cron
    echo "0 9 * * * cd /Users/reubenliu/ai_world && /usr/bin/python3 $SCRIPT_PATH >> $LOG_PATH/arxiv_ig_$(date +\%Y\%m\%d).log 2>&1" >> /tmp/current_cron
    
    # 安装新的crontab
    crontab /tmp/current_cron
    echo "✅ cs.IG Agent定时任务已设置：每天早上9:00执行"
fi

# 清理临时文件
rm /tmp/current_cron

# 显示当前crontab
echo ""
echo "当前定时任务列表："
crontab -l | grep -A1 "ArXiv cs.IG"
