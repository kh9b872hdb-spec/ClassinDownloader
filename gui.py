import io
import os
import re
import sys
import threading
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, scrolledtext, ttk


def resource_path(relative_path):
  """获取打包后或源码目录下的资源路径"""
  base = getattr(sys, "_MEIPASS", os.path.abspath("."))
  return os.path.join(base, relative_path)


def app_dir():
  """获取 exe 所在目录（或项目根目录），用于读写 config 和 data"""
  if getattr(sys, "frozen", False):
    return os.path.dirname(sys.executable)
  return os.path.abspath(".")


class TextRedirector(io.TextIOBase):

  def __init__(self, callback):
    self.callback = callback

  def write(self, s):
    if s:
      self.callback(s)
    return len(s)

  def flush(self):
    pass


class ClassinDownloaderGUI:

  def __init__(self, root):
    self.root = root
    self.root.title("ClassIn 课程视频批量下载器（独立版）")
    self.root.geometry("720x600")
    self.root.resizable(False, False)

    self.work_dir = app_dir()
    os.chdir(self.work_dir)
    if self.work_dir not in sys.path:
      sys.path.insert(0, self.work_dir)

    self.config_path = os.path.join(self.work_dir, "config", "config.py")
    self.running = False

    self._build_ui()
    self._ensure_config_exists()
    self._load_config()

  def _build_ui(self):
    frame_auth = ttk.LabelFrame(self.root, text="ClassIn 账号配置", padding=10)
    frame_auth.pack(fill="x", padx=15, pady=8)

    ttk.Label(frame_auth, text="账号:").grid(row=0, column=0, sticky="w", padx=5)
    self.user_entry = ttk.Entry(frame_auth, width=22)
    self.user_entry.grid(row=0, column=1, padx=5)

    ttk.Label(frame_auth, text="密码:").grid(row=0, column=2, sticky="w", padx=10)
    self.pwd_entry = ttk.Entry(frame_auth, width=22, show="*")
    self.pwd_entry.grid(row=0, column=3, padx=5)

    self.show_pwd_var = tk.BooleanVar(value=False)
    ttk.Checkbutton(
        frame_auth,
        text="显示",
        variable=self.show_pwd_var,
        command=self._toggle_pwd,
    ).grid(row=0, column=4, padx=5)

    ttk.Button(
        frame_auth, text="保存账号配置", command=self._save_config
    ).grid(row=0, column=5, padx=8)

    frame_mode = ttk.LabelFrame(self.root, text="下载模式", padding=10)
    frame_mode.pack(fill="x", padx=15, pady=5)

    self.mode_var = tk.StringVar(value="range")
    for col, (text, val) in enumerate([
        ("单日课程", "date"),
        ("多日范围", "range"),
        ("断点续传 (--resume)", "resume"),
        ("查看状态 (--status)", "status"),
    ]):
      ttk.Radiobutton(
          frame_mode,
          text=text,
          variable=self.mode_var,
          value=val,
          command=self._toggle_inputs,
      ).grid(row=0, column=col, padx=10)

    frame_date = ttk.LabelFrame(
        self.root, text="日期设置 (格式: YYYY-MM-DD)", padding=10
    )
    frame_date.pack(fill="x", padx=15, pady=5)

    today = datetime.now().strftime("%Y-%m-%d")
    ttk.Label(frame_date, text="开始 / 单日日期:").grid(
        row=0, column=0, sticky="w", padx=5
    )
    self.start_entry = ttk.Entry(frame_date, width=18)
    self.start_entry.insert(0, today)
    self.start_entry.grid(row=0, column=1, padx=5)

    ttk.Label(frame_date, text="结束日期:").grid(
        row=0, column=2, sticky="w", padx=15
    )
    self.end_entry = ttk.Entry(frame_date, width=18)
    self.end_entry.insert(0, today)
    self.end_entry.grid(row=0, column=3, padx=5)

    frame_btn = ttk.Frame(self.root, padding=5)
    frame_btn.pack(fill="x", padx=15, pady=5)

    self.start_btn = ttk.Button(
        frame_btn, text="开始执行", command=self.start_task
    )
    self.start_btn.pack(side="left", padx=5)

    ttk.Button(
        frame_btn, text="打开配置文件夹", command=self.open_config_dir
    ).pack(side="right", padx=5)
    ttk.Button(frame_btn, text="打开下载目录", command=self.open_video_dir).pack(
        side="right", padx=5
    )

    frame_log = ttk.LabelFrame(self.root, text="运行日志", padding=10)
    frame_log.pack(fill="both", expand=True, padx=15, pady=8)

    self.log_text = scrolledtext.ScrolledText(
        frame_log, wrap=tk.WORD, font=("Consolas", 9), state="disabled"
    )
    self.log_text.pack(fill="both", expand=True)

  def _toggle_pwd(self):
    self.pwd_entry.config(show="" if self.show_pwd_var.get() else "*")

  def _ensure_config_exists(self):
    os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
    if not os.path.exists(self.config_path):
      with open(self.config_path, "w", encoding="utf-8") as f:
        f.write('CLASSIN_USERNAME = ""\nCLASSIN_PASSWORD = ""\n')
      self.log(">>> 已自动创建空白 config/config.py")

  def _load_config(self):
    try:
      with open(self.config_path, "r", encoding="utf-8") as f:
        content = f.read()
      u = re.search(r'CLASSIN_USERNAME\s*=\s*["\'](.*?)["\']', content)
      p = re.search(r'CLASSIN_PASSWORD\s*=\s*["\'](.*?)["\']', content)
      if u:
        self.user_entry.delete(0, tk.END)
        self.user_entry.insert(0, u.group(1))
      if p:
        self.pwd_entry.delete(0, tk.END)
        self.pwd_entry.insert(0, p.group(1))
    except Exception as e:
      self.log(f">>> 读取配置失败: {e}")

  def _save_config(self):
    username = self.user_entry.get().strip()
    password = self.pwd_entry.get().strip()
    if not username or not password:
      messagebox.showwarning("提示", "账号和密码不能为空！")
      return
    try:
      with open(self.config_path, "r", encoding="utf-8") as f:
        content = f.read()
      if "CLASSIN_USERNAME" in content:
        content = re.sub(
            r'CLASSIN_USERNAME\s*=\s*["\'].*?["\']',
            f'CLASSIN_USERNAME = "{username}"',
            content,
        )
      else:
        content += f'\nCLASSIN_USERNAME = "{username}"\n'

      if "CLASSIN_PASSWORD" in content:
        content = re.sub(
            r'CLASSIN_PASSWORD\s*=\s*["\'].*?["\']',
            f'CLASSIN_PASSWORD = "{password}"',
            content,
        )
      else:
        content += f'CLASSIN_PASSWORD = "{password}"\n'

      with open(self.config_path, "w", encoding="utf-8") as f:
        f.write(content)
      messagebox.showinfo("成功", "账号配置已保存！")
    except Exception as e:
      messagebox.showerror("错误", f"保存失败: {e}")

  def _toggle_inputs(self):
    mode = self.mode_var.get()
    if mode == "date":
      self.start_entry.config(state="normal")
      self.end_entry.config(state="disabled")
    elif mode == "range":
      self.start_entry.config(state="normal")
      self.end_entry.config(state="normal")
    else:
      self.start_entry.config(state="disabled")
      self.end_entry.config(state="disabled")

  def append_log(self, text):
    def _do():
      self.log_text.config(state="normal")
      self.log_text.insert(tk.END, text)
      self.log_text.see(tk.END)
      self.log_text.config(state="disabled")

    self.root.after(0, _do)

  def log(self, message):
    self.append_log(message + "\n")

  def open_config_dir(self):
    path = os.path.join(self.work_dir, "config")
    os.makedirs(path, exist_ok=True)
    os.startfile(path)

  def open_video_dir(self):
    path = os.path.join(self.work_dir, "data", "videos")
    os.makedirs(path, exist_ok=True)
    os.startfile(path)

  def start_task(self):
    if self.running:
      return

    args = ["main.py"]
    mode = self.mode_var.get()
    if mode == "date":
      d = self.start_entry.get().strip()
      if not d:
        messagebox.showwarning("提示", "请输入日期")
        return
      args.extend(["--date", d])
    elif mode == "range":
      s = self.start_entry.get().strip()
      e = self.end_entry.get().strip()
      if not s or not e:
        messagebox.showwarning("提示", "请输入开始和结束日期")
        return
      args.extend(["--start", s, "--end", e])
    elif mode == "resume":
      args.append("--resume")
    elif mode == "status":
      args.append("--status")

    self.running = True
    self.start_btn.config(state="disabled")
    self.log(f">>> 内置执行参数: {' '.join(args)}")

    threading.Thread(
        target=self._run_builtin_main, args=(args,), daemon=True
    ).start()

  def _run_builtin_main(self, args):
    old_argv = sys.argv
    old_stdout = sys.stdout
    old_stderr = sys.stderr
    redirector = TextRedirector(self.append_log)

    try:
      sys.argv = args
      sys.stdout = redirector
      sys.stderr = redirector

      import main as downloader_main

      if hasattr(downloader_main, "main"):
        downloader_main.main()
      else:
        raise RuntimeError(
            "main.py 中未找到 main() 函数，请确认仓库入口结构。"
        )
      self.log(">>> 任务执行完成。")
    except SystemExit as e:
      self.log(f">>> 任务退出 (code: {e.code})")
    except Exception as e:
      import traceback

      self.log(">>> 运行出错:\n" + traceback.format_exc())
    finally:
      sys.argv = old_argv
      sys.stdout = old_stdout
      sys.stderr = old_stderr
      self.root.after(0, self._finish_task)

  def _finish_task(self):
    self.running = False
    self.start_btn.config(state="normal")


if __name__ == "__main__":
  root = tk.Tk()
  app = ClassinDownloaderGUI(root)
  root.mainloop()
