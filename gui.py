"""Small Windows-friendly launcher for the AVMATRIX tally web server."""
import json
import os
import queue
import socket
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, scrolledtext, ttk
from urllib.request import urlopen
import webbrowser

from gui_settings import validate

ROOT = Path(__file__).resolve().parent
CONFIG_DIR = Path(os.environ.get('APPDATA') or (Path.home() / '.config')) / 'TSTallyLAN'
CONFIG_FILE = CONFIG_DIR / 'settings.json'
LABELS = {'program': ('В ЭФИРЕ', '#bb1623'), 'preview': ('PREVIEW', '#168344'),
          'idle': ('НЕ ВЫБРАНА', '#353b42'), 'offline': ('НЕТ СВЯЗИ', '#666e78')}


def route_address(ip):
    # UDP connect chooses an interface; no packet is transmitted.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect((ip, 19523))
            return sock.getsockname()[0]
    except OSError:
        return None


def load_settings():
    try:
        with CONFIG_FILE.open(encoding='utf-8') as f:
            data = json.load(f)
        return validate(str(data['mixer_ip']), str(data['http_port']), str(data.get('local_ip', '')))
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
        return '192.168.1.215', 8080, ''


def save_settings(ip, port, local_ip):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps({'mixer_ip': ip, 'http_port': port, 'local_ip': local_ip}, ensure_ascii=False, indent=2), encoding='utf-8')


class App:
    def __init__(self, root):
        self.root = root
        self.root.title('TSTallyLAN — сервер')
        self.root.minsize(570, 530)
        self.process = None
        self.generation = 0
        self.running_port = None
        self.events = queue.Queue()
        ip, port, local = load_settings()
        self.mixer = tk.StringVar(value=ip)
        self.port = tk.StringVar(value=str(port))
        self.local_ip = tk.StringVar(value=local)
        self.server_status = tk.StringVar(value='Сервер остановлен')
        self.mixer_status = tk.StringVar(value='Микшер: нет данных')
        self.link = tk.StringVar(value='Адрес для телефонов появится после запуска')
        self.build()
        root.protocol('WM_DELETE_WINDOW', self.close)
        root.after(200, self.handle_events)
        root.after(1000, self.poll)

    def build(self):
        frame = ttk.Frame(self.root, padding=14)
        frame.pack(fill='both', expand=True)
        frame.columnconfigure(1, weight=1)
        ttk.Label(frame, text='TSTallyLAN', font=('Segoe UI', 18, 'bold')).grid(row=0, column=0, columnspan=3, sticky='w', pady=(0, 10))
        ttk.Label(frame, text='IP микшера').grid(row=1, column=0, sticky='w', pady=3)
        ttk.Entry(frame, textvariable=self.mixer).grid(row=1, column=1, sticky='ew', pady=3)
        ttk.Label(frame, text='Веб-порт').grid(row=2, column=0, sticky='w', pady=3)
        ttk.Entry(frame, textvariable=self.port).grid(row=2, column=1, sticky='ew', pady=3)
        ttk.Label(frame, text='IP интерфейса ПК (необязательно)').grid(row=3, column=0, sticky='w', pady=3, padx=(0, 10))
        ttk.Entry(frame, textvariable=self.local_ip).grid(row=3, column=1, sticky='ew', pady=3)
        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, columnspan=3, sticky='w', pady=10)
        self.start_button = ttk.Button(buttons, text='Запустить', command=self.start)
        self.start_button.pack(side='left', padx=(0, 6))
        self.stop_button = ttk.Button(buttons, text='Остановить', command=self.stop, state='disabled')
        self.stop_button.pack(side='left', padx=(0, 6))
        ttk.Button(buttons, text='Открыть в браузере', command=self.open_browser).pack(side='left')
        ttk.Label(frame, textvariable=self.server_status).grid(row=5, column=0, columnspan=3, sticky='w')
        ttk.Label(frame, textvariable=self.mixer_status).grid(row=6, column=0, columnspan=3, sticky='w', pady=2)
        ttk.Label(frame, textvariable=self.link, wraplength=530).grid(row=7, column=0, columnspan=3, sticky='w', pady=(0, 8))
        self.cameras = []
        cameras = ttk.Frame(frame)
        cameras.grid(row=8, column=0, columnspan=3, sticky='ew', pady=5)
        for i in range(4):
            cameras.columnconfigure(i, weight=1)
            label = tk.Label(cameras, text=f'CAM {i+1}\nНЕТ СВЯЗИ', fg='white', bg=LABELS['offline'][1], padx=5, pady=10)
            label.grid(row=0, column=i, sticky='ew', padx=2)
            self.cameras.append(label)
        ttk.Label(frame, text='Журнал').grid(row=9, column=0, columnspan=3, sticky='w', pady=(8, 0))
        self.log = scrolledtext.ScrolledText(frame, height=6, state='disabled', wrap='word')
        self.log.grid(row=10, column=0, columnspan=3, sticky='nsew')
        frame.rowconfigure(10, weight=1)
        ttk.Label(frame, text='Настройки применяются после остановки и повторного запуска.', wraplength=530).grid(row=11, column=0, columnspan=3, sticky='w', pady=(8, 0))

    def write_log(self, text):
        self.log.config(state='normal')
        self.log.insert('end', text.rstrip() + '\n')
        if int(self.log.index('end-1c').split('.')[0]) > 500:
            self.log.delete('1.0', '101.0')
        self.log.see('end')
        self.log.config(state='disabled')

    def start(self):
        if self.process is not None:
            return
        try:
            ip, port, local = validate(self.mixer.get(), self.port.get(), self.local_ip.get())
        except ValueError as exc:
            messagebox.showerror('Неверные настройки', str(exc))
            return
        try:
            save_settings(ip, port, local)
        except OSError as exc:
            messagebox.showwarning('Настройки не сохранены', str(exc))
        if getattr(sys, 'frozen', False):
            args = [sys.executable, '--server', '--mixer-ip', ip, '--http-port', str(port)]
        else:
            args = [sys.executable, '-u', str(ROOT / 'server.py'), '--mixer-ip', ip, '--http-port', str(port)]
        if local:
            args += ['--local-ip', local]
        env = os.environ.copy()
        env['PYTHONIOENCODING'] = 'utf-8'
        try:
            proc = subprocess.Popen(args, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, encoding='utf-8', errors='replace', env=env,
                                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except OSError as exc:
            messagebox.showerror('Не удалось запустить сервер', str(exc))
            return
        self.process = proc
        self.generation += 1
        generation = self.generation
        self.running_port = port
        address = local or route_address(ip)
        self.link.set(f'Телефоны: http://{address}:{port}/cam1 (или cam2–cam4)' if address else 'Не удалось определить адрес ПК. Узнайте IPv4 командой ipconfig.')
        self.server_status.set('Сервер запускается…')
        self.start_button.config(state='disabled')
        self.stop_button.config(state='normal')
        def read_output():
            for line in proc.stdout:
                self.events.put((generation, 'log', line))
            code = proc.wait()
            self.events.put((generation, 'exit', code))
        threading.Thread(target=read_output, daemon=True).start()

    def stop(self):
        proc = self.process
        self.process = None
        self.generation += 1
        self.running_port = None
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        self.start_button.config(state='normal')
        self.stop_button.config(state='disabled')
        self.server_status.set('Сервер остановлен')
        self.link.set('Адрес для телефонов появится после запуска')
        self.show_states(['offline'] * 4)

    def open_browser(self):
        if self.running_port is not None and self.process and self.process.poll() is None:
            webbrowser.open(f'http://127.0.0.1:{self.running_port}/')
        else:
            messagebox.showinfo('Сервер остановлен', 'Сначала запустите сервер.')

    def show_states(self, states):
        for i, status in enumerate(states):
            text, color = LABELS.get(status, LABELS['offline'])
            self.cameras[i].config(text=f'CAM {i+1}\n{text}', bg=color)
        self.mixer_status.set('Микшер: получены Program и Preview' if all(s in ('program', 'preview', 'idle') for s in states) else 'Микшер: нет данных или связь потеряна')

    def poll(self):
        proc, port, generation = self.process, self.running_port, self.generation
        if proc and proc.poll() is None and port:
            def fetch():
                states = []
                try:
                    for i in range(1, 5):
                        with urlopen(f'http://127.0.0.1:{port}/api/cam{i}', timeout=0.7) as response:
                            states.append(json.load(response)['status'])
                except (OSError, ValueError, KeyError):
                    states = ['offline'] * 4
                self.events.put((generation, 'states', states))
            threading.Thread(target=fetch, daemon=True).start()
        self.root.after(1000, self.poll)

    def handle_events(self):
        while True:
            try:
                generation, kind, data = self.events.get_nowait()
            except queue.Empty:
                break
            if generation != self.generation:
                continue
            if kind == 'log':
                self.write_log(data)
                if data.startswith('Open http://'):
                    self.server_status.set('Веб-сервер запущен')
            elif kind == 'states':
                self.show_states(data)
            elif kind == 'exit':
                self.write_log(f'Сервер завершился (код {data}).')
                self.stop()
                self.server_status.set(f'Ошибка: сервер завершился (код {data}). См. журнал.')
        self.root.after(200, self.handle_events)

    def close(self):
        self.stop()
        self.root.destroy()


def restore_child_output():
    """Windowed PyInstaller apps set sys.stdout/stderr to None.

    The launcher redirects the server child's Windows stdout handle to a pipe;
    wrap that handle so the server's print calls and tracebacks reach the GUI.
    """
    if sys.stdout is not None:
        return
    if sys.platform == 'win32':
        import ctypes
        import msvcrt
        get_handle = ctypes.windll.kernel32.GetStdHandle
        get_handle.argtypes = [ctypes.c_ulong]
        get_handle.restype = ctypes.c_void_p
        handle = get_handle(-11 & 0xffffffff)  # STD_OUTPUT_HANDLE
        if handle and handle != ctypes.c_void_p(-1).value:
            try:
                fd = msvcrt.open_osfhandle(handle, os.O_WRONLY | os.O_BINARY)
                sys.stdout = os.fdopen(fd, 'w', encoding='utf-8', errors='replace', buffering=1)
            except OSError:
                pass
    if sys.stdout is None:
        sys.stdout = open(os.devnull, 'w', encoding='utf-8')
    sys.stderr = sys.stdout


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--server':
        # In a frozen build the same executable also runs the web server.
        del sys.argv[1]
        restore_child_output()
        import server
        server.main()
    else:
        main()
