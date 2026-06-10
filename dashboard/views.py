from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.http import Http404
import json
import os
from datetime import datetime

from .parser import list_atop_files, parse_atop_file
from .models import DebianServer
from .ssh_fetcher import fetch_atop_log

def dashboard_view(request):
    """
    Main view to display the system performance dashboard, servers list, and files list.
    """
    files = list_atop_files()
    servers = DebianServer.objects.all()
    
    # Selected file from GET param
    selected_filename = request.GET.get('file')
    selected_file = None
    
    if selected_filename:
        # Find file in the list for safety
        for f in files:
            if f['filename'] == selected_filename:
                selected_file = f
                break
    elif files:
        selected_file = files[0]
        selected_filename = selected_file['filename']
        
    parsed_data = None
    kpi_summary = {}
    
    if selected_file:
        parsed_data = parse_atop_file(selected_file['file_path'])
        if parsed_data:
            ts = parsed_data['timeseries']
            # Calculate summary KPIs for quick stats display
            cpu_usage = ts.get('cpu_usage_pct', [])
            mem_usage = ts.get('mem_usage_pct', [])
            mem_used_gb = ts.get('mem_used_gb', [])
            mem_total_gb = ts.get('mem_total_gb', [])
            disk_read = ts.get('disk_read_kb_s', [])
            disk_write = ts.get('disk_write_kb_s', [])
            net_rx = ts.get('net_rx_kb_s', [])
            net_tx = ts.get('net_tx_kb_s', [])
            swap_used_gb = ts.get('swap_used_gb', [])
            swap_total_gb = ts.get('swap_total_gb', [])
            
            kpi_summary = {
                'avg_cpu': round(sum(cpu_usage) / len(cpu_usage), 2) if cpu_usage else 0.0,
                'max_cpu': max(cpu_usage) if cpu_usage else 0.0,
                'avg_mem': round(sum(mem_usage) / len(mem_usage), 2) if mem_usage else 0.0,
                'max_mem_gb': max(mem_used_gb) if mem_used_gb else 0.0,
                'total_mem_gb': mem_total_gb[0] if mem_total_gb else 0.0,
                'max_swap_used_gb': max(swap_used_gb) if swap_used_gb else 0.0,
                'total_swap_gb': swap_total_gb[0] if swap_total_gb else 0.0,
                'avg_disk_read': round(sum(disk_read) / len(disk_read), 2) if disk_read else 0.0,
                'avg_disk_write': round(sum(disk_write) / len(disk_write), 2) if disk_write else 0.0,
                'avg_net_rx': round(sum(net_rx) / len(net_rx), 2) if net_rx else 0.0,
                'avg_net_tx': round(sum(net_tx) / len(net_tx), 2) if net_tx else 0.0,
            }
            
    # Serialize to JSON for passing directly to Chart.js in template
    chart_data_json = '{}'
    snapshots_json = '[]'
    if parsed_data:
        chart_data_json = json.dumps(parsed_data['timeseries'])
        snapshots_json = json.dumps(parsed_data['snapshots'])
        
    context = {
        'files': files,
        'servers': servers,
        'selected_file': selected_file,
        'kpi_summary': kpi_summary,
        'chart_data_json': chart_data_json,
        'snapshots_json': snapshots_json,
        'today': datetime.now().strftime('%Y-%m-%d')
    }
    return render(request, 'dashboard/dashboard.html', context)


@require_POST
def add_server(request):
    """
    POST route to register one or more Debian servers to the list.
    Handles lists of parameters: ip[], port[], username[], password[], alias[].
    """
    ips = request.POST.getlist('ip')
    ports = request.POST.getlist('port')
    usernames = request.POST.getlist('username')
    passwords = request.POST.getlist('password')
    aliases = request.POST.getlist('alias')
    
    if not ips:
        messages.error(request, "未提供任何設備資料！")
        return redirect('dashboard:index')
        
    success_count = 0
    skipped_count = 0
    error_count = 0
    
    for i in range(len(ips)):
        ip = ips[i].strip()
        username = usernames[i].strip() if i < len(usernames) else ''
        port = ports[i].strip() if i < len(ports) else '22'
        password = passwords[i].strip() if i < len(passwords) else ''
        alias = aliases[i].strip() if i < len(aliases) else ''
        
        if not ip:
            continue
            
        if not username or not password:
            error_count += 1
            continue
            
        try:
            # Check if server IP already exists
            if DebianServer.objects.filter(ip=ip).exists():
                skipped_count += 1
            else:
                DebianServer.objects.create(
                    ip=ip,
                    port=int(port) if port else 22,
                    username=username,
                    password=password,
                    alias=alias
                )
                success_count += 1
        except Exception as e:
            error_count += 1
            
    if success_count > 0:
        messages.success(request, f"成功新增 {success_count} 台設備！")
    if skipped_count > 0:
        messages.warning(request, f"{skipped_count} 台已存在之設備（IP 重複）已被忽略。")
    if error_count > 0:
        messages.error(request, f"{error_count} 筆資料因欄位不全或錯誤而新增失敗。")
        
    return redirect('dashboard:index')


@require_POST
def delete_server(request, server_id):
    """
    POST route to delete a Debian server from database list.
    """
    server = get_object_or_404(DebianServer, id=server_id)
    alias = server.alias or server.ip
    try:
        server.delete()
        messages.success(request, f"伺服器 {alias} 已成功從清單移除！")
    except Exception as e:
        messages.error(request, f"移除伺服器時發生錯誤: {str(e)}")
    return redirect('dashboard:index')


@require_POST
def fetch_server_log(request):
    """
    POST route to trigger SSH connection and fetch atop logs.
    """
    server_id = request.POST.get('server_id')
    date_str = request.POST.get('date') # Format YYYY-MM-DD
    
    if not server_id or not date_str:
        messages.error(request, "請提供伺服器與日期！")
        return redirect('dashboard:index')
        
    server = get_object_or_404(DebianServer, id=server_id)
    
    try:
        messages.info(request, f"正在連線至 {server.alias or server.ip} 抓取 {date_str} 的 atop 日誌，請稍候...")
        result = fetch_atop_log(
            ip=server.ip,
            port=server.port,
            username=server.username,
            password=server.password,
            date_str=date_str
        )
        
        messages.success(request, f"成功抓取日誌！讀取了 {result['line_count']} 個快照。")
        # Redirect to show the new log file
        return redirect(f"/?file={result['local_filename']}")
        
    except Exception as e:
        messages.error(request, f"連線與抓取失敗: {str(e)}")
        return redirect('dashboard:index')


@require_POST
def delete_log(request):
    """
    POST route to securely delete a local JSON log file.
    """
    filename = request.POST.get('filename', '').strip()
    
    if not filename:
        messages.error(request, "未指定檔案名稱！")
        return redirect('dashboard:index')
        
    # Prevent directory traversal attacks
    if '..' in filename or '/' in filename or '\\' in filename:
        messages.error(request, "不合法的檔案名稱安全檢測失敗！")
        return redirect('dashboard:index')
        
    # Ensure it's a JSON log
    if not filename.endswith('.json'):
        messages.error(request, "不支援刪除非 JSON 格式檔案！")
        return redirect('dashboard:index')
        
    from .parser import get_atop_data_dir
    data_dir = get_atop_data_dir()
    file_path = os.path.join(data_dir, filename)
    
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
            messages.success(request, f"已成功刪除日誌檔案 {filename}！")
        except Exception as e:
            messages.error(request, f"刪除日誌檔案時發生錯誤: {str(e)}")
    else:
        messages.error(request, f"找不到指定的日誌檔案 {filename}。")
        
    return redirect('dashboard:index')


@require_POST
def edit_server(request):
    """
    POST route to edit Debian server configurations in database.
    """
    server_id = request.POST.get('server_id')
    server = get_object_or_404(DebianServer, id=server_id)
    
    ip = request.POST.get('ip', '').strip()
    port = request.POST.get('port', '22').strip()
    username = request.POST.get('username', '').strip()
    password = request.POST.get('password', '').strip()
    alias = request.POST.get('alias', '').strip()
    
    if not ip or not username or not password:
        messages.error(request, "請填寫必要欄位（IP、SSH 帳號、密碼）！")
        return redirect('dashboard:index')
        
    try:
        # Check if IP already registered to another server
        if DebianServer.objects.filter(ip=ip).exclude(id=server_id).exists():
            messages.error(request, f"修改失敗：IP {ip} 已被其他設備使用！")
        else:
            server.ip = ip
            server.port = int(port) if port else 22
            server.username = username
            server.password = password
            server.alias = alias
            server.save()
            messages.success(request, f"設備 {alias or ip} 設定已成功更新！")
    except Exception as e:
        messages.error(request, f"修改設備設定時發生錯誤: {str(e)}")
        
    return redirect('dashboard:index')
