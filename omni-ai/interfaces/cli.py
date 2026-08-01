"""
O.M.N.I. AI — CLI Interface
Beautiful terminal interface for O.M.N.I. AI.
"""

import os
import sys
import asyncio
import signal
from datetime import datetime

# Add parent to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.orchestrator import Orchestrator


class CLIInterface:
    """
    Beautiful CLI interface using Rich for terminal rendering.
    """

    BANNER = """
\033[1;36m
   ╔══════════════════════════════════════════════════════════╗
   ║                                                          ║
   ║   ██████╗ ███╗   ███╗███╗   ██╗██╗    █████╗ ██╗        ║
   ║  ██╔═══██╗████╗ ████║████╗  ██║██║   ██╔══██╗██║        ║
   ║  ██║   ██║██╔████╔██║██╔██╗ ██║██║   ███████║██║        ║
   ║  ██║   ██║██║╚██╔╝██║██║╚██╗██║██║   ██╔══██║██║        ║
   ║  ╚██████╔╝██║ ╚═╝ ██║██║ ╚████║██║██╗██║  ██║███████╗   ║
   ║   ╚═════╝ ╚═╝     ╚═╝╚═╝  ╚═══╝╚═╝╚═╝╚═╝  ╚═╝╚══════╝   ║
   ║                                                          ║
   ║   Open Multi-Network Intelligence v1.0                   ║
   ║   "The AI that uses every AI on the planet"              ║
   ║                                                          ║
   ║   Type 'help' for commands • 'quit' to exit             ║
   ║                                                          ║
   ╚══════════════════════════════════════════════════════════╝
\033[0m"""

    def __init__(self):
        self.orchestrator = None
        self.running = True

    def start(self):
        """Start the CLI interface."""
        print(self.BANNER)
        print()

        # Initialize orchestrator
        print("\033[1;33m⏳ Initializing O.M.N.I. AI...\033[0m")
        self.orchestrator = Orchestrator()
        self.orchestrator.set_callbacks(self._display, self._input)

        # Check if setup is needed
        provider_status = self.orchestrator.providers.get_status()
        enabled = sum(1 for p in provider_status.values() if p['enabled'])
        if enabled <= 2:  # Only free providers (duckduckgo, pollinations)
            print()
            print("\033[1;33m⚠️  No API keys configured!\033[0m")
            print("  Some features require API keys (all free to get).")
            print("  Type 'settings' to see how to set them up.")
            print("  You can still use basic features without keys.")
            print()

        print("\033[1;32m✅ O.M.N.I. AI is ready!\033[0m")
        print(f"\033[90m  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\033[0m")
        print()

        # Main loop
        asyncio.run(self._main_loop())

    async def _main_loop(self):
        """Main conversation loop."""
        while self.running:
            try:
                # Get user input
                user_input = input("\033[1;32m🧑 You › \033[0m").strip()

                if not user_input:
                    continue

                # Check for quit
                if user_input.lower() in ('quit', 'exit', '/quit', '/exit', 'q'):
                    print("\n\033[1;36m👋 Goodbye! Thanks for using O.M.N.I. AI!\033[0m\n")
                    self.running = False
                    break

                # Process with orchestrator
                print("\033[90m⏳ Thinking...\033[0m", end='\r')

                response = await self.orchestrator.process(user_input)

                # Check for quit signal
                if response == "__QUIT__":
                    print("\n\033[1;36m👋 Goodbye!\033[0m\n")
                    self.running = False
                    break

                # Display response
                print()
                self._print_response(response)
                print()

            except KeyboardInterrupt:
                print("\n\033[1;33m💡 Type 'quit' to exit or continue chatting.\033[0m")
            except EOFError:
                print("\n\033[1;36m👋 Goodbye!\033[0m\n")
                self.running = False
                break
            except Exception as e:
                print(f"\n\033[1;31m❌ Error: {str(e)}\033[0m\n")

    def _print_response(self, response: str):
        """Print a formatted response."""
        # Simple markdown-like rendering for terminal
        lines = response.split('\n')
        for line in lines:
            # Headers
            if line.startswith('### '):
                print(f"\033[1;35m  {line[4:]}\033[0m")
            elif line.startswith('## '):
                print(f"\033[1;35m  {line[3:]}\033[0m")
            elif line.startswith('# '):
                print(f"\033[1;35m  {line[2:]}\033[0m")
            # Bold
            elif '**' in line:
                import re
                formatted = re.sub(r'\*\*(.*?)\*\*', r'\033[1m\1\033[0m', line)
                print(f"  {formatted}")
            # Code blocks
            elif line.startswith('```'):
                continue  # Skip code block markers
            # List items
            elif line.strip().startswith(('- ', '* ', '• ')):
                print(f"  \033[1;33m•\033[0m {line.strip()[2:]}")
            # Numbered list
            elif len(line.strip()) > 2 and line.strip()[0].isdigit() and line.strip()[1] in '.):':
                print(f"  {line.strip()}")
            # Empty line
            elif not line.strip():
                print()
            # Regular text
            else:
                print(f"  {line}")

    def _display(self, message: str):
        """Display callback for permission manager."""
        self._print_response(message)

    def _input(self, prompt: str) -> str:
        """Input callback for permission manager."""
        return input(f"\033[1;33m{prompt}\033[0m")


def main():
    """Entry point for CLI."""
    cli = CLIInterface()
    cli.start()


if __name__ == "__main__":
    main()
