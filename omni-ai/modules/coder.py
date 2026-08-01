"""
O.M.N.I. AI — Coder Module
Write, execute, debug, and explain code in any language.
"""

import os
import subprocess
import tempfile
import json
import re
import time
from typing import Dict, Any, List, Optional, Tuple


class CoderModule:
    """
    Code generation and execution module.
    Supports: Python, JavaScript, C, C++, Java, Rust, Go, Bash, and more.
    """

    LANGUAGES = {
        "python": {"ext": ".py", "cmd": "python3", "comment": "#"},
        "python2": {"ext": ".py", "cmd": "python2", "comment": "#"},
        "javascript": {"ext": ".js", "cmd": "node", "comment": "//"},
        "typescript": {"ext": ".ts", "cmd": "npx tsx", "comment": "//"},
        "bash": {"ext": ".sh", "cmd": "bash", "comment": "#"},
        "sh": {"ext": ".sh", "cmd": "sh", "comment": "#"},
        "c": {"ext": ".c", "cmd": "gcc -o /tmp/out && /tmp/out", "comment": "//"},
        "cpp": {"ext": ".cpp", "cmd": "g++ -o /tmp/out && /tmp/out", "comment": "//"},
        "java": {"ext": ".java", "cmd": "javac && java", "comment": "//"},
        "rust": {"ext": ".rs", "cmd": "rustc -o /tmp/out && /tmp/out", "comment": "//"},
        "go": {"ext": ".go", "cmd": "go run", "comment": "//"},
        "ruby": {"ext": ".rb", "cmd": "ruby", "comment": "#"},
        "php": {"ext": ".php", "cmd": "php", "comment": "//"},
        "perl": {"ext": ".pl", "cmd": "perl", "comment": "#"},
        "lua": {"ext": ".lua", "cmd": "lua", "comment": "--"},
        "r": {"ext": ".R", "cmd": "Rscript", "comment": "#"},
        "swift": {"ext": ".swift", "cmd": "swift", "comment": "//"},
        "kotlin": {"ext": ".kt", "cmd": "kotlin", "comment": "//"},
        "dart": {"ext": ".dart", "cmd": "dart run", "comment": "//"},
        "haskell": {"ext": ".hs", "cmd": "runhaskell", "comment": "--"},
        "sql": {"ext": ".sql", "cmd": "sqlite3", "comment": "--"},
        "html": {"ext": ".html", "cmd": "", "comment": "<!--"},
        "css": {"ext": ".css", "cmd": "", "comment": "/*"},
        "json": {"ext": ".json", "cmd": "", "comment": ""},
        "yaml": {"ext": ".yaml", "cmd": "", "comment": "#"},
        "xml": {"ext": ".xml", "cmd": "", "comment": "<!--"},
        "markdown": {"ext": ".md", "cmd": "", "comment": "<!--"},
    }

    def __init__(self, permission_manager, provider_manager, memory):
        self.permission = permission_manager
        self.providers = provider_manager
        self.memory = memory
        self.work_dir = os.path.expanduser("~/omni-ai-workspace")
        os.makedirs(self.work_dir, exist_ok=True)

    def get_description(self) -> str:
        return """💻 **Coder Module** — I can write, execute, and debug code in any language.

**Capabilities:**
- Write code from scratch based on your description
- Execute code and show output
- Debug and fix errors
- Explain code line by line
- Refactor and optimize code
- Convert between languages
- Generate tests
- Create project scaffolding

**Supported Languages:**
Python, JavaScript, TypeScript, C, C++, Java, Rust, Go, Ruby, PHP,
Bash, Lua, R, Swift, Kotlin, Dart, Haskell, SQL, HTML/CSS, and more.

**Examples:**
- "Write a Python web scraper for Wikipedia"
- "Create a REST API in Node.js"
- "Debug this code: [paste code]"
- "Convert this Python to Rust"
- "Write unit tests for this function"
"""

    async def process(self, query: str, context: Dict = None) -> Dict[str, Any]:
        """Process a coding request."""
        query_lower = query.lower()

        # Detect the intent
        if any(w in query_lower for w in ["run", "execute", "test"]):
            return await self._execute_query(query)
        elif any(w in query_lower for w in ["debug", "fix", "error", "bug"]):
            return await self._debug_query(query)
        elif any(w in query_lower for w in ["explain", "what does", "how does"]):
            return await self._explain_query(query)
        elif any(w in query_lower for w in ["convert", "translate", "port"]):
            return await self._convert_query(query)
        elif any(w in query_lower for w in ["refactor", "optimize", "improve"]):
            return await self._refactor_query(query)
        elif any(w in query_lower for w in ["test", "unit test", "test case"]):
            return await self._test_query(query)
        else:
            return await self._generate_code(query)

    async def _generate_code(self, query: str) -> Dict[str, Any]:
        """Generate code based on description."""
        system_prompt = """You are an expert programmer. Generate clean, well-commented code.

IMPORTANT: Always respond with a JSON object in this exact format:
{
    "language": "python",
    "filename": "example.py",
    "code": "the actual code here",
    "explanation": "brief explanation of what the code does",
    "how_to_run": "command to run the code"
}

Make sure the code is complete, working, and well-documented.
Use best practices and modern patterns for the language."""

        messages = self.memory.get_context_messages(10)
        messages.append({"role": "user", "content": query})

        response = await self.providers.generate_text(
            prompt=query,
            messages=messages,
            system_prompt=system_prompt,
            max_tokens=8192,
            temperature=0.3
        )

        # Parse response
        try:
            code_data = json.loads(response)
        except json.JSONDecodeError:
            # Try to extract JSON from response
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                try:
                    code_data = json.loads(json_match.group())
                except json.JSONDecodeError:
                    code_data = {
                        "language": "python",
                        "filename": "generated.py",
                        "code": response,
                        "explanation": "Generated code",
                        "how_to_run": "python3 generated.py"
                    }
            else:
                code_data = {
                    "language": "python",
                    "filename": "generated.py",
                    "code": response,
                    "explanation": "Generated code",
                    "how_to_run": "python3 generated.py"
                }

        # Save the file
        filename = code_data.get("filename", "generated.py")
        code = code_data.get("code", response)
        filepath = os.path.join(self.work_dir, filename)
        os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else self.work_dir, exist_ok=True)

        # Ask permission to save
        perm = self.permission.request_permission(
            module="coder",
            action="write_file",
            description=f"Save generated code to {filename}",
            details={"filename": filename, "language": code_data.get("language", "unknown"),
                     "lines": code.count(chr(10)) + 1}
        )

        if perm.status.value in ("approved", "auto_approved"):
            with open(filepath, 'w') as f:
                f.write(code)

            return {
                "success": True,
                "code": code,
                "language": code_data.get("language", "unknown"),
                "filename": filepath,
                "explanation": code_data.get("explanation", ""),
                "how_to_run": code_data.get("how_to_run", ""),
                "message": f"✅ Code saved to `{filepath}`\n\n"
                          f"**Language:** {code_data.get('language', 'unknown')}\n"
                          f"**Lines:** {code.count(chr(10)) + 1}\n\n"
                          f"**Explanation:** {code_data.get('explanation', '')}\n\n"
                          f"**To run:** `{code_data.get('how_to_run', '')}`"
            }
        else:
            return {"success": False, "message": "❌ Permission denied. Code not saved."}

    async def _execute_code(self, code: str, language: str) -> Dict[str, Any]:
        """Execute code and return output."""
        lang_config = self.LANGUAGES.get(language.lower())
        if not lang_config:
            return {"success": False, "message": f"❌ Unsupported language: {language}"}

        ext = lang_config["ext"]
        cmd = lang_config["cmd"]

        if not cmd:
            return {"success": False, "message": f"❌ Cannot execute {language} files directly"}

        # Save to temp file
        with tempfile.NamedTemporaryFile(
            mode='w', suffix=ext, delete=False, dir=self.work_dir
        ) as f:
            f.write(code)
            temp_path = f.name

        # Ask permission
        perm = self.permission.request_permission(
            module="coder",
            action="run_code",
            description=f"Execute {language} code",
            details={"language": language, "file": temp_path, "lines": code.count(chr(10)) + 1}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            os.unlink(temp_path)
            return {"success": False, "message": "❌ Permission denied. Code not executed."}

        # Execute
        try:
            if language in ("c", "cpp"):
                output_file = temp_path.replace(ext, "")
                compile_cmd = f"{cmd.split('&&')[0].strip().replace('/tmp/out', output_file)} {temp_path}"
                compile_result = subprocess.run(
                    compile_cmd, shell=True, capture_output=True, text=True, timeout=30
                )
                if compile_result.returncode != 0:
                    return {
                        "success": False,
                        "message": f"❌ Compilation error:\n```\n{compile_result.stderr}\n```"
                    }
                run_result = subprocess.run(
                    output_file, capture_output=True, text=True, timeout=30
                )
                output = run_result.stdout
                errors = run_result.stderr
            elif language == "java":
                # Extract class name
                class_match = re.search(r'public\s+class\s+(\w+)', code)
                if class_match:
                    class_name = class_match.group(1)
                    java_file = os.path.join(self.work_dir, f"{class_name}.java")
                    with open(java_file, 'w') as jf:
                        jf.write(code)
                    subprocess.run(
                        f"javac {java_file}", shell=True, capture_output=True, timeout=30
                    )
                    result = subprocess.run(
                        f"java -cp {self.work_dir} {class_name}",
                        shell=True, capture_output=True, text=True, timeout=30
                    )
                    output = result.stdout
                    errors = result.stderr
                else:
                    return {"success": False, "message": "❌ Could not find public class name"}
            elif language == "go":
                result = subprocess.run(
                    f"go run {temp_path}", shell=True, capture_output=True, text=True,
                    timeout=30, cwd=self.work_dir
                )
                output = result.stdout
                errors = result.stderr
            else:
                result = subprocess.run(
                    f"{cmd} {temp_path}", shell=True, capture_output=True, text=True,
                    timeout=30, cwd=self.work_dir
                )
                output = result.stdout
                errors = result.stderr

            response = f"✅ **Code executed successfully**\n\n```\n{output}\n```"
            if errors:
                response += f"\n\n⚠️ **Stderr:**\n```\n{errors}\n```"

            return {"success": True, "output": output, "errors": errors, "message": response}

        except subprocess.TimeoutExpired:
            return {"success": False, "message": "❌ Code execution timed out (30s limit)"}
        except Exception as e:
            return {"success": False, "message": f"❌ Execution error: {str(e)}"}
        finally:
            try:
                os.unlink(temp_path)
            except:
                pass

    async def _execute_query(self, query: str) -> Dict[str, Any]:
        """Handle 'run/execute' requests — extract code and execute it."""
        # Try to find code blocks in the query
        code_match = re.search(r'```(\w+)?\n([\s\S]*?)```', query)
        if code_match:
            language = code_match.group(1) or "python"
            code = code_match.group(2)
            return await self._execute_code(code, language)

        # Otherwise, generate and execute
        gen_result = await self._generate_code(query)
        if gen_result.get("success"):
            code = gen_result.get("code", "")
            language = gen_result.get("language", "python")
            exec_result = await self._execute_code(code, language)
            return {
                "success": True,
                "generated": gen_result,
                "execution": exec_result,
                "message": f"{gen_result['message']}\n\n---\n\n{exec_result['message']}"
            }
        return gen_result

    async def _debug_query(self, query: str) -> Dict[str, Any]:
        """Debug code and suggest fixes."""
        system_prompt = """You are an expert debugger. Analyze the code/error and provide fixes.

Respond with JSON:
{
    "issue": "description of the bug",
    "fix": "the corrected code",
    "explanation": "why the bug occurred and how the fix works",
    "language": "python",
    "filename": "fixed.py"
}"""

        response = await self.providers.generate_text(
            prompt=query,
            system_prompt=system_prompt,
            max_tokens=4096,
            temperature=0.2
        )

        try:
            data = json.loads(response)
            return {
                "success": True,
                "message": f"🐛 **Bug Found:** {data.get('issue', 'Unknown')}\n\n"
                          f"**Fix:**\n```{data.get('language', '')}\n{data.get('fix', '')}\n```\n\n"
                          f"**Explanation:** {data.get('explanation', '')}"
            }
        except json.JSONDecodeError:
            return {"success": True, "message": f"🐛 **Debug Analysis:**\n\n{response}"}

    async def _explain_query(self, query: str) -> Dict[str, Any]:
        """Explain code."""
        system_prompt = """Explain the code in detail. Break it down line by line if needed.
Use markdown formatting for clarity."""

        response = await self.providers.generate_text(
            prompt=query,
            system_prompt=system_prompt,
            max_tokens=4096,
            temperature=0.3
        )
        return {"success": True, "message": f"📖 **Code Explanation:**\n\n{response}"}

    async def _convert_query(self, query: str) -> Dict[str, Any]:
        """Convert code between languages."""
        system_prompt = """Convert the code to the requested language.
Respond with JSON:
{
    "source_language": "python",
    "target_language": "javascript",
    "converted_code": "the converted code",
    "notes": "any important differences or caveats"
}"""

        response = await self.providers.generate_text(
            prompt=query,
            system_prompt=system_prompt,
            max_tokens=4096,
            temperature=0.2
        )

        try:
            data = json.loads(response)
            return {
                "success": True,
                "message": f"🔄 **Converted from {data.get('source_language', '?')} "
                          f"to {data.get('target_language', '?')}:**\n\n"
                          f"```{data.get('target_language', '')}\n"
                          f"{data.get('converted_code', '')}\n```\n\n"
                          f"**Notes:** {data.get('notes', '')}"
            }
        except json.JSONDecodeError:
            return {"success": True, "message": f"🔄 **Code Conversion:**\n\n{response}"}

    async def _refactor_query(self, query: str) -> Dict[str, Any]:
        """Refactor and optimize code."""
        system_prompt = """Refactor and optimize the code. Make it cleaner, more efficient, and follow best practices.

Respond with JSON:
{
    "refactored_code": "the improved code",
    "changes": ["list of changes made"],
    "performance_notes": "any performance improvements"
}"""

        response = await self.providers.generate_text(
            prompt=query,
            system_prompt=system_prompt,
            max_tokens=4096,
            temperature=0.3
        )

        try:
            data = json.loads(response)
            changes = "\n".join(f"- {c}" for c in data.get("changes", []))
            return {
                "success": True,
                "message": f"✨ **Refactored Code:**\n\n```{data.get('refactored_code', '')}\n```\n\n"
                          f"**Changes:**\n{changes}\n\n"
                          f"**Performance:** {data.get('performance_notes', '')}"
            }
        except json.JSONDecodeError:
            return {"success": True, "message": f"✨ **Refactored Code:**\n\n{response}"}

    async def _test_query(self, query: str) -> Dict[str, Any]:
        """Generate unit tests."""
        system_prompt = """Generate comprehensive unit tests for the given code.
Use the appropriate testing framework for the language.

Respond with JSON:
{
    "test_code": "the test code",
    "framework": "pytest",
    "test_count": 5,
    "coverage": "what aspects are tested"
}"""

        response = await self.providers.generate_text(
            prompt=query,
            system_prompt=system_prompt,
            max_tokens=4096,
            temperature=0.3
        )

        try:
            data = json.loads(response)
            return {
                "success": True,
                "message": f"🧪 **Unit Tests Generated:**\n\n"
                          f"**Framework:** {data.get('framework', 'unknown')}\n"
                          f"**Tests:** {data.get('test_count', '?')} test cases\n\n"
                          f"```{data.get('test_code', '')}\n```\n\n"
                          f"**Coverage:** {data.get('coverage', '')}"
            }
        except json.JSONDecodeError:
            return {"success": True, "message": f"🧪 **Tests:**\n\n{response}"}

    def list_work_files(self) -> List[str]:
        """List files in the workspace."""
        files = []
        for root, dirs, filenames in os.walk(self.work_dir):
            for f in filenames:
                files.append(os.path.join(root, f))
        return files
