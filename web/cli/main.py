from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from web.src.db import connection


@click.group()
def cli():
    """see-screen-AI 桌面活动感知工具"""


@cli.command()
@click.option("--from", "from_", default=None, help="起始时间 ISO 8601")
@click.option("--to", default=None, help="结束时间 ISO 8601")
@click.option("--limit", default=20, help="显示条数")
def timeline(from_, to, limit):
    """显示最近事件时间线"""
    with connection() as conn:
        conditions = []
        params: list = []
        if from_:
            conditions.append("ts >= ?")
            params.append(from_)
        if to:
            conditions.append("ts <= ?")
            params.append(to)
        where = " AND ".join(conditions) if conditions else "1=1"
        cur = conn.execute(
            f"SELECT ts, activity, description, status FROM events WHERE {where} ORDER BY ts DESC LIMIT ?",
            (*params, limit),
        )
        rows = cur.fetchall()
    if not rows:
        click.echo("暂无事件记录")
        return
    table = Table(title="事件时间线")
    table.add_column("时间", style="cyan")
    table.add_column("活动", style="green")
    table.add_column("描述", style="white")
    table.add_column("状态", style="yellow")
    for row in rows:
        table.add_row(row[0][:19], row[1] or "-", (row[2] or "")[:60], row[3])
    Console().print(table)


@cli.command()
@click.option("--date", default=None, help="日期 YYYY-MM-DD")
def stats(date):
    """显示活动统计"""
    if date is None:
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with connection() as conn:
        cur = conn.execute(
            "SELECT activity, COUNT(*) as cnt FROM events WHERE status='done' AND date(ts) = ? GROUP BY activity ORDER BY cnt DESC",
            (date,),
        )
        rows = cur.fetchall()
    if not rows:
        click.echo(f"{date} 无活动记录")
        return
    console = Console()
    console.print(Panel(f"[bold]{date} 活动统计[/bold]", expand=False))
    table = Table()
    table.add_column("活动类型", style="green")
    table.add_column("次数", style="cyan")
    for act, cnt in rows:
        table.add_row(act or "unknown", str(cnt))
    console.print(table)


@cli.command()
@click.option("--date", default=None, help="日期 YYYY-MM-DD")
def report(date):
    """显示每日总结报告"""
    if date is None:
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with connection() as conn:
        cur = conn.execute("SELECT * FROM summaries WHERE date=?", (date,))
        row = cur.fetchone()
    if not row:
        click.echo(f"{date} 暂无总结")
        return
    console = Console()
    console.print(Panel(f"[bold]{date} 每日总结[/bold]", expand=False))
    console.print(f"事件数：{row[2]}")
    console.print(f"专注度：{row[6]}/100")
    console.print(f"\n[green]总结：[/green]\n{row[4]}")
    if row[5]:
        todos = json.loads(row[5])
        if todos:
            console.print(f"\n[yellow]待办推断：[/yellow]")
            for t in todos:
                console.print(f"  • {t}")


@cli.command()
@click.argument("question")
def ask(question):
    """通过 LLM 问答查询活动（需要 web 服务运行中）"""
    import httpx
    port = os.getenv("WEB_PORT", "8000")
    try:
        resp = httpx.post(
            f"http://localhost:{port}/api/chat",
            json={"message": question},
            timeout=30,
        )
        resp.raise_for_status()
        click.echo(resp.json()["reply"])
    except Exception as e:
        click.echo(f"查询失败：{e}", err=True)


if __name__ == "__main__":
    cli()
