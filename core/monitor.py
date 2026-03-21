from core.scanner import FileScanner
from core.organiser import Organiser

class Monitor:
    def __init__(self, config_path: str = "config.yaml"):
        self.scanner = FileScanner(config_path)
        self.organiser = Organiser(config_path)

    def run_periodic_check(self) -> dict:
        """
        Runs the file scanner to detect changes, and then runs the
        organiser clustering to detect drift and group new files.
        """
        print("Starting Monitor periodic check...")
        
        # 1. Scan for new, updated, and deleted files
        scan_stats = self.scanner.scan()
        
        # 2. Re-cluster files that haven't been successfully organized yet
        organized_groups = self.organiser.cluster_files()
        
        # 3. Detect drift among files that user already approved and moved
        drift_files = self.organiser.diff_with_current_structure()
        
        print(f"Scan Stats: {scan_stats}")
        print(f"Drift count: {len(drift_files)}")
        
        return {
            "scan_stats": scan_stats,
            "drift_count": len(drift_files),
            "new_groups": len(organized_groups)
        }

if __name__ == "__main__":
    # Entry point for the Windows Task Scheduler command
    monitor = Monitor(os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.yaml"))
    monitor.run_periodic_check()
