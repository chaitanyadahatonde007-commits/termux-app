"""
O.M.N.I. AI — Web Research Module
Search, scrape, and analyze web content.
"""

import os
import json
import re
import requests
from typing import Dict, Any, List
from datetime import datetime
from urllib.parse import urlparse, urljoin


class WebResearchModule:
    """
    Web research module with search, scraping, and analysis capabilities.
    Uses DuckDuckGo (unlimited), Serper, and direct scraping.
    """

    def __init__(self, permission_manager, provider_manager, memory):
        self.permission = permission_manager
        self.providers = provider_manager
        self.memory = memory
        self.research_dir = os.path.expanduser("~/omni-ai-research")
        os.makedirs(self.research_dir, exist_ok=True)

    def get_description(self) -> str:
        return """🔍 **Web Research Module** — Search, scrape, and analyze the web.

**Capabilities:**
- Web search (unlimited via DuckDuckGo)
- Web page scraping and extraction
- Article/content summarization
- Link extraction and analysis
- File downloading
- Price/product comparison
- News monitoring
- Social media research

**Examples:**
- "Search for latest AI news"
- "Scrape the content from https://example.com"
- "Summarize this article: [URL]"
- "Find the best Python tutorials"
- "Download all images from this website"
- "Compare prices for iPhone 15"
- "What's trending on HackerNews?"
"""

    async def process(self, query: str, context: Dict = None) -> Dict[str, Any]:
        """Process a web research request."""
        query_lower = query.lower()

        if any(w in query_lower for w in ["scrape", "extract", "get content", "fetch"]):
            url = self._extract_url(query)
            if url:
                return await self._scrape_page(url)
        elif any(w in query_lower for w in ["summarize", "summary", "tldr"]):
            url = self._extract_url(query)
            if url:
                return await self._summarize_page(url)
        elif any(w in query_lower for w in ["download", "save"]):
            url = self._extract_url(query)
            if url:
                return await self._download_file(url)
        elif any(w in query_lower for w in ["news", "trending", "latest"]):
            return await self._search_news(query)
        elif any(w in query_lower for w in ["compare", "price", "cost"]):
            return await self._compare_prices(query)
        elif any(w in query_lower for w in ["links", "urls", "hyperlinks"]):
            url = self._extract_url(query)
            if url:
                return await self._extract_links(url)
        else:
            return await self._search_web(query)

    async def _search_web(self, query: str, num_results: int = 8) -> Dict[str, Any]:
        """Search the web."""
        perm = self.permission.request_permission(
            module="web_research",
            action="search_web",
            description=f"Search web: {query[:60]}",
            details={"query": query}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        results = await self.providers.search_web(query, num_results)

        if not results:
            return {"success": False, "message": "❌ No results found."}

        message = f"🔍 **Search Results for:** {query}\n\n"
        for i, r in enumerate(results, 1):
            message += f"**{i}. {r.get('title', 'No title')}**\n"
            message += f"   🔗 {r.get('url', '')}\n"
            message += f"   {r.get('snippet', '')}\n\n"

        # Save research
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        research_file = os.path.join(self.research_dir, f"search_{timestamp}.json")
        with open(research_file, 'w') as f:
            json.dump({"query": query, "results": results, "timestamp": timestamp}, f, indent=2)

        return {
            "success": True,
            "results": results,
            "count": len(results),
            "saved_to": research_file,
            "message": message
        }

    async def _scrape_page(self, url: str) -> Dict[str, Any]:
        """Scrape content from a web page."""
        perm = self.permission.request_permission(
            module="web_research",
            action="scrape_page",
            description=f"Scrape: {url[:60]}",
            details={"url": url}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        try:
            from bs4 import BeautifulSoup

            headers = {
                "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36"
            }
            resp = requests.get(url, headers=headers, timeout=30)
            resp.raise_for_status()

            soup = BeautifulSoup(resp.text, 'html.parser')

            # Remove scripts and styles
            for tag in soup(['script', 'style', 'nav', 'footer', 'header']):
                tag.decompose()

            # Extract text
            text = soup.get_text(separator='\n', strip=True)
            # Clean up
            text = re.sub(r'\n{3,}', '\n\n', text)

            # Extract title
            title = soup.title.string if soup.title else "No title"

            # Extract metadata
            meta = {}
            for tag in soup.find_all('meta'):
                name = tag.get('name', tag.get('property', ''))
                content = tag.get('content', '')
                if name and content:
                    meta[name] = content

            # Save
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            domain = urlparse(url).netloc.replace('.', '_')
            save_file = os.path.join(self.research_dir, f"scrape_{domain}_{timestamp}.txt")
            with open(save_file, 'w') as f:
                f.write(f"URL: {url}\n")
                f.write(f"Title: {title}\n")
                f.write(f"Scraped: {timestamp}\n")
                f.write("=" * 60 + "\n\n")
                f.write(text[:50000])  # Limit to 50k chars

            return {
                "success": True,
                "title": title,
                "text": text[:5000],
                "full_length": len(text),
                "url": url,
                "meta": meta,
                "saved_to": save_file,
                "message": f"📄 **Page Scraped:** {title}\n\n"
                          f"**URL:** {url}\n"
                          f"**Content Length:** {len(text):,} characters\n"
                          f"**Saved to:** `{save_file}`\n\n"
                          f"**Preview:**\n{text[:1000]}..."
            }
        except Exception as e:
            return {"success": False, "message": f"❌ Scraping failed: {str(e)}"}

    async def _summarize_page(self, url: str) -> Dict[str, Any]:
        """Scrape and summarize a page using AI."""
        # First scrape
        scrape_result = await self._scrape_page(url)
        if not scrape_result.get("success"):
            return scrape_result

        text = scrape_result.get("text", "")
        title = scrape_result.get("title", "")

        # Summarize using AI
        summary = await self.providers.generate_text(
            prompt=f"Summarize this article in 3-5 key points:\n\nTitle: {title}\n\n{text[:4000]}",
            system_prompt="Provide a concise, well-structured summary with key points. Use markdown.",
            max_tokens=1024,
            temperature=0.3
        )

        return {
            "success": True,
            "title": title,
            "url": url,
            "summary": summary,
            "message": f"📝 **Summary of:** {title}\n\n{summary}"
        }

    async def _extract_links(self, url: str) -> Dict[str, Any]:
        """Extract all links from a page."""
        perm = self.permission.request_permission(
            module="web_research",
            action="extract_links",
            description=f"Extract links from: {url[:60]}",
            details={"url": url}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        try:
            from bs4 import BeautifulSoup

            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get(url, headers=headers, timeout=30)
            soup = BeautifulSoup(resp.text, 'html.parser')

            links = []
            for a in soup.find_all('a', href=True):
                href = a['href']
                text = a.get_text(strip=True)
                full_url = urljoin(url, href)
                links.append({"url": full_url, "text": text or "(no text)"})

            message = f"🔗 **Links Found:** {len(links)}\n\n"
            for i, link in enumerate(links[:30], 1):
                message += f"{i}. [{link['text'][:50]}]({link['url']})\n"

            return {
                "success": True,
                "links": links,
                "count": len(links),
                "message": message
            }
        except Exception as e:
            return {"success": False, "message": f"❌ Failed: {str(e)}"}

    async def _download_file(self, url: str) -> Dict[str, Any]:
        """Download a file from a URL."""
        perm = self.permission.request_permission(
            module="web_research",
            action="download_file",
            description=f"Download: {url[:60]}",
            details={"url": url}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get(url, headers=headers, timeout=60, stream=True)
            resp.raise_for_status()

            # Determine filename
            parsed = urlparse(url)
            filename = os.path.basename(parsed.path) or "download"
            filepath = os.path.join(self.research_dir, filename)

            with open(filepath, 'wb') as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)

            size = os.path.getsize(filepath)
            return {
                "success": True,
                "filepath": filepath,
                "size": size,
                "message": f"⬇️ **Downloaded!**\n\n"
                          f"**File:** {filename}\n"
                          f"**Size:** {size:,} bytes\n"
                          f"**Saved to:** `{filepath}`"
            }
        except Exception as e:
            return {"success": False, "message": f"❌ Download failed: {str(e)}"}

    async def _search_news(self, query: str) -> Dict[str, Any]:
        """Search for news articles."""
        news_query = f"{query} news latest"
        return await self._search_web(news_query, num_results=10)

    async def _compare_prices(self, query: str) -> Dict[str, Any]:
        """Compare prices for a product."""
        price_query = f"{query} price buy online"
        result = await self._search_web(price_query, num_results=8)
        if result.get("success"):
            result["message"] = f"💰 **Price Comparison:** {query}\n\n" + result["message"]
        return result

    def _extract_url(self, text: str) -> str:
        """Extract a URL from text."""
        url_match = re.search(r'https?://[^\s<>"]+', text)
        if url_match:
            return url_match.group()
        return None

    def list_research(self) -> List[str]:
        """List all saved research files."""
        files = []
        if os.path.exists(self.research_dir):
            for f in sorted(os.listdir(self.research_dir), reverse=True):
                files.append(os.path.join(self.research_dir, f))
        return files
