"""
O.M.N.I. AI — Automator Module
Automate tasks, create workflows, and run scheduled jobs.
"""

import os
import json
import re
import time
import subprocess
import threading
import schedule
from datetime import datetime, timedelta
from typing import Dict, Any, List, Callable


class AutomatorModule:
    """
    Task automation module.
    Schedule tasks, create workflows, monitor processes, and more.
    """

    def __init__(self, permission_manager, provider_manager, memory):
        self.permission = permission_manager
        self.providers = provider_manager
        self.memory = memory
        self.schedules_file = os.path.expanduser("~/omni-ai-config/schedules.json")
        self.workflows_file = os.path.expanduser("~/omni-ai-config/workflows.json")
        self.scheduled_tasks: List[Dict] = []
        self.workflows: Dict[str, Dict] = {}
        self.running = True
        self._load_schedules()
        self._load_workflows()

    def get_description(self) -> str:
        return """🤖 **Automator Module** — Automate anything!

**Capabilities:**
- Schedule tasks (daily, hourly, weekly, custom cron)
- Create multi-step workflows
- Monitor processes and services
- Auto-backup files
- Batch process files
- Auto-respond to events
- Webhook integrations
- System monitoring and alerts
- Termux:Tasker integration

**Examples:**
- "Schedule a backup of my photos every day at 2am"
- "Create a workflow: scrape news → summarize → send to Telegram"
- "Monitor my website every 5 minutes"
- "Auto-convert downloaded videos to MP4"
- "Run this command every hour"
- "Set up a reminder for tomorrow at 10am"
- "Create a cron job to clean temp files weekly"
"""

    async def process(self, query: str, context: Dict = None) -> Dict[str, Any]:
        """Process an automation request."""
        query_lower = query.lower()

        if any(w in query_lower for w in ["schedule", "cron", "timer", "reminder", "alarm"]):
            return await self._schedule_task(query)
        elif any(w in query_lower for w in ["workflow", "pipeline", "chain", "sequence"]):
            return await self._create_workflow(query)
        elif any(w in query_lower for w in ["monitor", "watch", "check", "alert"]):
            return await self._setup_monitor(query)
        elif any(w in query_lower for w in ["backup", "sync"]):
            return await self._setup_backup(query)
        elif any(w in query_lower for w in ["batch", "bulk", "mass"]):
            return await self._batch_process(query)
        elif any(w in query_lower for w in ["remind", "notification", "notify"]):
            return await self._set_reminder(query)
        elif any(w in query_lower for w in ["list", "show", "status"]):
            return await self._list_schedules(query)
        elif any(w in query_lower for w in ["stop", "cancel", "disable"]):
            return await self._cancel_schedule(query)
        elif any(w in query_lower for w in ["webhook", "api", "endpoint"]):
            return await self._setup_webhook(query)
        elif any(w in query_lower for w in ["system", "health", "stats"]):
            return await self._system_monitor(query)
        else:
            return await self._smart_automate(query)

    async def _schedule_task(self, query: str) -> Dict[str, Any]:
        """Schedule a recurring task."""
        # Parse schedule from query
        schedule_info = self._parse_schedule(query)

        perm = self.permission.request_permission(
            module="automator",
            action="schedule_task",
            description=f"Schedule task: {schedule_info.get('description', query[:60])}",
            details=schedule_info
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        task = {
            "id": f"task_{int(time.time())}",
            "description": schedule_info.get("description", query),
            "schedule": schedule_info.get("schedule", "daily"),
            "time": schedule_info.get("time", "00:00"),
            "command": schedule_info.get("command", ""),
            "action": schedule_info.get("action", ""),
            "enabled": True,
            "created_at": datetime.now().isoformat(),
            "last_run": None,
            "run_count": 0
        }

        self.scheduled_tasks.append(task)
        self._save_schedules()

        # Set up the schedule
        self._apply_schedule(task)

        return {
            "success": True,
            "task": task,
            "message": f"⏰ **Task Scheduled!**\n\n"
                      f"**Description:** {task['description']}\n"
                      f"**Schedule:** {task['schedule']} at {task['time']}\n"
                      f"**ID:** {task['id']}\n\n"
                      f"Use 'list schedules' to see all scheduled tasks."
        }

    async def _create_workflow(self, query: str) -> Dict[str, Any]:
        """Create an automated workflow."""
        # Use AI to design the workflow
        system_prompt = """Design an automation workflow based on the user's request.
Respond with JSON:
{
    "name": "workflow name",
    "description": "what it does",
    "steps": [
        {
            "step": 1,
            "action": "what to do",
            "type": "search|scrape|generate|send|save|process",
            "config": {}
        }
    ],
    "trigger": "how to trigger (manual|schedule|event)",
    "schedule": "if scheduled, the cron expression"
}"""

        response = await self.providers.generate_text(
            prompt=query,
            system_prompt=system_prompt,
            max_tokens=2048,
            temperature=0.3
        )

        try:
            workflow = json.loads(response)
        except json.JSONDecodeError:
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                try:
                    workflow = json.loads(json_match.group())
                except:
                    return {"success": False, "message": "❌ Failed to design workflow."}
            else:
                return {"success": False, "message": "❌ Failed to design workflow."}

        perm = self.permission.request_permission(
            module="automator",
            action="create_workflow",
            description=f"Create workflow: {workflow.get('name', 'Unnamed')}",
            details={"steps": len(workflow.get('steps', [])), "trigger": workflow.get('trigger', 'manual')}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        workflow_id = f"wf_{int(time.time())}"
        workflow['id'] = workflow_id
        workflow['enabled'] = True
        workflow['created_at'] = datetime.now().isoformat()
        workflow['run_count'] = 0

        self.workflows[workflow_id] = workflow
        self._save_workflows()

        steps_msg = "\n".join(
            f"  {s['step']}. **{s['action']}** ({s['type']})"
            for s in workflow.get('steps', [])
        )

        return {
            "success": True,
            "workflow": workflow,
            "message": f"🔄 **Workflow Created!**\n\n"
                      f"**Name:** {workflow.get('name', 'Unnamed')}\n"
                      f"**Description:** {workflow.get('description', '')}\n"
                      f"**Trigger:** {workflow.get('trigger', 'manual')}\n\n"
                      f"**Steps:**\n{steps_msg}\n\n"
                      f"**ID:** {workflow_id}\n"
                      f"Use 'run workflow {workflow_id}' to execute."
        }

    async def _setup_monitor(self, query: str) -> Dict[str, Any]:
        """Set up a monitoring task."""
        perm = self.permission.request_permission(
            module="automator",
            action="setup_monitor",
            description=f"Set up monitoring: {query[:60]}",
            details={"query": query}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        # Parse what to monitor
        monitor_config = {
            "id": f"monitor_{int(time.time())}",
            "type": "monitor",
            "query": query,
            "interval": "5m",
            "enabled": True,
            "created_at": datetime.now().isoformat(),
            "alerts": []
        }

        # Extract URL or service to monitor
        url_match = re.search(r'https?://[^\s]+', query)
        if url_match:
            monitor_config['url'] = url_match.group()
            monitor_config['type'] = 'url_monitor'

        # Extract interval
        interval_match = re.search(r'every\s+(\d+)\s*(minute|hour|day|second)', query, re.I)
        if interval_match:
            num = interval_match.group(1)
            unit = interval_match.group(2)[0]  # m, h, d, s
            monitor_config['interval'] = f"{num}{unit}"

        self.scheduled_tasks.append(monitor_config)
        self._save_schedules()

        return {
            "success": True,
            "monitor": monitor_config,
            "message": f"👁️ **Monitor Set Up!**\n\n"
                      f"**Type:** {monitor_config['type']}\n"
                      f"**Interval:** {monitor_config['interval']}\n"
                      f"**Target:** {monitor_config.get('url', 'Custom')}\n\n"
                      f"You'll be notified of any issues."
        }

    async def _setup_backup(self, query: str) -> Dict[str, Any]:
        """Set up automatic backups."""
        perm = self.permission.request_permission(
            module="automator",
            action="schedule_task",
            description=f"Set up backup: {query[:60]}",
            details={"type": "backup"}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        # Parse source and destination
        paths = re.findall(r'[/~\w.-]+', query)
        source = paths[0] if paths else os.path.expanduser("~/")
        destination = paths[1] if len(paths) > 1 else os.path.expanduser("~/backups")

        backup_task = {
            "id": f"backup_{int(time.time())}",
            "type": "backup",
            "source": source,
            "destination": destination,
            "schedule": "daily",
            "time": "02:00",
            "enabled": True,
            "created_at": datetime.now().isoformat()
        }

        self.scheduled_tasks.append(backup_task)
        self._save_schedules()

        return {
            "success": True,
            "message": f"💾 **Backup Scheduled!**\n\n"
                      f"**Source:** `{source}`\n"
                      f"**Destination:** `{destination}`\n"
                      f"**Schedule:** Daily at 2:00 AM"
        }

    async def _batch_process(self, query: str) -> Dict[str, Any]:
        """Batch process files."""
        perm = self.permission.request_permission(
            module="automator",
            action="batch_process",
            description=f"Batch process: {query[:60]}",
            details={"query": query}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        # Use AI to determine what batch operation to perform
        result = await self.providers.generate_text(
            prompt=f"Design a batch processing script for: {query}\n"
                   f"Return a bash script that accomplishes this task.",
            system_prompt="Generate a safe bash script. Return only the script, no explanation.",
            max_tokens=2048,
            temperature=0.2
        )

        return {
            "success": True,
            "script": result,
            "message": f"⚡ **Batch Script Generated:**\n\n```bash\n{result}\n```\n\n"
                      f"Run this script to process files."
        }

    async def _set_reminder(self, query: str) -> Dict[str, Any]:
        """Set a reminder."""
        # Parse time from query
        time_match = re.search(r'(\d{1,2}):?(\d{2})?\s*(am|pm)?', query, re.I)
        date_match = re.search(r'(tomorrow|today|monday|tuesday|wednesday|thursday|friday|saturday|sunday)', query, re.I)

        reminder_time = "12:00"
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2) or 0)
            ampm = time_match.group(3)
            if ampm and ampm.lower() == 'pm' and hour < 12:
                hour += 12
            reminder_time = f"{hour:02d}:{minute:02d}"

        # Extract reminder message
        message = re.sub(r'(remind|me|to|at|tomorrow|today|every|\d{1,2}:?\d{0,2}\s*(?:am|pm)?)',
                        '', query, flags=re.I).strip()

        perm = self.permission.request_permission(
            module="automator",
            action="set_reminder",
            description=f"Reminder: {message[:60]} at {reminder_time}",
            details={"time": reminder_time, "message": message}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        reminder = {
            "id": f"reminder_{int(time.time())}",
            "type": "reminder",
            "time": reminder_time,
            "message": message or "Reminder!",
            "enabled": True,
            "created_at": datetime.now().isoformat()
        }

        self.scheduled_tasks.append(reminder)
        self._save_schedules()

        return {
            "success": True,
            "message": f"🔔 **Reminder Set!**\n\n"
                      f"**Time:** {reminder_time}\n"
                      f"**Message:** {message or 'Reminder!'}"
        }

    async def _list_schedules(self, query: str) -> Dict[str, Any]:
        """List all scheduled tasks and workflows."""
        message = "📋 **Scheduled Tasks & Workflows**\n\n"

        if self.scheduled_tasks:
            message += "**⏰ Scheduled Tasks:**\n"
            for task in self.scheduled_tasks:
                status = "✅" if task.get('enabled') else "⏸️"
                message += f"{status} {task.get('description', task.get('type', 'Unknown'))}\n"
                message += f"   Schedule: {task.get('schedule', 'N/A')} | ID: {task.get('id', 'N/A')}\n\n"
        else:
            message += "**⏰ No scheduled tasks.**\n\n"

        if self.workflows:
            message += "**🔄 Workflows:**\n"
            for wf_id, wf in self.workflows.items():
                status = "✅" if wf.get('enabled') else "⏸️"
                message += f"{status} {wf.get('name', 'Unnamed')}\n"
                message += f"   {wf.get('description', '')} | ID: {wf_id}\n\n"
        else:
            message += "**🔄 No workflows.**\n"

        return {"success": True, "message": message}

    async def _cancel_schedule(self, query: str) -> Dict[str, Any]:
        """Cancel a scheduled task."""
        task_id_match = re.search(r'(task_\d+|wf_\d+|monitor_\d+|reminder_\d+|backup_\d+)', query)
        if not task_id_match:
            return {"success": False, "message": "❌ Please specify the task ID to cancel."}

        task_id = task_id_match.group(1)

        # Search in tasks
        for i, task in enumerate(self.scheduled_tasks):
            if task.get('id') == task_id:
                self.scheduled_tasks[i]['enabled'] = False
                self._save_schedules()
                return {"success": True, "message": f"⏸️ **Task {task_id} disabled.**"}

        # Search in workflows
        if task_id in self.workflows:
            self.workflows[task_id]['enabled'] = False
            self._save_workflows()
            return {"success": True, "message": f"⏸️ **Workflow {task_id} disabled.**"}

        return {"success": False, "message": f"❌ Task {task_id} not found."}

    async def _setup_webhook(self, query: str) -> Dict[str, Any]:
        """Set up a webhook endpoint."""
        return {
            "success": True,
            "message": f"🔗 **Webhook Feature**\n\n"
                      f"To set up webhooks, start the web UI server.\n"
                      f"Webhooks will be available at: http://localhost:5000/webhook\n\n"
                      f"Configure your external service to POST to this URL."
        }

    async def _system_monitor(self, query: str) -> Dict[str, Any]:
        """Get system health and stats."""
        try:
            import psutil

            cpu = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')

            message = f"""💻 **System Health Report**

**CPU:** {cpu}%
**Memory:** {memory.percent}% ({self._format_bytes(memory.used)} / {self._format_bytes(memory.total)})
**Disk:** {disk.percent}% ({self._format_bytes(disk.used)} / {self._format_bytes(disk.total)})

**Processes:** {len(psutil.pids())}
**Uptime:** {datetime.now() - datetime.fromtimestamp(psutil.boot_time())}

**Scheduled Tasks:** {len(self.scheduled_tasks)}
**Workflows:** {len(self.workflows)}"""

            return {"success": True, "message": message}
        except ImportError:
            return {
                "success": True,
                "message": "💻 **System Monitor:** Install psutil for detailed stats.\n"
                          f"**Time:** {datetime.now().isoformat()}\n"
                          f"**Scheduled Tasks:** {len(self.scheduled_tasks)}\n"
                          f"**Workflows:** {len(self.workflows)}"
            }

    async def _smart_automate(self, query: str) -> Dict[str, Any]:
        """Smart automation — use AI to understand and automate any task."""
        system_prompt = """You are an automation expert. Based on the user's request, design an automation solution.

Respond with JSON:
{
    "automation_type": "script|schedule|workflow|monitor",
    "name": "name",
    "description": "what it does",
    "implementation": "step by step how to implement",
    "code": "any code or script needed",
    "schedule": "if recurring, when to run"
}"""

        response = await self.providers.generate_text(
            prompt=query,
            system_prompt=system_prompt,
            max_tokens=2048,
            temperature=0.3
        )

        try:
            data = json.loads(response)
            return {
                "success": True,
                "automation": data,
                "message": f"🤖 **Automation Designed:**\n\n"
                          f"**Type:** {data.get('automation_type', 'custom')}\n"
                          f"**Name:** {data.get('name', 'Custom Automation')}\n"
                          f"**Description:** {data.get('description', '')}\n\n"
                          f"**Implementation:**\n{data.get('implementation', '')}\n\n"
                          f"**Code:**\n```{data.get('code', 'No code needed')}\n```"
            }
        except json.JSONDecodeError:
            return {"success": True, "message": f"🤖 **Automation Plan:**\n\n{response}"}

    def _parse_schedule(self, query: str) -> Dict:
        """Parse schedule information from natural language."""
        info = {"description": query, "schedule": "daily", "time": "00:00"}

        # Parse frequency
        if "hour" in query.lower():
            info["schedule"] = "hourly"
        elif "day" in query.lower() or "daily" in query.lower():
            info["schedule"] = "daily"
        elif "week" in query.lower():
            info["schedule"] = "weekly"
        elif "month" in query.lower():
            info["schedule"] = "monthly"
        elif "minute" in query.lower():
            interval = re.search(r'(\d+)\s*minute', query, re.I)
            info["schedule"] = f"every_{interval.group(1)}m" if interval else "every_5m"

        # Parse time
        time_match = re.search(r'(\d{1,2}):?(\d{2})?\s*(am|pm)?', query, re.I)
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2) or 0)
            ampm = time_match.group(3)
            if ampm and ampm.lower() == 'pm' and hour < 12:
                hour += 12
            info["time"] = f"{hour:02d}:{minute:02d}"

        return info

    def _apply_schedule(self, task: Dict):
        """Apply a schedule using the schedule library."""
        task_time = task.get("time", "00:00")
        task_type = task.get("schedule", "daily")

        if task_type == "hourly":
            schedule.every().hour.do(self._run_task, task)
        elif task_type == "daily":
            schedule.every().day.at(task_time).do(self._run_task, task)
        elif task_type == "weekly":
            schedule.every().week.do(self._run_task, task)
        elif task_type.startswith("every_"):
            minutes = int(task_type.replace("every_", "").replace("m", ""))
            schedule.every(minutes).minutes.do(self._run_task, task)

    def _run_task(self, task: Dict):
        """Run a scheduled task."""
        task['last_run'] = datetime.now().isoformat()
        task['run_count'] = task.get('run_count', 0) + 1
        self._save_schedules()

        command = task.get('command', '')
        if command:
            try:
                subprocess.run(command, shell=True, capture_output=True, timeout=300)
            except:
                pass

    def _format_bytes(self, size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} PB"

    def _save_schedules(self):
        os.makedirs(os.path.dirname(self.schedules_file), exist_ok=True)
        with open(self.schedules_file, 'w') as f:
            json.dump(self.scheduled_tasks, f, indent=2)

    def _load_schedules(self):
        if os.path.exists(self.schedules_file):
            try:
                with open(self.schedules_file, 'r') as f:
                    self.scheduled_tasks = json.load(f)
            except json.JSONDecodeError:
                self.scheduled_tasks = []

    def _save_workflows(self):
        os.makedirs(os.path.dirname(self.workflows_file), exist_ok=True)
        with open(self.workflows_file, 'w') as f:
            json.dump(self.workflows, f, indent=2)

    def _load_workflows(self):
        if os.path.exists(self.workflows_file):
            try:
                with open(self.workflows_file, 'r') as f:
                    self.workflows = json.load(f)
            except json.JSONDecodeError:
                self.workflows = {}

    def start_scheduler(self):
        """Start the background scheduler."""
        def run_schedule():
            while self.running:
                schedule.run_pending()
                time.sleep(1)

        thread = threading.Thread(target=run_schedule, daemon=True)
        thread.start()

    def stop(self):
        """Stop the scheduler."""
        self.running = False
