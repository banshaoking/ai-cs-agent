"""工单创建技能 - 基于 SQLite 本地存储"""
import aiosqlite
import os
from datetime import datetime
from typing import Optional


class TicketSkill:
    """工单创建技能：为无法自动解决的问题创建人工工单"""

    name = "create_ticket"
    description = "创建客服工单，当知识库无法解答用户问题或用户明确要求人工服务时使用"

    def __init__(self, db_path: str = "./data/tickets.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)

    async def init_db(self):
        """初始化数据库表"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS tickets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_no TEXT UNIQUE NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    priority TEXT DEFAULT 'medium',
                    status TEXT DEFAULT 'open',
                    image_url TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            await db.commit()
        print(f"[工单系统] 数据库初始化完成: {self.db_path}")

    async def execute(
        self,
        title: str,
        description: str,
        priority: str = "medium",
        image_url: Optional[str] = None
    ) -> str:
        """
        创建工单

        Args:
            title: 工单标题
            description: 问题描述
            priority: 优先级 (low/medium/high)
            image_url: 关联的图片描述

        Returns:
            工单创建结果
        """
        # 生成工单号
        now = datetime.now()
        ticket_no = f"TK-{now.strftime('%Y%m%d%H%M%S')}-{now.microsecond // 1000:03d}"
        timestamp = now.strftime("%Y-%m-%d %H:%M:%S")

        # 验证优先级
        if priority not in ("low", "medium", "high"):
            priority = "medium"

        priority_map = {"low": "低", "medium": "中", "high": "高"}

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """INSERT INTO tickets (ticket_no, title, description, priority, status, image_url, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'open', ?, ?, ?)""",
                (ticket_no, title, description, priority, image_url, timestamp, timestamp)
            )
            await db.commit()

        result = (
            f"✅ 工单创建成功！\n\n"
            f"📋 工单号：{ticket_no}\n"
            f"📝 标题：{title}\n"
            f"⚡ 优先级：{priority_map.get(priority, '中')}\n"
            f"📊 状态：待处理\n"
            f"🕐 创建时间：{timestamp}\n\n"
            f"我们的客服团队会尽快处理您的问题，"
            f"您可以通过工单号 {ticket_no} 查询处理进度。"
        )
        return result

    async def list_tickets(self, limit: int = 10) -> str:
        """查询最近的工单"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM tickets ORDER BY created_at DESC LIMIT ?",
                (limit,)
            )
            rows = await cursor.fetchall()

        if not rows:
            return "暂无工单记录。"

        status_map = {"open": "待处理", "processing": "处理中", "closed": "已关闭"}
        priority_map = {"low": "低", "medium": "中", "high": "高"}

        tickets = []
        for row in rows:
            tickets.append(
                f"📋 {row['ticket_no']} | {row['title']}\n"
                f"   优先级: {priority_map.get(row['priority'], '中')} | "
                f"状态: {status_map.get(row['status'], '待处理')} | "
                f"时间: {row['created_at']}"
            )

        return f"最近 {len(tickets)} 条工单：\n\n" + "\n".join(tickets)

    async def get_ticket(self, ticket_no: str) -> Optional[dict]:
        """查询指定工单"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM tickets WHERE ticket_no = ?",
                (ticket_no,)
            )
            row = await cursor.fetchone()
            return dict(row) if row else None
