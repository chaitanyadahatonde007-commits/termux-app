"""
O.M.N.I. AI — App Builder Module
Generate complete apps and websites from descriptions.
"""

import os
import json
import re
import subprocess
from typing import Dict, Any, List


class AppBuilderModule:
    """
    Builds complete applications and websites from natural language descriptions.
    Supports: Web apps, REST APIs, static sites, React/Vue/Angular apps,
    Flask/Django apps, Express.js apps, and more.
    """

    TEMPLATES = {
        "static_website": {
            "name": "Static Website",
            "files": ["index.html", "style.css", "script.js"],
            "description": "Simple HTML/CSS/JS website"
        },
        "flask_app": {
            "name": "Flask Web App",
            "files": ["app.py", "templates/index.html", "static/style.css", "requirements.txt"],
            "description": "Python Flask web application"
        },
        "express_app": {
            "name": "Express.js App",
            "files": ["server.js", "package.json", "public/index.html"],
            "description": "Node.js Express web application"
        },
        "react_app": {
            "name": "React App",
            "files": ["package.json", "src/App.jsx", "src/index.jsx", "public/index.html"],
            "description": "React single-page application"
        },
        "fastapi_app": {
            "name": "FastAPI REST API",
            "files": ["main.py", "requirements.txt", "README.md"],
            "description": "Python FastAPI REST API"
        },
        "django_app": {
            "name": "Django Web App",
            "files": ["manage.py", "settings.py", "urls.py", "views.py"],
            "description": "Python Django web application"
        },
        "nextjs_app": {
            "name": "Next.js App",
            "files": ["package.json", "app/page.tsx", "app/layout.tsx"],
            "description": "Next.js full-stack application"
        },
        "cli_tool": {
            "name": "CLI Tool",
            "files": ["main.py", "requirements.txt", "README.md"],
            "description": "Command-line tool"
        },
        "discord_bot": {
            "name": "Discord Bot",
            "files": ["bot.py", "requirements.txt", "config.json"],
            "description": "Discord bot with commands"
        },
        "telegram_bot": {
            "name": "Telegram Bot",
            "files": ["bot.py", "requirements.txt", "config.json"],
            "description": "Telegram bot"
        }
    }

    def __init__(self, permission_manager, provider_manager, memory):
        self.permission = permission_manager
        self.providers = provider_manager
        self.memory = memory
        self.projects_dir = os.path.expanduser("~/omni-ai-projects")
        os.makedirs(self.projects_dir, exist_ok=True)

    def get_description(self) -> str:
        templates = "\n".join(
            f"- **{t['name']}**: {t['description']}" for t in self.TEMPLATES.values()
        )
        return f"""📱 **App Builder Module** — I can build complete apps and websites.

**Supported App Types:**
{templates}

**What I Can Build:**
- Landing pages, portfolios, blogs, e-commerce sites
- REST APIs, GraphQL APIs, WebSocket servers
- Full-stack web apps with databases
- Mobile-responsive progressive web apps
- CLI tools, bots, automation scripts
- Dashboards with charts and data visualization

**Examples:**
- "Build me a portfolio website"
- "Create a todo list web app with Flask"
- "Make a REST API for a blog"
- "Build a React dashboard with charts"
- "Create a Telegram bot that does X"
"""

    async def process(self, query: str, context: Dict = None) -> Dict[str, Any]:
        """Process an app building request."""
        query_lower = query.lower()

        # Detect app type
        app_type = self._detect_app_type(query_lower)

        # Detect project name
        project_name = self._extract_project_name(query)

        if app_type:
            return await self._build_from_template(app_type, project_name, query)
        else:
            return await self._build_custom(project_name, query)

    def _detect_app_type(self, query: str) -> str:
        """Detect the type of app to build."""
        keywords = {
            "static_website": ["website", "landing page", "portfolio", "blog", "static site"],
            "flask_app": ["flask", "python web", "python app", "python webapp"],
            "express_app": ["express", "node web", "node app", "node server"],
            "react_app": ["react", "spa", "single page", "frontend app"],
            "fastapi_app": ["fastapi", "rest api", "api server", "api endpoint"],
            "django_app": ["django", "admin panel", "cms"],
            "nextjs_app": ["next.js", "nextjs", "full stack react"],
            "cli_tool": ["cli", "command line", "terminal tool"],
            "discord_bot": ["discord bot", "discord"],
            "telegram_bot": ["telegram bot", "telegram"],
        }

        for app_type, words in keywords.items():
            for word in words:
                if word in query:
                    return app_type

        # Default to static website for simple requests
        if any(w in query for w in ["web", "page", "site", "html"]):
            return "static_website"
        if any(w in query for w in ["api", "endpoint", "server"]):
            return "fastapi_app"
        if any(w in query for w in ["app", "application"]):
            return "flask_app"

        return None

    def _extract_project_name(self, query: str) -> str:
        """Extract a project name from the query."""
        # Simple heuristic: use first few words
        words = re.findall(r'\w+', query.lower())
        name_words = []
        for w in words[:5]:
            if w not in ("build", "create", "make", "a", "an", "the", "me", "for",
                        "app", "website", "web", "site", "application", "project"):
                name_words.append(w)
        if name_words:
            return "-".join(name_words[:3])
        return f"project-{len(os.listdir(self.projects_dir)) + 1}"

    async def _build_from_template(
        self, app_type: str, project_name: str, description: str
    ) -> Dict[str, Any]:
        """Build an app from a template."""
        template = self.TEMPLATES.get(app_type)
        if not template:
            return {"success": False, "message": f"❌ Unknown app type: {app_type}"}

        project_dir = os.path.join(self.projects_dir, project_name)

        # Ask permission
        perm = self.permission.request_permission(
            module="app_builder",
            action="build_app",
            description=f"Build {template['name']}: {project_name}",
            details={
                "type": template['name'],
                "files": ", ".join(template['files']),
                "directory": project_dir
            }
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        # Generate each file
        system_prompt = f"""You are an expert app developer. Build a complete {template['name']}.

Description: {description}

Generate ALL the code files needed. Be thorough — include:
- Complete, working code (not stubs)
- Proper error handling
- Clean, modern design
- Comments explaining key parts
- All necessary configuration

Respond with a JSON object:
{{
    "project_name": "{project_name}",
    "app_type": "{template['name']}",
    "description": "brief description",
    "files": {{
        "filename1.ext": "complete file contents",
        "filename2.ext": "complete file contents"
    }},
    "setup_commands": ["command1", "command2"],
    "run_command": "how to run the app",
    "features": ["feature1", "feature2"]
}}"""

        response = await self.providers.generate_text(
            prompt=description,
            system_prompt=system_prompt,
            max_tokens=16384,
            temperature=0.3
        )

        # Parse response
        try:
            data = json.loads(response)
        except json.JSONDecodeError:
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                try:
                    data = json.loads(json_match.group())
                except json.JSONDecodeError:
                    return {"success": False, "message": "❌ Failed to parse generated code."}
            else:
                return {"success": False, "message": "❌ Failed to generate code."}

        # Create project directory and files
        files = data.get("files", {})
        created_files = []

        os.makedirs(project_dir, exist_ok=True)

        for filename, content in files.items():
            filepath = os.path.join(project_dir, filename)
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            with open(filepath, 'w') as f:
                f.write(content)
            created_files.append(filename)

        # Register project in memory
        self.memory.add_project(
            name=project_name,
            description=data.get("description", description),
            path=project_dir,
            project_type=app_type
        )

        # Build success message
        file_list = "\n".join(f"  📄 {f}" for f in created_files)
        features = "\n".join(f"  ✅ {f}" for f in data.get("features", []))

        message = f"""🎉 **{data.get('project_name', project_name)}** — Built Successfully!

**Type:** {data.get('app_type', template['name'])}
**Description:** {data.get('description', '')}

**📁 Files Created:**
{file_list}

**✨ Features:**
{features}

**🚀 Setup & Run:**
"""
        setup_commands = data.get("setup_commands", [])
        for cmd in setup_commands:
            message += f"```bash\n{cmd}\n```\n"

        message += f"\n**▶️ Run:** `{data.get('run_command', 'See README')}`\n"
        message += f"\n**📂 Location:** `{project_dir}`"

        return {
            "success": True,
            "project_dir": project_dir,
            "files": created_files,
            "data": data,
            "message": message
        }

    async def _build_custom(self, project_name: str, description: str) -> Dict[str, Any]:
        """Build a custom app when no template matches."""
        system_prompt = """You are an expert developer. Based on the description, choose the best
technology stack and build a complete application.

Respond with JSON:
{
    "project_name": "name",
    "app_type": "type of app",
    "tech_stack": "technologies used",
    "description": "what the app does",
    "files": {
        "filename": "complete file contents"
    },
    "setup_commands": ["commands to set up"],
    "run_command": "how to run",
    "features": ["list of features"]
}"""

        response = await self.providers.generate_text(
            prompt=description,
            system_prompt=system_prompt,
            max_tokens=16384,
            temperature=0.4
        )

        try:
            data = json.loads(response)
        except json.JSONDecodeError:
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                try:
                    data = json.loads(json_match.group())
                except json.JSONDecodeError:
                    return {"success": False, "message": "❌ Failed to parse generated app."}
            else:
                return {"success": False, "message": "❌ Failed to generate app."}

        project_dir = os.path.join(self.projects_dir, project_name)

        perm = self.permission.request_permission(
            module="app_builder",
            action="build_app",
            description=f"Build custom app: {project_name}",
            details={"files": ", ".join(data.get("files", {}).keys())}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        files = data.get("files", {})
        created_files = []
        os.makedirs(project_dir, exist_ok=True)

        for filename, content in files.items():
            filepath = os.path.join(project_dir, filename)
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            with open(filepath, 'w') as f:
                f.write(content)
            created_files.append(filename)

        self.memory.add_project(
            name=project_name,
            description=data.get("description", description),
            path=project_dir,
            project_type="custom"
        )

        return {
            "success": True,
            "project_dir": project_dir,
            "files": created_files,
            "data": data,
            "message": f"🎉 **{project_name}** built successfully!\n\n"
                      f"**Files:** {len(created_files)}\n"
                      f"**Location:** `{project_dir}`"
        }

    async def preview_site(self, project_name: str, port: int = 8080) -> Dict[str, Any]:
        """Start a local preview server for a project."""
        project_dir = os.path.join(self.projects_dir, project_name)
        if not os.path.exists(project_dir):
            return {"success": False, "message": f"❌ Project '{project_name}' not found."}

        perm = self.permission.request_permission(
            module="app_builder",
            action="start_server",
            description=f"Start preview server on port {port}",
            details={"project": project_name, "port": port}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        # Start Python HTTP server
        try:
            proc = subprocess.Popen(
                ["python3", "-m", "http.server", str(port)],
                cwd=project_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            return {
                "success": True,
                "message": f"🌐 Preview server started!\n\n"
                          f"**URL:** http://localhost:{port}\n"
                          f"**Project:** {project_name}\n"
                          f"**PID:** {proc.pid}\n\n"
                          f"Press Ctrl+C to stop."
            }
        except Exception as e:
            return {"success": False, "message": f"❌ Failed to start server: {str(e)}"}

    def list_projects(self) -> List[Dict]:
        """List all built projects."""
        projects = []
        if os.path.exists(self.projects_dir):
            for name in os.listdir(self.projects_dir):
                path = os.path.join(self.projects_dir, name)
                if os.path.isdir(path):
                    files = []
                    for root, dirs, filenames in os.walk(path):
                        for f in filenames:
                            files.append(os.path.relpath(
                                os.path.join(root, f), path
                            ))
                    projects.append({
                        "name": name,
                        "path": path,
                        "files": files,
                        "file_count": len(files)
                    })
        return projects
