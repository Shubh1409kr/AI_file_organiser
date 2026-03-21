import os
import sys
import subprocess
import yaml

class SystemScheduler:
    def __init__(self, config_path: str = "config.yaml"):
        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)
            
        self.enabled = self.config.get('scheduler', {}).get('enabled', True)
        self.task_name = "AI_File_Organiser_Weekly_Scan"

    def register_windows_task(self):
        """
        Registers a Windows Task to run the monitor python script weekly.
        Will be executed using schtasks.
        """
        if not self.enabled:
            return
            
        script_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "monitor.py"))
        python_exe = sys.executable
        
        # We specify Sunday at 2am weekly
        cmd = [
            "schtasks", "/create", "/tn", self.task_name,
            "/tr", f"{python_exe} {script_path}",
            "/sc", "weekly", "/d", "SUN", "/st", "02:00", "/f"
        ]
        
        try:
            # We use check=True to raise an exception if it fails
            subprocess.run(cmd, check=True, capture_output=True, text=True)
            print(f"Successfully registered Windows scheduled task: {self.task_name}")
        except subprocess.CalledProcessError as e:
            print(f"Failed to register Windows task. You may need Administrator privileges: {e.stderr}")

    def unregister_windows_task(self):
        """Removes the scheduled weekly checking task."""
        cmd = ["schtasks", "/delete", "/tn", self.task_name, "/f"]
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            print("Successfully unregistered scheduled task.")
        except subprocess.CalledProcessError:
            pass
