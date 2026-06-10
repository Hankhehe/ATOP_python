import os
import paramiko
from datetime import datetime
from .parser import get_atop_data_dir

def fetch_atop_log(ip, port, username, password, date_str):
    """
    Connect to a remote Debian server via SSH, run atop to export JSON,
    and save the output locally as a JSON file.
    
    date_str format: YYYY-MM-DD (e.g. 2026-06-08)
    """
    # Convert date to atop YYYYMMDD format
    try:
        dt = datetime.strptime(date_str, '%Y-%m-%d')
        date_yyyymmdd = dt.strftime('%Y%m%d')
    except ValueError as e:
        raise Exception(f"Invalid date format: {date_str}. Must be YYYY-MM-DD.")
        
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    
    try:
        # Connect to server
        ssh.connect(ip, port=int(port), username=username, password=password, timeout=10)
        
        # 1. Check if atop is installed
        stdin, stdout, stderr = ssh.exec_command("which atop")
        if not stdout.read().strip():
            raise Exception("atop command is not installed on the remote server. Please run 'sudo apt install atop'.")
            
        # 2. Check if specific atop log exists
        atop_path = f"/var/log/atop/atop_{date_yyyymmdd}"
        ssh_cmd_check = f"test -f {atop_path} && echo 'exists' || echo 'missing'"
        stdin, stdout, stderr = ssh.exec_command(ssh_cmd_check)
        exists_res = stdout.read().decode('utf-8').strip()
        
        if exists_res == 'missing':
            # List available atop logs
            stdin, stdout, stderr = ssh.exec_command("ls -1 /var/log/atop/atop_* 2>/dev/null")
            available_files = stdout.read().decode('utf-8').strip().split('\n')
            available_dates = []
            for f in available_files:
                if 'atop_' in f:
                    parts = f.split('_')
                    if parts:
                        available_dates.append(parts[-1])
            
            dates_msg = ", ".join(sorted(available_dates)) if available_dates else "None"
            raise Exception(f"Remote atop log for date {date_str} was not found. Available dates on server: {dates_msg}")
            
        # 3. Run atop to convert logs to JSON
        # Older versions of atop might not support -J (introduced in 2.7.0).
        # We can check if -J is supported by running a quick version test or help check.
        stdin, stdout, stderr = ssh.exec_command("atop -h 2>&1")
        help_text = stdout.read().decode('utf-8') + stderr.read().decode('utf-8')
        
        if "-J" not in help_text:
            raise Exception("The installed version of atop on the remote server is too old and does not support JSON output (-J flag). Please upgrade to atop version 2.7.0 or newer.")
            
        # 4. Stream output and write to local file
        local_filename = f"atop_data_{ip}_{date_yyyymmdd}.json"
        data_dir = get_atop_data_dir()
        os.makedirs(data_dir, exist_ok=True)
        local_path = os.path.join(data_dir, local_filename)
        
        # Execute atop log parse in JSON format
        atop_cmd = f"atop -r {atop_path} -J ALL"
        stdin, stdout, stderr = ssh.exec_command(atop_cmd)
        
        # Write to file
        with open(local_path, 'w', encoding='utf-8') as f_local:
            # Note: stdout is iterable by line
            line_count = 0
            for line in stdout:
                f_local.write(line)
                line_count += 1
                
        # Read stderr after stdout is exhausted to prevent pipe deadlock
        err_msg = stderr.read().decode('utf-8').strip()
        if err_msg and ("Permission denied" in err_msg or "permission denied" in err_msg):
            raise Exception(f"Permission denied on remote server while reading {atop_path}. Please add the SSH user to the 'atop' group, or make the log file readable.")
            
        # If no lines were written, check if there was a delayed stderr
        if line_count == 0:
            if err_msg:
                raise Exception(f"Failed to retrieve atop data: {err_msg}")
            raise Exception(f"Failed to retrieve atop data: File is empty or failed to convert.")
            
        return {
            'local_filename': local_filename,
            'local_path': local_path,
            'line_count': line_count
        }
        
    finally:
        ssh.close()
