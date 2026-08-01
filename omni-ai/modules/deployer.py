"""
O.M.N.I. AI — Deployer Module
Deploy websites and apps to free hosting platforms.
"""

import os
import json
import re
import subprocess
import shutil
import tempfile
import time
from typing import Dict, Any, List
from datetime import datetime


class DeployerModule:
    """
    One-click deployment to free hosting platforms.
    Supports: GitHub Pages, Netlify, Vercel, Cloudflare Pages, Surge.sh
    """

    PLATFORMS = {
        "github_pages": {
            "name": "GitHub Pages",
            "free": True,
            "url": "https://pages.github.com",
            "setup": "Requires GitHub account + gh CLI authenticated",
            "max_size": "1GB",
            "supports": ["static", "jekyll"]
        },
        "netlify": {
            "name": "Netlify",
            "free": True,
            "url": "https://netlify.com",
            "setup": "Requires Netlify CLI: npm i -g netlify-cli",
            "max_size": "100MB per deploy",
            "supports": ["static", "functions", "forms"]
        },
        "vercel": {
            "name": "Vercel",
            "free": True,
            "url": "https://vercel.com",
            "setup": "Requires Vercel CLI: npm i -g vercel",
            "max_size": "250MB",
            "supports": ["static", "nextjs", "serverless"]
        },
        "surge": {
            "name": "Surge.sh",
            "free": True,
            "url": "https://surge.sh",
            "setup": "Requires: npm i -g surge",
            "max_size": "Unlimited",
            "supports": ["static"]
        },
        "render": {
            "name": "Render",
            "free": True,
            "url": "https://render.com",
            "setup": "Requires GitHub repo",
            "max_size": "Unlimited",
            "supports": ["static", "web_service", "cron"]
        },
        "railway": {
            "name": "Railway",
            "free": True,
            "url": "https://railway.app",
            "setup": "Requires Railway CLI: npm i -g @railway/cli",
            "max_size": "Unlimited",
            "supports": ["static", "docker", "database"]
        },
        "cloudflare_pages": {
            "name": "Cloudflare Pages",
            "free": True,
            "url": "https://pages.cloudflare.com",
            "setup": "Requires: npm i -g wrangler",
            "max_size": "25MB per file",
            "supports": ["static", "workers"]
        },
        "firebase": {
            "name": "Firebase Hosting",
            "free": True,
            "url": "https://firebase.google.com",
            "setup": "Requires: npm i -g firebase-tools",
            "max_size": "10GB total",
            "supports": ["static", "functions"]
        }
    }

    def __init__(self, permission_manager, provider_manager, memory):
        self.permission = permission_manager
        self.providers = provider_manager
        self.memory = memory
        self.deployments_file = os.path.expanduser("~/omni-ai-config/deployments.json")
        self.deployments: List[Dict] = []
        self._load_deployments()

    def get_description(self) -> str:
        return """🚀 **Deployer Module** — Deploy your projects to the web for FREE!

**Supported Platforms:**
- 🐙 **GitHub Pages** — Free static hosting with custom domain
- 🟢 **Netlify** — Free static + serverless functions
- ▲ **Vercel** — Free for frontend + API routes
- 🏔️ **Surge.sh** — Instant free static hosting
- 🎨 **Render** — Free web services + databases
- 🚂 **Railway** — Free tier with Docker support
- ☁️ **Cloudflare Pages** — Free with global CDN
- 🔥 **Firebase** — Free hosting with 10GB storage

**Examples:**
- "Deploy my portfolio to GitHub Pages"
- "Deploy my app to Netlify"
- "Publish my website to Vercel"
- "Deploy my project to surge.sh"
- "Show my deployments"
"""

    async def process(self, query: str, context: Dict = None) -> Dict[str, Any]:
        """Process a deployment request."""
        query_lower = query.lower()

        if any(w in query_lower for w in ["list", "show", "status", "history"]):
            return await self._list_deployments(query)
        elif any(w in query_lower for w in ["undeploy", "unpublish", "remove", "take down"]):
            return await self._undeploy(query)

        # Detect platform
        platform = self._detect_platform(query_lower)
        # Detect project
        project = self._detect_project(query)

        if platform and project:
            return await self._deploy_project(project, platform, query)
        elif platform:
            return await self._deploy_current(platform, query)
        else:
            return await self._deploy_smart(query)

    def _detect_platform(self, query: str) -> str:
        """Detect the target platform."""
        platform_keywords = {
            "github_pages": ["github", "gh-pages", "github pages", "gh pages"],
            "netlify": ["netlify"],
            "vercel": ["vercel", "zeit", "now.sh"],
            "surge": ["surge", "surge.sh"],
            "render": ["render"],
            "railway": ["railway"],
            "cloudflare_pages": ["cloudflare", "cf pages", "wrangler"],
            "firebase": ["firebase", "google hosting"]
        }

        for platform, keywords in platform_keywords.items():
            for keyword in keywords:
                if keyword in query:
                    return platform

        # Default preference
        if any(w in query for w in ["deploy", "publish", "host", "put online"]):
            # Try to auto-detect best platform
            return "github_pages"  # Most universal free option

        return None

    def _detect_project(self, query: str) -> str:
        """Detect which project to deploy."""
        from modules.app_builder import AppBuilderModule

        # Look for project name in query
        projects_dir = os.path.expanduser("~/omni-ai-projects")
        if os.path.exists(projects_dir):
            for name in os.listdir(projects_dir):
                if name.lower() in query.lower():
                    return os.path.join(projects_dir, name)

        # Check if a path is mentioned
        path_match = re.search(r'[/~\w.-]+', query)
        if path_match:
            path = os.path.expanduser(path_match.group())
            if os.path.exists(path):
                return path

        # Use latest project
        if os.path.exists(projects_dir):
            projects = sorted(os.listdir(projects_dir))
            if projects:
                return os.path.join(projects_dir, projects[-1])

        return None

    async def _deploy_project(
        self, project_path: str, platform: str, query: str
    ) -> Dict[str, Any]:
        """Deploy a project to a platform."""
        platform_info = self.PLATFORMS.get(platform, {})
        platform_name = platform_info.get("name", platform)

        perm = self.permission.request_permission(
            module="deployer",
            action="publish_site",
            description=f"Deploy to {platform_name}",
            details={
                "project": project_path,
                "platform": platform_name,
                "url": platform_info.get("url", "")
            }
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        # Get deployment method
        deploy_fn = getattr(self, f"_deploy_{platform}", None)
        if deploy_fn:
            result = await deploy_fn(project_path, query)
        else:
            result = await self._deploy_generic(project_path, platform, query)

        # Log deployment
        if result.get("success"):
            deployment = {
                "project": project_path,
                "platform": platform_name,
                "url": result.get("url", ""),
                "deployed_at": datetime.now().isoformat(),
                "status": "live"
            }
            self.deployments.append(deployment)
            self._save_deployments()

        return result

    async def _deploy_github_pages(self, project_path: str, query: str) -> Dict[str, Any]:
        """Deploy to GitHub Pages using gh CLI."""
        project_name = os.path.basename(project_path)

        # Check if gh is available
        gh_check = subprocess.run(["which", "gh"], capture_output=True)
        if gh_check.returncode != 0:
            return {
                "success": False,
                "message": "❌ GitHub CLI (gh) not installed!\n\n"
                          "Install it:\n"
                          "```bash\n"
                          "# Termux:\npkg install gh\n\n"
                          "# Linux:\nsudo apt install gh\n\n"
                          "# Then authenticate:\ngh auth login\n```"
            }

        # Check if git is available
        git_check = subprocess.run(["which", "git"], capture_output=True)
        if git_check.returncode != 0:
            return {"success": False, "message": "❌ Git not installed! Run: pkg install git"}

        try:
            # Initialize git repo if needed
            if not os.path.exists(os.path.join(project_path, ".git")):
                subprocess.run(["git", "init"], cwd=project_path, capture_output=True)
                subprocess.run(["git", "add", "."], cwd=project_path, capture_output=True)
                subprocess.run(
                    ["git", "commit", "-m", "Initial commit"],
                    cwd=project_path, capture_output=True
                )

            # Create GitHub repo
            result = subprocess.run(
                ["gh", "repo", "create", project_name, "--public",
                 "--source=.", "--push", "--remote=origin"],
                cwd=project_path, capture_output=True, text=True, timeout=60
            )

            if result.returncode != 0:
                # Maybe repo already exists, try pushing
                subprocess.run(
                    ["git", "push", "-u", "origin", "main"],
                    cwd=project_path, capture_output=True, timeout=60
                )

            # Enable GitHub Pages
            pages_result = subprocess.run(
                ["gh", "api", f"repos/{{owner}}/{project_name}/pages",
                 "-X", "POST", "-f", "build_type=legacy",
                 "-f", "source.branch=main", "-f", "source.path=/"],
                cwd=project_path, capture_output=True, text=True, timeout=30
            )

            # Get the repo URL
            repo_url = f"https://github.com/{{owner}}/{project_name}"
            pages_url = f"https://{{owner}}.github.io/{project_name}"

            return {
                "success": True,
                "url": pages_url,
                "repo_url": repo_url,
                "message": f"🎉 **Deployed to GitHub Pages!**\n\n"
                          f"🌐 **URL:** {pages_url}\n"
                          f"📦 **Repo:** {repo_url}\n\n"
                          f"⏳ Note: It may take 1-2 minutes for the site to go live."
            }
        except Exception as e:
            return {"success": False, "message": f"❌ Deployment failed: {str(e)}"}

    async def _deploy_netlify(self, project_path: str, query: str) -> Dict[str, Any]:
        """Deploy to Netlify using CLI."""
        # Check for netlify CLI
        cli_check = subprocess.run(["which", "netlify"], capture_output=True)
        if cli_check.returncode != 0:
            # Try npx
            return await self._deploy_npx_netlify(project_path)

        try:
            result = subprocess.run(
                ["netlify", "deploy", "--prod", "--dir", project_path],
                capture_output=True, text=True, timeout=120
            )

            if result.returncode == 0:
                # Extract URL from output
                url_match = re.search(r'Website URL:\s*(https?://\S+)', result.stdout)
                url = url_match.group(1) if url_match else "Check Netlify dashboard"

                return {
                    "success": True,
                    "url": url,
                    "message": f"🎉 **Deployed to Netlify!**\n\n🌐 **URL:** {url}"
                }
            else:
                return {"success": False, "message": f"❌ {result.stderr}"}
        except Exception as e:
            return {"success": False, "message": f"❌ {str(e)}"}

    async def _deploy_npx_netlify(self, project_path: str) -> Dict[str, Any]:
        """Deploy to Netlify using npx (no install needed)."""
        try:
            result = subprocess.run(
                ["npx", "netlify-cli", "deploy", "--prod", "--dir", project_path],
                capture_output=True, text=True, timeout=180
            )
            if result.returncode == 0:
                url_match = re.search(r'Website URL:\s*(https?://\S+)', result.stdout)
                url = url_match.group(1) if url_match else "Check dashboard"
                return {"success": True, "url": url,
                        "message": f"🎉 **Deployed to Netlify!**\n\n🌐 **URL:** {url}"}
            return {"success": False, "message": f"❌ {result.stderr}"}
        except Exception as e:
            return {"success": False, "message": f"❌ {str(e)}"}

    async def _deploy_surge(self, project_path: str, query: str) -> Dict[str, Any]:
        """Deploy to Surge.sh."""
        cli_check = subprocess.run(["which", "surge"], capture_output=True)
        if cli_check.returncode != 0:
            return {
                "success": False,
                "message": "❌ Surge not installed!\n\n"
                          "Install: `npm i -g surge`\n"
                          "Then run: `surge` in your project directory"
            }

        try:
            domain = os.path.basename(project_path).lower().replace("_", "-")
            domain = f"{domain}.surge.sh"

            result = subprocess.run(
                ["surge", project_path, domain],
                capture_output=True, text=True, timeout=60
            )

            if result.returncode == 0:
                return {
                    "success": True,
                    "url": f"https://{domain}",
                    "message": f"🎉 **Deployed to Surge!**\n\n🌐 **URL:** https://{domain}"
                }
            return {"success": False, "message": f"❌ {result.stderr}"}
        except Exception as e:
            return {"success": False, "message": f"❌ {str(e)}"}

    async def _deploy_vercel(self, project_path: str, query: str) -> Dict[str, Any]:
        """Deploy to Vercel."""
        cli_check = subprocess.run(["which", "vercel"], capture_output=True)
        if cli_check.returncode != 0:
            return {
                "success": False,
                "message": "❌ Vercel CLI not installed!\n\n"
                          "Install: `npm i -g vercel`\n"
                          "Then: `vercel login` and `vercel --prod`"
            }

        try:
            result = subprocess.run(
                ["vercel", "--prod", "--yes"],
                cwd=project_path, capture_output=True, text=True, timeout=120
            )

            if result.returncode == 0:
                url_match = re.search(r'https?://\S+\.vercel\.app', result.stdout)
                url = url_match.group() if url_match else "Check Vercel dashboard"
                return {
                    "success": True, "url": url,
                    "message": f"🎉 **Deployed to Vercel!**\n\n🌐 **URL:** {url}"
                }
            return {"success": False, "message": f"❌ {result.stderr}"}
        except Exception as e:
            return {"success": False, "message": f"❌ {str(e)}"}

    async def _deploy_firebase(self, project_path: str, query: str) -> Dict[str, Any]:
        """Deploy to Firebase Hosting."""
        cli_check = subprocess.run(["which", "firebase"], capture_output=True)
        if cli_check.returncode != 0:
            return {
                "success": False,
                "message": "❌ Firebase CLI not installed!\n\n"
                          "Install: `npm i -g firebase-tools`\n"
                          "Then: `firebase login` and `firebase init`"
            }

        try:
            result = subprocess.run(
                ["firebase", "deploy", "--only", "hosting"],
                cwd=project_path, capture_output=True, text=True, timeout=120
            )
            if result.returncode == 0:
                url_match = re.search(r'https?://\S+\.web\.app', result.stdout)
                url = url_match.group() if url_match else "Check Firebase console"
                return {"success": True, "url": url,
                        "message": f"🎉 **Deployed to Firebase!**\n\n🌐 **URL:** {url}"}
            return {"success": False, "message": f"❌ {result.stderr}"}
        except Exception as e:
            return {"success": False, "message": f"❌ {str(e)}"}

    async def _deploy_generic(
        self, project_path: str, platform: str, query: str
    ) -> Dict[str, Any]:
        """Generic deployment using AI to generate instructions."""
        instructions = await self.providers.generate_text(
            prompt=f"Generate step-by-step deployment instructions for deploying "
                   f"a website from {project_path} to {platform}. "
                   f"Include the exact commands to run.",
            system_prompt="Provide clear, actionable deployment steps with exact commands.",
            max_tokens=2048,
            temperature=0.3
        )

        return {
            "success": True,
            "message": f"📋 **Deployment Instructions for {platform}:**\n\n{instructions}"
        }

    async def _deploy_current(self, platform: str, query: str) -> Dict[str, Any]:
        """Deploy without specifying a project."""
        return {
            "success": False,
            "message": f"❓ **Which project should I deploy to {self.PLATFORMS.get(platform, {}).get('name', platform)}?**\n\n"
                      f"Available projects:\n" +
                      "\n".join(f"  📁 {p}" for p in os.listdir(
                          os.path.expanduser("~/omni-ai-projects")
                      ) if os.path.isdir(os.path.join(
                          os.path.expanduser("~/omni-ai-projects"), p
                      ))) +
                      "\n\nSay: 'Deploy [project-name] to " +
                      self.PLATFORMS.get(platform, {}).get('name', platform) + "'"
        }

    async def _deploy_smart(self, query: str) -> Dict[str, Any]:
        """Smart deploy — recommend the best platform."""
        return {
            "success": True,
            "message": "🚀 **Deploy Your Project**\n\n"
                      "**Available Platforms (all FREE):**\n\n"
                      "1. 🐙 **GitHub Pages** — Best for static sites\n"
                      "   Say: 'Deploy to GitHub Pages'\n\n"
                      "2. 🟢 **Netlify** — Best for modern web apps\n"
                      "   Say: 'Deploy to Netlify'\n\n"
                      "3. ▲ **Vercel** — Best for React/Next.js\n"
                      "   Say: 'Deploy to Vercel'\n\n"
                      "4. 🏔️ **Surge.sh** — Fastest deployment\n"
                      "   Say: 'Deploy to surge'\n\n"
                      "5. ☁️ **Cloudflare Pages** — Best CDN\n"
                      "   Say: 'Deploy to Cloudflare'\n\n"
                      "**Example:** 'Deploy my portfolio to GitHub Pages'"
        }

    async def _list_deployments(self, query: str) -> Dict[str, Any]:
        """List all deployments."""
        if not self.deployments:
            return {
                "success": True,
                "message": "📋 **No deployments yet.**\n\n"
                          "Deploy a project with: 'Deploy [project] to [platform]'"
            }

        message = "📋 **Your Deployments:**\n\n"
        for d in self.deployments:
            message += f"🌐 **{d.get('platform', 'Unknown')}**\n"
            message += f"   Project: {d.get('project', 'Unknown')}\n"
            message += f"   URL: {d.get('url', 'N/A')}\n"
            message += f"   Deployed: {d.get('deployed_at', 'N/A')}\n\n"

        return {"success": True, "message": message}

    async def _undeploy(self, query: str) -> Dict[str, Any]:
        """Remove a deployment."""
        return {
            "success": False,
            "message": "🗑️ **To remove a deployment:**\n\n"
                      "• GitHub Pages: Delete the gh-pages branch\n"
                      "• Netlify: Run `netlify sites:delete`\n"
                      "• Vercel: Run `vercel remove`\n"
                      "• Surge: Run `surge teardown domain.surge.sh`"
        }

    def _load_deployments(self):
        if os.path.exists(self.deployments_file):
            try:
                with open(self.deployments_file, 'r') as f:
                    self.deployments = json.load(f)
            except json.JSONDecodeError:
                self.deployments = []

    def _save_deployments(self):
        os.makedirs(os.path.dirname(self.deployments_file), exist_ok=True)
        with open(self.deployments_file, 'w') as f:
            json.dump(self.deployments, f, indent=2)
