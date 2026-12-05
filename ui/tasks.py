# free signals: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""后台任务执行器：网络请求在工作线程执行，回调回到 UI 主线程。"""
import queue
import threading
import traceback


class TaskRunner:
    def __init__(self, root):
        self.root = root
        self._q = queue.Queue()
        root.after(100, self._poll)

    def run(self, fn, on_ok=None, on_err=None):
        """在线程中执行 fn()，完成后在主线程回调 on_ok(result) / on_err(exc)"""
        def work():
            try:
                self._q.put((on_ok, on_err, fn(), None))
            except Exception as e:  # 网络等异常
                self._q.put((on_ok, on_err, None, e))
        threading.Thread(target=work, daemon=True).start()

    def _poll(self):
        while True:
            try:
                on_ok, on_err, res, err = self._q.get_nowait()
            except queue.Empty:
                break
            try:
                if err is not None:
                    if on_err:
                        on_err(err)
                elif on_ok:
                    on_ok(res)
            except Exception:
                traceback.print_exc()
        self.root.after(100, self._poll)
