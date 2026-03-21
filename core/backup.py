import os
import datetime
from typing import List, Dict, Any
from core.registry import Registry

class BackupTracker:
    def __init__(self, config_path: str = "config.yaml"):
        self.registry = Registry()

    def get_backup_report(self) -> Dict[str, List[Dict[str, Any]]]:
        """Returns files categorized by their backup status."""
        return self.registry.get_backup_report()

    def get_incremental_backup_list(self) -> List[Dict[str, Any]]:
        """Returns only the files that require backing up."""
        report = self.get_backup_report()
        return report['not_backed_up'] + report['modified_since_backup']

    def generate_backup_command(self, destination_path: str, source_folders: set = frozenset()) -> str:
        """
        Generates a copy/pasteable OS-level backup command (e.g. robocopy for Windows).
        """
        if not source_folders:
            return f"robocopy source_path {destination_path} /MIR /R:1 /W:1"
            
        cmds = []
        for src in source_folders:
            # Create a nice subfolder name in the destination
            folder_name = os.path.basename(os.path.normpath(src))
            if not folder_name:
                folder_name = "Root_Drive"
                
            dest = os.path.join(destination_path, folder_name)
            # /MIR mirrors trees, /R:1 retries 1 time, /W:1 waits 1 sec between retries
            cmds.append(f'robocopy "{src}" "{dest}" /MIR /R:1 /W:1')
            
        return "\n".join(cmds)

    def mark_backup_complete(self, file_ids: List[str], destination: str):
        """Called effectively when user confirms they ran the backup command."""
        now = datetime.datetime.now().isoformat()
        for fid in file_ids:
            self.registry.update_backup_status(fid, 'backed_up', now, destination)
