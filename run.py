import os
import sys
import webbrowser
import threading
import time
from django.core.management import execute_from_command_line

def open_browser(port):
    """
    Wait for Django to initialize and start, then open the default web browser on specified port.
    """
    time.sleep(1.5)
    webbrowser.open(f'http://127.0.0.1:{port}/')

if __name__ == '__main__':
    # Set the settings module for the Django project
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'atop_dashboard_project.settings')
    
    port = 8000
    
    # 1. Parse port from CLI or prompt user
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            print(f"警告: 無效的 Port 參數 '{sys.argv[1]}'，將使用預設 Port。")
    else:
        try:
            user_input = input("請輸入要開啟的 Port 號碼 [預設 8000]: ").strip()
            if user_input:
                port = int(user_input)
        except (ValueError, KeyboardInterrupt, EOFError, Exception):
            pass
            
    # Validate port range
    if port < 1 or port > 65535:
        print("警告: Port 範圍必須在 1-65535 之間，將使用預設 8000。")
        port = 8000
        
    # 2. Automatically run database migrations to prepare the SQLite DB
    print("正在檢測並初始化資料庫...")
    try:
        execute_from_command_line([sys.argv[0], 'migrate', '--noinput'])
        print("資料庫檢測與初始化完成。")
    except Exception as e:
        print(f"資料庫初始化錯誤: {e}")
        
    # 3. Launch browser automatically in a background daemon thread
    threading.Thread(target=open_browser, args=(port,), daemon=True).start()
    
    # 4. Start Django development server on 127.0.0.1:{port}
    print("\n==================================================")
    print("ATOP 效能監控儀表板伺服器正在啟動...")
    print(f"網址: http://127.0.0.1:{port}/")
    print("請勿關閉此視窗，關閉視窗即可結束程式。")
    print("==================================================\n")
    
    try:
        # Run Django dev server without autoreload to avoid multiple processes inside exe
        execute_from_command_line([sys.argv[0], 'runserver', f'127.0.0.1:{port}', '--noreload'])
    except KeyboardInterrupt:
        print("\n伺服器正在關閉...")
    except Exception as e:
        print(f"伺服器錯誤: {e}")
        input("按任意鍵結束...")
