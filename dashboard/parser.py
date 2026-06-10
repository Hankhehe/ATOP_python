import os
import re
import json
from datetime import datetime

import sys

if getattr(sys, 'frozen', False):
    ATOP_DATA_DIR = os.path.join(os.path.dirname(sys.executable), 'ATOPData')
else:
    ATOP_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'ATOPData')

def get_atop_data_dir():
    return ATOP_DATA_DIR

def list_atop_files():
    """
    List all JSON files in the ATOPData directory and extract device & date info.
    """
    files = []
    if not os.path.exists(ATOP_DATA_DIR):
        return files
    
    # Pattern: atop_data_<device_ip_or_host>_<date_yyyymmdd>.json
    pattern = re.compile(r'atop_data_([a-zA-Z0-9\.\-_]+)_(\d{8})\.json')
    
    for filename in os.listdir(ATOP_DATA_DIR):
        if filename.endswith('.json'):
            file_path = os.path.join(ATOP_DATA_DIR, filename)
            match = pattern.match(filename)
            
            if match:
                device = match.group(1)
                date_str = match.group(2)
                try:
                    date_obj = datetime.strptime(date_str, '%Y%m%d')
                    formatted_date = date_obj.strftime('%Y-%m-%d')
                except ValueError:
                    formatted_date = date_str
            else:
                # Fallback if filename format is slightly different
                device = filename.replace('.json', '').replace('atop_data_', '')
                formatted_date = datetime.fromtimestamp(os.path.getmtime(file_path)).strftime('%Y-%m-%d')
            
            files.append({
                'filename': filename,
                'file_path': file_path,
                'device': device,
                'date': formatted_date,
                'size_mb': round(os.path.getsize(file_path) / (1024 * 1024), 2)
            })
            
    # Sort files by date descending, then device
    files.sort(key=lambda x: (x['date'], x['device']), reverse=True)
    return files

def parse_atop_file(file_path):
    """
    Parse a newline-delimited JSON atop file and extract timeseries and process metrics.
    """
    if not os.path.exists(file_path):
        return None
        
    timeseries = {
        'timestamps': [],
        'labels': [],
        'cpu_usage_pct': [],
        'cpu_user_pct': [],
        'cpu_sys_pct': [],
        'cpu_idle_pct': [],
        'cpu_wait_pct': [],
        'load_1': [],
        'load_5': [],
        'load_15': [],
        'mem_usage_pct': [],
        'mem_total_gb': [],
        'mem_used_gb': [],
        'mem_free_gb': [],
        'mem_cache_gb': [],
        'mem_buffer_gb': [],
        'swap_total_gb': [],
        'swap_used_gb': [],
        'swap_free_gb': [],
        'swap_usage_pct': [],
        'disk_read_kb_s': [],
        'disk_write_kb_s': [],
        'net_rx_kb_s': [],
        'net_tx_kb_s': []
    }
    
    snapshots = []
    
    with open(file_path, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
                
            elapsed = data.get('elapsed', 10)
            if elapsed <= 0:
                elapsed = 10
                
            ts = data.get('timestamp')
            if not ts:
                continue
                
            dt = datetime.fromtimestamp(ts)
            time_label = dt.strftime('%H:%M:%S')
            
            timeseries['timestamps'].append(ts)
            timeseries['labels'].append(time_label)
            
            # --- CPU parsing ---
            cpu_data = data.get('CPU', {})
            hertz = cpu_data.get('hertz', 100)
            nrcpu = cpu_data.get('nrcpu', 1)
            
            stime = cpu_data.get('stime', 0)
            utime = cpu_data.get('utime', 0)
            ntime = cpu_data.get('ntime', 0)
            itime = cpu_data.get('itime', 0)
            wtime = cpu_data.get('wtime', 0)
            
            total_cpu_ticks = stime + utime + ntime + itime + wtime
            if total_cpu_ticks > 0:
                # CPU utilization percent relative to 100% of all CPUs combined
                cpu_active_pct = ((stime + utime + ntime) / total_cpu_ticks) * 100
                cpu_user_val = ((utime + ntime) / total_cpu_ticks) * 100
                cpu_sys_val = (stime / total_cpu_ticks) * 100
                cpu_idle_val = (itime / total_cpu_ticks) * 100
                cpu_wait_val = (wtime / total_cpu_ticks) * 100
            else:
                cpu_active_pct = cpu_user_val = cpu_sys_val = cpu_idle_val = cpu_wait_val = 0.0
                
            timeseries['cpu_usage_pct'].append(round(cpu_active_pct, 2))
            timeseries['cpu_user_pct'].append(round(cpu_user_val, 2))
            timeseries['cpu_sys_pct'].append(round(cpu_sys_val, 2))
            timeseries['cpu_idle_pct'].append(round(cpu_idle_val, 2))
            timeseries['cpu_wait_pct'].append(round(cpu_wait_val, 2))
            
            # --- Load Average ---
            cpl_data = data.get('CPL', {})
            timeseries['load_1'].append(cpl_data.get('lavg1', 0.0))
            timeseries['load_5'].append(cpl_data.get('lavg5', 0.0))
            timeseries['load_15'].append(cpl_data.get('lavg15', 0.0))
            
            # --- Memory & Swap parsing ---
            mem_data = data.get('MEM', {})
            physmem = mem_data.get('physmem', 0)
            freemem = mem_data.get('freemem', 0)
            cachemem = mem_data.get('cachemem', 0)
            buffermem = mem_data.get('buffermem', 0)
            slabmem = mem_data.get('slabmem', 0)
            
            used_mem = physmem - freemem - cachemem - buffermem
            if physmem > 0:
                mem_usage_pct = (used_mem / physmem) * 100
            else:
                mem_usage_pct = 0.0
                
            to_gb = 1024 * 1024 * 1024
            timeseries['mem_usage_pct'].append(round(mem_usage_pct, 2))
            timeseries['mem_total_gb'].append(round(physmem / to_gb, 2))
            timeseries['mem_used_gb'].append(round(used_mem / to_gb, 2))
            timeseries['mem_free_gb'].append(round(freemem / to_gb, 2))
            timeseries['mem_cache_gb'].append(round(cachemem / to_gb, 2))
            timeseries['mem_buffer_gb'].append(round((buffermem + slabmem) / to_gb, 2))
            
            # SWAP parsing
            swp_data = data.get('SWP', {})
            totswap = swp_data.get('totswap', 0)
            freeswap = swp_data.get('freeswap', 0)
            used_swap = totswap - freeswap
            if totswap > 0:
                swap_usage_pct = (used_swap / totswap) * 100
            else:
                swap_usage_pct = 0.0
                
            timeseries['swap_total_gb'].append(round(totswap / to_gb, 2))
            timeseries['swap_used_gb'].append(round(used_swap / to_gb, 2))
            timeseries['swap_free_gb'].append(round(freeswap / to_gb, 2))
            timeseries['swap_usage_pct'].append(round(swap_usage_pct, 2))
            
            # --- Disk parsing ---
            # Sum up sectors read/written across all disks and calculate rates in KB/s
            dsk_list = data.get('DSK', [])
            total_read_sectors = 0
            total_write_sectors = 0
            
            for dsk in dsk_list:
                total_read_sectors += dsk.get('nrsect', 0)
                total_write_sectors += dsk.get('nwsect', 0)
                
            # Sector size is usually 512 bytes = 0.5 KB
            read_kb = (total_read_sectors * 512) / 1024
            write_kb = (total_write_sectors * 512) / 1024
            
            timeseries['disk_read_kb_s'].append(round(read_kb / elapsed, 2))
            timeseries['disk_write_kb_s'].append(round(write_kb / elapsed, 2))
            
            # --- Network parsing ---
            # Sum up received and sent bytes across all active interfaces (excluding loopback)
            net_list = data.get('NET', [])
            total_rx_bytes = 0
            total_tx_bytes = 0
            
            for net in net_list:
                if net.get('name') == 'lo':
                    continue
                total_rx_bytes += net.get('rbyte', 0)
                total_tx_bytes += net.get('sbyte', 0)
                
            timeseries['net_rx_kb_s'].append(round((total_rx_bytes / 1024) / elapsed, 2))
            timeseries['net_tx_kb_s'].append(round((total_tx_bytes / 1024) / elapsed, 2))
            
            # --- Processes parsing (PRG, PRC, PRM, PRD) ---
            # Join process information on pid
            processes = {}
            for prg in data.get('PRG', []):
                pid = prg.get('pid')
                if pid is None:
                    continue
                processes[pid] = {
                    'pid': pid,
                    'name': prg.get('name', '').strip('()'),
                    'cmdline': prg.get('cmdline', ''),
                    'state': prg.get('state', ''),
                    'cpu_pct': 0.0,
                    'mem_rss_mb': 0.0,
                    'mem_pct': 0.0,
                    'swap_rss_mb': 0.0,
                    'disk_kb_s': 0.0
                }
                
            for prc in data.get('PRC', []):
                pid = prc.get('pid')
                if pid in processes:
                    ut = prc.get('utime', 0)
                    st = prc.get('stime', 0)
                    # Process CPU percentage = ticks / (hertz * elapsed) * 100
                    # Divided by nrcpu to represent overall system CPU share, or keep as single-core %
                    # Let's keep it as single core percentage, which is standard
                    proc_cpu_pct = ((ut + st) / (hertz * elapsed)) * 100
                    processes[pid]['cpu_pct'] = round(proc_cpu_pct, 2)
                    
            for prm in data.get('PRM', []):
                pid = prm.get('pid')
                if pid in processes:
                    processes[pid]['mem_rss_mb'] = round(prm.get('rmem', 0) / 1024, 2) # rmem is in KB
                    processes[pid]['mem_pct'] = round(prm.get('pmem', 0.0), 2)
                    processes[pid]['swap_rss_mb'] = round(prm.get('vswap', 0) / 1024, 2) # vswap is in KB
                    
            for prd in data.get('PRD', []):
                pid = prd.get('pid')
                if pid in processes:
                    # rio (read IO), rsz (read size in KB), wsz (write size in KB)
                    # disk_kb_s = (rsz + wsz) / elapsed
                    rsz = prd.get('rsz', 0)
                    wsz = prd.get('wsz', 0)
                    processes[pid]['disk_kb_s'] = round((rsz + wsz) / elapsed, 2)
            
            # Filter processes list and sort by CPU pct desc
            proc_list = list(processes.values())
            proc_list.sort(key=lambda x: x['cpu_pct'], reverse=True)
            
            snapshots.append({
                'timestamp': ts,
                'time_label': time_label,
                'cpu_pct': round(cpu_active_pct, 2),
                'mem_pct': round(mem_usage_pct, 2),
                'swap_pct': round(swap_usage_pct, 2),
                'swap_used_gb': round(used_swap / to_gb, 2),
                'swap_total_gb': round(totswap / to_gb, 2),
                'top_processes': proc_list[:50]  # Store top 50 processes
            })
            
    return {
        'timeseries': timeseries,
        'snapshots': snapshots
    }
