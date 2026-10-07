"""Lightweight process-memory sampling for local resource evidence."""
import os
import threading
import psutil


class ResourceMonitor:
    def __enter__(self):
        self.process = psutil.Process(os.getpid())
        self.peak = self.process.memory_info().rss
        self.stop = threading.Event()

        def sample():
            while not self.stop.wait(.05):
                self.peak = max(self.peak, self.process.memory_info().rss)

        self.thread = threading.Thread(target=sample, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.peak = max(self.peak, self.process.memory_info().rss)
        self.stop.set()
        self.thread.join(timeout=1)

    def result(self):
        return {'peak_process_rss_mib': round(self.peak / 1024**2, 2),
                'memory_measurement': 'Process RSS sampled every 50 ms; includes interpreter/model, excludes decoder subprocesses.'}
