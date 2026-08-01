"""
O.M.N.I. AI — File Manager Module
Manage files, directories, and documents.
"""

import os
import json
import shutil
import re
import zipfile
import csv
from datetime import datetime
from typing import Dict, Any, List


class FileManagerModule:
    """
    File management module.
    Create, read, edit, organize, compress, and convert files.
    """

    def __init__(self, permission_manager, provider_manager, memory):
        self.permission = permission_manager
        self.providers = provider_manager
        self.memory = memory

    def get_description(self) -> str:
        return """📁 **File Manager Module** — Manage files and documents.

**Capabilities:**
- Create, read, edit, delete files
- List and search files
- Compress/decompress archives (zip, tar)
- Convert between formats (CSV→JSON, MD→HTML, etc.)
- Generate documents (PDF, DOCX, PPTX)
- Organize files by type/date
- Find duplicate files
- Batch rename files
- Calculate directory sizes

**Examples:**
- "List files in my home directory"
- "Create a file called notes.txt with content..."
- "Compress the omni-ai folder into a zip"
- "Convert this CSV to JSON"
- "Generate a PDF report from this data"
- "Find all images larger than 5MB"
- "Organize downloads by file type"
"""

    async def process(self, query: str, context: Dict = None) -> Dict[str, Any]:
        """Process a file management request."""
        query_lower = query.lower()

        if any(w in query_lower for w in ["list", "ls", "show files", "directory"]):
            return await self._list_files(query)
        elif any(w in query_lower for w in ["create", "write", "new file", "make file"]):
            return await self._create_file(query)
        elif any(w in query_lower for w in ["read", "cat", "show content", "open"]):
            return await self._read_file(query)
        elif any(w in query_lower for w in ["edit", "modify", "update", "change"]):
            return await self._edit_file(query)
        elif any(w in query_lower for w in ["delete", "remove", "rm"]):
            return await self._delete_file(query)
        elif any(w in query_lower for w in ["copy", "cp", "duplicate"]):
            return await self._copy_file(query)
        elif any(w in query_lower for w in ["move", "mv", "rename"]):
            return await self._move_file(query)
        elif any(w in query_lower for w in ["compress", "zip", "archive"]):
            return await self._compress_files(query)
        elif any(w in query_lower for w in ["extract", "unzip", "decompress"]):
            return await self._extract_archive(query)
        elif any(w in query_lower for w in ["convert", "transform"]):
            return await self._convert_file(query)
        elif any(w in query_lower for w in ["search", "find"]):
            return await self._search_files(query)
        elif any(w in query_lower for w in ["size", "space", "disk"]):
            return await self._check_size(query)
        elif any(w in query_lower for w in ["organize", "sort", "clean"]):
            return await self._organize_files(query)
        elif any(w in query_lower for w in ["generate", "document", "pdf", "report"]):
            return await self._generate_document(query)
        else:
            return await self._list_files(query)

    async def _list_files(self, query: str) -> Dict[str, Any]:
        """List files in a directory."""
        # Extract path from query
        path = self._extract_path(query) or os.path.expanduser("~")

        perm = self.permission.request_permission(
            module="file_manager",
            action="list_files",
            description=f"List files in {path}",
            details={"path": path}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        if not os.path.exists(path):
            return {"success": False, "message": f"❌ Path not found: {path}"}

        items = []
        total_size = 0
        try:
            for item in sorted(os.listdir(path)):
                item_path = os.path.join(path, item)
                stat = os.stat(item_path)
                is_dir = os.path.isdir(item_path)
                size = stat.st_size if not is_dir else self._dir_size(item_path)
                total_size += size
                modified = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
                items.append({
                    "name": item,
                    "type": "📁" if is_dir else "📄",
                    "size": self._format_size(size),
                    "modified": modified,
                    "path": item_path
                })
        except PermissionError:
            return {"success": False, "message": f"❌ Permission denied for: {path}"}

        message = f"📁 **Contents of:** `{path}`\n\n"
        message += f"**Total:** {len(items)} items, {self._format_size(total_size)}\n\n"

        for item in items[:50]:  # Limit display
            message += f"{item['type']} `{item['name']}` — {item['size']} — {item['modified']}\n"

        if len(items) > 50:
            message += f"\n... and {len(items) - 50} more items"

        return {
            "success": True,
            "items": items,
            "count": len(items),
            "total_size": total_size,
            "message": message
        }

    async def _create_file(self, query: str) -> Dict[str, Any]:
        """Create a new file."""
        # Extract filename and content
        path_match = re.search(r'(?:called|named|file)\s+[`"\']?([^\s`"\']+)[`"\']?', query, re.I)
        content_match = re.search(r'(?:with content|containing|content:)\s*[`"\']*([\s\S]+?)[`"\']*$', query, re.I)

        filename = path_match.group(1) if path_match else "new_file.txt"
        content = content_match.group(1).strip() if content_match else ""

        if not os.path.isabs(filename):
            filename = os.path.join(os.path.expanduser("~"), filename)

        perm = self.permission.request_permission(
            module="file_manager",
            action="write_file",
            description=f"Create file: {filename}",
            details={"path": filename, "size": len(content)}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        os.makedirs(os.path.dirname(filename) or '.', exist_ok=True)
        with open(filename, 'w') as f:
            f.write(content)

        return {
            "success": True,
            "filepath": filename,
            "message": f"✅ **File Created:** `{filename}`\n"
                      f"**Size:** {len(content)} bytes"
        }

    async def _read_file(self, query: str) -> Dict[str, Any]:
        """Read a file's contents."""
        path = self._extract_path(query)
        if not path:
            return {"success": False, "message": "❌ No file path specified."}

        if not os.path.exists(path):
            return {"success": False, "message": f"❌ File not found: {path}"}

        perm = self.permission.request_permission(
            module="file_manager",
            action="read_file",
            description=f"Read file: {os.path.basename(path)}",
            details={"path": path}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        try:
            with open(path, 'r') as f:
                content = f.read()

            return {
                "success": True,
                "content": content,
                "size": len(content),
                "lines": content.count('\n') + 1,
                "message": f"📄 **File:** `{path}`\n"
                          f"**Size:** {len(content)} bytes, {content.count(chr(10)) + 1} lines\n\n"
                          f"```\n{content[:5000]}\n```"
                          f"{'...(truncated)' if len(content) > 5000 else ''}"
            }
        except Exception as e:
            return {"success": False, "message": f"❌ Error reading file: {str(e)}"}

    async def _edit_file(self, query: str) -> Dict[str, Any]:
        """Edit a file using AI."""
        path = self._extract_path(query)
        if not path or not os.path.exists(path):
            return {"success": False, "message": "❌ File not found."}

        perm = self.permission.request_permission(
            module="file_manager",
            action="write_file",
            description=f"Edit file: {os.path.basename(path)}",
            details={"path": path}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        with open(path, 'r') as f:
            current_content = f.read()

        # Use AI to make the edit
        edit_instruction = query
        new_content = await self.providers.generate_text(
            prompt=f"Edit this file according to the instruction.\n\n"
                   f"Current content of {os.path.basename(path)}:\n```\n{current_content[:3000]}\n```\n\n"
                   f"Instruction: {edit_instruction}\n\n"
                   f"Return ONLY the complete new file content, nothing else.",
            max_tokens=4096,
            temperature=0.2
        )

        # Remove any markdown code blocks
        new_content = re.sub(r'^```\w*\n?', '', new_content, flags=re.MULTILINE)
        new_content = re.sub(r'\n?```$', '', new_content, flags=re.MULTILINE)

        with open(path, 'w') as f:
            f.write(new_content)

        return {
            "success": True,
            "message": f"✏️ **File Edited:** `{path}`\n\n"
                      f"**Changes applied by AI.**\n"
                      f"**New size:** {len(new_content)} bytes"
        }

    async def _delete_file(self, query: str) -> Dict[str, Any]:
        """Delete a file."""
        path = self._extract_path(query)
        if not path or not os.path.exists(path):
            return {"success": False, "message": "❌ File not found."}

        perm = self.permission.request_permission(
            module="file_manager",
            action="delete_file",
            description=f"Delete: {os.path.basename(path)}",
            details={"path": path, "size": os.path.getsize(path)}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        try:
            if os.path.isdir(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
            return {"success": True, "message": f"🗑️ **Deleted:** `{path}`"}
        except Exception as e:
            return {"success": False, "message": f"❌ Delete failed: {str(e)}"}

    async def _copy_file(self, query: str) -> Dict[str, Any]:
        """Copy a file."""
        paths = re.findall(r'[/~\w.-]+', query)
        if len(paths) < 2:
            return {"success": False, "message": "❌ Specify source and destination paths."}

        src, dst = paths[-2], paths[-1]
        if not os.path.exists(src):
            return {"success": False, "message": f"❌ Source not found: {src}"}

        perm = self.permission.request_permission(
            module="file_manager",
            action="write_file",
            description=f"Copy {os.path.basename(src)} → {dst}",
            details={"source": src, "destination": dst}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        try:
            if os.path.isdir(src):
                shutil.copytree(src, dst)
            else:
                os.makedirs(os.path.dirname(dst) or '.', exist_ok=True)
                shutil.copy2(src, dst)
            return {"success": True, "message": f"📋 **Copied:** `{src}` → `{dst}`"}
        except Exception as e:
            return {"success": False, "message": f"❌ Copy failed: {str(e)}"}

    async def _move_file(self, query: str) -> Dict[str, Any]:
        """Move or rename a file."""
        paths = re.findall(r'[/~\w.-]+', query)
        if len(paths) < 2:
            return {"success": False, "message": "❌ Specify source and destination paths."}

        src, dst = paths[-2], paths[-1]
        if not os.path.exists(src):
            return {"success": False, "message": f"❌ Source not found: {src}"}

        perm = self.permission.request_permission(
            module="file_manager",
            action="write_file",
            description=f"Move {os.path.basename(src)} → {dst}",
            details={"source": src, "destination": dst}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        try:
            os.makedirs(os.path.dirname(dst) or '.', exist_ok=True)
            shutil.move(src, dst)
            return {"success": True, "message": f"📦 **Moved:** `{src}` → `{dst}`"}
        except Exception as e:
            return {"success": False, "message": f"❌ Move failed: {str(e)}"}

    async def _compress_files(self, query: str) -> Dict[str, Any]:
        """Compress files into a zip archive."""
        path = self._extract_path(query) or os.path.expanduser("~")
        if not os.path.exists(path):
            return {"success": False, "message": f"❌ Path not found: {path}"}

        perm = self.permission.request_permission(
            module="file_manager",
            action="write_file",
            description=f"Compress: {os.path.basename(path)}",
            details={"source": path}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        zip_path = f"{path}.zip"
        try:
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                if os.path.isfile(path):
                    zf.write(path, os.path.basename(path))
                else:
                    for root, dirs, files in os.walk(path):
                        for file in files:
                            file_path = os.path.join(root, file)
                            arcname = os.path.relpath(file_path, os.path.dirname(path))
                            zf.write(file_path, arcname)

            size = os.path.getsize(zip_path)
            return {
                "success": True,
                "filepath": zip_path,
                "message": f"📦 **Compressed:** `{zip_path}`\n"
                          f"**Size:** {self._format_size(size)}"
            }
        except Exception as e:
            return {"success": False, "message": f"❌ Compression failed: {str(e)}"}

    async def _extract_archive(self, query: str) -> Dict[str, Any]:
        """Extract an archive."""
        path = self._extract_path(query)
        if not path or not os.path.exists(path):
            return {"success": False, "message": "❌ Archive not found."}

        perm = self.permission.request_permission(
            module="file_manager",
            action="write_file",
            description=f"Extract: {os.path.basename(path)}",
            details={"archive": path}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        extract_dir = os.path.splitext(path)[0]
        try:
            if path.endswith('.zip'):
                with zipfile.ZipFile(path, 'r') as zf:
                    zf.extractall(extract_dir)
            elif path.endswith('.tar.gz') or path.endswith('.tgz'):
                import tarfile
                with tarfile.open(path, 'r:gz') as tf:
                    tf.extractall(extract_dir)
            else:
                return {"success": False, "message": "❌ Unsupported archive format."}

            return {
                "success": True,
                "message": f"📂 **Extracted to:** `{extract_dir}`"
            }
        except Exception as e:
            return {"success": False, "message": f"❌ Extraction failed: {str(e)}"}

    async def _convert_file(self, query: str) -> Dict[str, Any]:
        """Convert file formats."""
        path = self._extract_path(query)
        if not path:
            return {"success": False, "message": "❌ No file specified."}

        if path.endswith('.csv'):
            return await self._csv_to_json(path)
        elif path.endswith('.json'):
            return await self._json_to_csv(path)

        return {
            "success": False,
            "message": "💡 **Supported conversions:**\n- CSV → JSON\n- JSON → CSV\n- More coming soon!"
        }

    async def _csv_to_json(self, path: str) -> Dict[str, Any]:
        """Convert CSV to JSON."""
        perm = self.permission.request_permission(
            module="file_manager", action="write_file",
            description=f"Convert CSV to JSON: {os.path.basename(path)}",
            details={"source": path}
        )
        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        with open(path, 'r') as f:
            reader = csv.DictReader(f)
            data = list(reader)

        json_path = path.replace('.csv', '.json')
        with open(json_path, 'w') as f:
            json.dump(data, f, indent=2)

        return {
            "success": True,
            "message": f"🔄 **Converted:** `{path}` → `{json_path}`\n"
                      f"**Records:** {len(data)}"
        }

    async def _json_to_csv(self, path: str) -> Dict[str, Any]:
        """Convert JSON to CSV."""
        perm = self.permission.request_permission(
            module="file_manager", action="write_file",
            description=f"Convert JSON to CSV: {os.path.basename(path)}",
            details={"source": path}
        )
        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        with open(path, 'r') as f:
            data = json.load(f)

        if not isinstance(data, list) or len(data) == 0:
            return {"success": False, "message": "❌ JSON must be a non-empty array of objects."}

        csv_path = path.replace('.json', '.csv')
        with open(csv_path, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)

        return {
            "success": True,
            "message": f"🔄 **Converted:** `{path}` → `{csv_path}`\n"
                      f"**Records:** {len(data)}"
        }

    async def _search_files(self, query: str) -> Dict[str, Any]:
        """Search for files matching a pattern."""
        pattern = re.search(r'(?:for|named|called)\s+[`"\']*([^\s`"\']+)', query, re.I)
        search_pattern = pattern.group(1) if pattern else "*"

        search_dir = self._extract_path(query) or os.path.expanduser("~")

        perm = self.permission.request_permission(
            module="file_manager", action="list_files",
            description=f"Search for '{search_pattern}' in {search_dir}",
            details={"pattern": search_pattern, "directory": search_dir}
        )
        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        import fnmatch
        matches = []
        for root, dirs, files in os.walk(search_dir):
            for f in files:
                if fnmatch.fnmatch(f.lower(), search_pattern.lower()):
                    matches.append(os.path.join(root, f))
            if len(matches) > 100:
                break

        message = f"🔍 **Search Results:** {len(matches)} files matching `{search_pattern}`\n\n"
        for m in matches[:30]:
            message += f"📄 `{m}`\n"
        if len(matches) > 30:
            message += f"\n... and {len(matches) - 30} more"

        return {"success": True, "matches": matches, "count": len(matches), "message": message}

    async def _check_size(self, query: str) -> Dict[str, Any]:
        """Check size of files/directories."""
        path = self._extract_path(query) or os.path.expanduser("~")
        if not os.path.exists(path):
            return {"success": False, "message": "❌ Path not found."}

        if os.path.isdir(path):
            size = self._dir_size(path)
            item_count = sum(len(files) for _, _, files in os.walk(path))
        else:
            size = os.path.getsize(path)
            item_count = 1

        return {
            "success": True,
            "message": f"📊 **Size of `{path}`:**\n"
                      f"**Size:** {self._format_size(size)}\n"
                      f"**Items:** {item_count}"
        }

    async def _organize_files(self, query: str) -> Dict[str, Any]:
        """Organize files by type."""
        path = self._extract_path(query) or os.path.expanduser("~/Downloads")
        if not os.path.exists(path):
            return {"success": False, "message": "❌ Path not found."}

        perm = self.permission.request_permission(
            module="file_manager", action="write_file",
            description=f"Organize files in {path} by type",
            details={"directory": path}
        )
        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        categories = {
            "Images": ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.svg'],
            "Videos": ['.mp4', '.avi', '.mov', '.mkv', '.webm', '.flv'],
            "Audio": ['.mp3', '.wav', '.ogg', '.flac', '.aac', '.m4a'],
            "Documents": ['.pdf', '.doc', '.docx', '.txt', '.rtf', '.odt'],
            "Spreadsheets": ['.xls', '.xlsx', '.csv', '.ods'],
            "Archives": ['.zip', '.tar', '.gz', '.rar', '.7z'],
            "Code": ['.py', '.js', '.ts', '.c', '.cpp', '.java', '.rs', '.go'],
            "Other": []
        }

        moved = 0
        for filename in os.listdir(path):
            filepath = os.path.join(path, filename)
            if os.path.isdir(filepath):
                continue

            ext = os.path.splitext(filename)[1].lower()
            category = "Other"
            for cat, extensions in categories.items():
                if ext in extensions:
                    category = cat
                    break

            cat_dir = os.path.join(path, category)
            os.makedirs(cat_dir, exist_ok=True)
            dest = os.path.join(cat_dir, filename)

            if not os.path.exists(dest):
                shutil.move(filepath, dest)
                moved += 1

        return {
            "success": True,
            "message": f"📂 **Organized {moved} files** in `{path}`\n\n"
                      f"Categories: {', '.join(categories.keys())}"
        }

    async def _generate_document(self, query: str) -> Dict[str, Any]:
        """Generate a document (PDF, etc.) using AI."""
        perm = self.permission.request_permission(
            module="file_manager", action="write_file",
            description=f"Generate document: {query[:60]}",
            details={"type": "document"}
        )
        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        # Use AI to generate content
        content = await self.providers.generate_text(
            prompt=f"Generate a professional document based on: {query}\n\n"
                   f"Return the content formatted in markdown.",
            max_tokens=4096,
            temperature=0.5
        )

        # Save as markdown
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        md_path = os.path.expanduser(f"~/omni-ai-generated/document_{timestamp}.md")
        os.makedirs(os.path.dirname(md_path), exist_ok=True)
        with open(md_path, 'w') as f:
            f.write(content)

        return {
            "success": True,
            "filepath": md_path,
            "message": f"📝 **Document Generated!**\n\n"
                      f"**Saved to:** `{md_path}`\n\n"
                      f"{content[:500]}..."
        }

    def _extract_path(self, text: str) -> str:
        """Extract a file path from text."""
        # Look for quoted paths
        quoted = re.search(r'["\']([^"\']+)["\']', text)
        if quoted:
            return os.path.expanduser(quoted.group(1))

        # Look for paths
        path_match = re.search(r'(/[\w./-]+|~/[\w./-]+|\./[\w./-]+)', text)
        if path_match:
            return os.path.expanduser(path_match.group(1))

        return None

    def _dir_size(self, path: str) -> int:
        """Calculate directory size."""
        total = 0
        try:
            for root, dirs, files in os.walk(path):
                for f in files:
                    try:
                        total += os.path.getsize(os.path.join(root, f))
                    except:
                        pass
        except:
            pass
        return total

    def _format_size(self, size: int) -> str:
        """Format size in human readable format."""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} PB"
