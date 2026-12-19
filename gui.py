import os
import re
import subprocess
import sys
import threading
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, scrolledtext, ttk


class ClassinDownloaderGUI:

  def __init__(self, root):
    self.root = root
    self.root.title("ClassIn 课程视频批量下载器")
    self.root.geometry("700x600")
    self.root.resizable(False, False)

    self.process = None
    self.config_path = os.path.join("config", "config.py")

    self._build_ui()
    self._load_config()

  def _build_ui(self):
    # 1. 账号配置区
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

    # 2. 模式选择
    frame_mode = ttk.LabelFrame(self.root, text="下载模式", padding=10)
    frame_mode.pack(fill="x", padx=15, pady=5)

    self.mode_var = tk.StringVar(value="range")
    ttk.Radiobutton(
        frame_mode,
        text="单日课程",
        variable=self.mode_var,
        value="date",
        command=self._toggle_inputs,
    ).grid(row=0, column=0, padx=10)
    ttk.Radiobutton(
        frame_mode,
        text="多日范围",
        variable=self.mode_var,
        value="range",
        command=self._toggle_inputs,
    ).grid(row=0, column=1, padx=10)
    ttk.Radiobutton(
        frame_mode,
        text="断点续传 (--resume)",
        variable=self.mode_var,
        value="resume",
        command=self._toggle_inputs,
    ).grid(row=0, column=2, padx=10)
    ttk.Radiobutton(
        frame_mode,
        text="查看状态 (--status)",
        variable=self.mode_var,
        value="status",
        command=self._toggle_inputs,
    ).grid(row=0, column=3, padx=10)

    # 3. 日期参数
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

    # 4. 操作按钮
    frame_btn = ttk.Frame(self.root, padding=5)
    frame_btn.pack(fill="x", padx=15, pady=5)

    self.start_btn = ttk.Button(
        frame_btn, text="开始执行", command=self.start_task
    )
    self.start_btn.pack(side="left", padx=5)

    self.stop_btn = ttk.Button(
        frame_btn, text="停止任务", command=self.stop_task, state="disabled"
    )
    self.stop_btn.pack(side="left", padx=5)

    ttk.Button(
        frame_btn, text="打开配置文件夹", command=self.open_config_dir
    ).pack(side="right", padx=5)
    ttk.Button(frame_btn, text="打开下载目录", command=self.open_video_dir).pack(
        side="right", padx=5
    )

    # 5. 运行日志
    frame_log = ttk.LabelFrame(self.root, text="运行日志", padding=10)
    frame_log.pack(fill="both", expand=True, padx=15, pady=8)

    self.log_text = scrolledtext.ScrolledText(
        frame_log, wrap=tk.WORD, font=("Consolas", 9), state="disabled"
    )
    self.log_text.pack(fill="both", expand=True)

  def _toggle_pwd(self):
    self.pwd_entry.config(show="" if self.show_pwd_var.get() else "*")

  def _load_config(self):
    """尝试从 config/config.py 读取已保存的账号密码"""
    if not os.path.exists(self.config_path):
      self.log(f">>> 未找到 {self.config_path}，请先填写并保存账号配置。")
      return
    try:
      with open(self.config_path, "r", encoding="utf-8") as f:
        content = f.read()
      user_match = re.search(
          r'CLASSIN_USERNAME\s*=\s*["\'](.*?)["\']', content
      )
      pwd_match = re.search(
          r'CLASSIN_PASSWORD\s*=\s*["\'](.*?)["\']', content
      )
      if user_match:
        self.user_entry.insert(0, user_match.group(1))
      if pwd_match:
        self.pwd_entry.insert(0, pwd_match.group(1))
      self.log(">>> 已自动加载本地账号配置。")
    except Exception as e:
      self.log(f">>> 读取配置失败: {e}")

  def _save_config(self):
    """将账号密码写回 config/config.py"""
    username = self.user_entry.get().strip()
    password = self.pwd_entry.get().strip()
    if not username or not password:
      messagebox.showwarning("提示", "账号和密码不能为空！")
      return

    if not os.path.exists(self.config_path):
      messagebox.showerror(
          "错误",
          f"找不到 {self.config_path}，请确保本程序放在项目根目录下！",
      )
      return

    try:
      with open(self.config_path, "r", encoding="utf-8") as f:
        content = f.read()

      # 替换已有的 CLASSIN_USERNAME 和 CLASSIN_PASSWORD
      new_content = re.sub(
          r'CLASSIN_USERNAME\s*=\s*["\'].*?["\']',
          f'CLASSIN_USERNAME = "{username}"',
          content,
      )
      new_content = re.sub(
          r'CLASSIN_PASSWORD\s*=\s*["\'].*?["\']',
          f'CLASSIN_PASSWORD = "{password}"',
          new_content,
      )

      with open(self.config_path, "w", encoding="utf-8") as f:
        f.write(new_content)

      self.log(">>> 账号密码已成功保存至 config/config.py")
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

  def log(self, message):
    self.log_text.config(state="normal")
    self.log_text.insert(tk.END, message + "\n")
    self.log_text.see(tk.END)
    self.log_text.config(state="disabled")

  def open_config_dir(self):
    path = os.path.abspath("config")
    os.makedirs(path, exist_ok=True)
    os.startfile(path)

  def open_video_dir(self):
    path = os.path.abspath(os.path.join("data", "videos"))
    os.makedirs(path, exist_ok=True)
    os.startfile(path)

  def start_task(self):
    mode = self.mode_var.get()
    # 打包成 exe 后 sys.executable 会指向 exe 本身，这里优先调用系统 python 执行 main.py
    python_exec = "python" if getattr(sys, "frozen", False) else sys.executable
    cmd = [python_exec, "main.py"]

    if mode == "date":
      d = self.start_entry.get().strip()
      if not d:
        messagebox.showwarning("提示", "请输入日期")
        return
      cmd.extend(["--date", d])
    elif mode == "range":
      s = self.start_entry.get().strip()
      e = self.end_entry.get().strip()
      if not s or not e:
        messagebox.showwarning("提示", "请输入开始和结束日期")
        return
      cmd.extend(["--start", s, "--end", e])
    elif mode == "resume":
      cmd.append("--resume")
    elif mode == "status":
      cmd.append("--status")

    self.log(f">>> 执行命令: {' '.join(cmd)}")
    self.start_btn.config(state="disabled")
    self.stop_btn.config(state="normal")

    threading.Thread(target=self._run_process, args=(cmd,), daemon=True).start()

  def _run_process(self, cmd):
    try:
      creationflags = (
          subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
      )
      self.process = subprocess.Popen(
          cmd,
          stdout=subprocess.PIPE,
          stderr=subprocess.STDOUT,
          text=True,
          encoding="utf-8",
          errors="replace",
          creationflags=creationflags,
      )
      for line in self.process.stdout:
        self.root.after(0, self.log, line.rstrip())
      self.process.wait()
      self.root.after(
          0, self.log, f">>> 任务结束 (退出码: {self.process.returncode})\n"
      )
    except Exception as e:
      self.root.after(0, self.log, f">>> 运行出错: {e}")
    finally:
      self.root.after(0, self._reset_buttons)

  def stop_task(self):
    if self.process and self.process.poll() is None:
      self.process.terminate()
      self.log(">>> 已发送停止指令。")

  def _reset_buttons(self):
    self.start_btn.config(state="normal")
    self.stop_btn.config(state="disabled")


if __name__ == "__main__":
  root = tk.Tk()
  app = ClassinDownloaderGUI(root)
  root.mainloop()
