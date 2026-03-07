import os
import sys
import shutil
import subprocess
import platform
import venv
from pathlib import Path

# Configuration
MIN_PYTHON_VERSION = (3, 10)
MIN_NODE_VERSION = 18

class Installer:
    def __init__(self):
        self.root = Path(__file__).parent.resolve()
        self.venv_dir = self.root / ".venv"
        self.python_bin = self.venv_dir / "Scripts" / "python.exe" if platform.system() == "Windows" else self.venv_dir / "bin" / "python"
        self.pip_bin = self.venv_dir / "Scripts" / "pip.exe" if platform.system() == "Windows" else self.venv_dir / "bin" / "pip"
        self.sidecar_dir = self.root / "src" / "sidecar"

    def print_step(self, msg):
        print(f"\n[STEP] {msg}")

    def check_prerequisites(self):
        self.print_step("Checking prerequisites...")
        
        # Python
        ver = sys.version_info
        if ver < MIN_PYTHON_VERSION:
            print(f"Error: Python {MIN_PYTHON_VERSION[0]}.{MIN_PYTHON_VERSION[1]}+ required, found {ver.major}.{ver.minor}")
            sys.exit(1)
        print(f"✓ Python {ver.major}.{ver.minor}")

        # Node.js
        try:
            node_ver = subprocess.check_output(["node", "--version"], text=True).strip()
            # simple check like v18.x.x
            major = int(node_ver.lstrip('v').split('.')[0])
            if major < MIN_NODE_VERSION:
                print(f"Error: Node.js {MIN_NODE_VERSION}+ required, found {node_ver}")
                sys.exit(1)
            print(f"✓ Node.js {node_ver}")
        except FileNotFoundError:
            print("Error: Node.js not found. Please install Node.js first.")
            sys.exit(1)

    def create_venv(self):
        self.print_step("Setting up Python virtual environment...")
        if not self.venv_dir.exists():
            venv.create(self.venv_dir, with_pip=True)
            print(f"Created venv at {self.venv_dir}")
        else:
            print("Virtual environment already exists.")

    def install_python_deps(self):
        self.print_step("Installing Python dependencies...")
        req_file = self.root / "requirements.txt"
        if not req_file.exists():
            print("Error: requirements.txt not found.")
            sys.exit(1)
        
        subprocess.check_call([str(self.python_bin), "-m", "pip", "install", "--upgrade", "pip"])
        subprocess.check_call([str(self.pip_bin), "install", "-r", str(req_file)])

    def install_node_deps(self):
        self.print_step("Installing Node.js sidecar dependencies...")
        if not (self.sidecar_dir / "package.json").exists():
            print("Error: Sidecar package.json not found.")
            sys.exit(1)
        
        # npm install
        shell = platform.system() == "Windows"
        subprocess.check_call(["npm", "install"], cwd=str(self.sidecar_dir), shell=shell)

    def generate_config(self):
        self.print_step("Generating Trae configuration...")
        
        main_script = self.root / "src" / "main.py"
        python_cmd = str(self.python_bin).replace("\\", "/")
        script_path = str(main_script).replace("\\", "/")
        
        config_json = f"""
{{
  "mcpServers": {{
    "code-graph": {{
      "command": "{python_cmd}",
      "args": ["{script_path}"]
    }}
  }}
}}
"""
        print("-" * 50)
        print("Installation Complete! 🎉")
        print("-" * 50)
        print("\nTo configure Trae, open your settings file:")
        print("  Windows: %APPDATA%\\Trae\\config.json")
        print("  Mac/Linux: ~/.config/Trae/config.json")
        print("\nAnd append the following configuration:")
        print(config_json)
        print("-" * 50)

    def run(self):
        print("=== Code Graph MCP Installer ===")
        self.check_prerequisites()
        self.create_venv()
        self.install_python_deps()
        self.install_node_deps()
        self.generate_config()

if __name__ == "__main__":
    Installer().run()
