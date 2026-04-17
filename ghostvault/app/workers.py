from __future__ import annotations

from dataclasses import dataclass
from queue import Queue
import threading
import traceback
from typing import Any, Callable


@dataclass(slots=True)
class WorkerMessage:
    kind: str
    data: Any


class BackgroundWorker:
    def __init__(self) -> None:
        self.queue: Queue[WorkerMessage] = Queue()

    def run(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> threading.Thread:
        def target() -> None:
            try:
                result = fn(*args, **kwargs)
                self.queue.put(WorkerMessage("result", result))
            except Exception as exc:  # pragma: no cover - UI error routing
                self.queue.put(WorkerMessage("error", {"message": str(exc), "traceback": traceback.format_exc()}))

        thread = threading.Thread(target=target, daemon=True)
        thread.start()
        return thread

    def progress_callback(self, percent: float, message: str) -> None:
        self.queue.put(WorkerMessage("progress", {"percent": percent, "message": message}))


