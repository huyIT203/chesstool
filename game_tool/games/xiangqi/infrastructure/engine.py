import queue
import re
import subprocess
import threading
import time

from game_tool.config import PIKAFISH_DIR


class Pikafish:
    def __init__(self):
        self.process = None
        self.path = next((PIKAFISH_DIR).glob("*.exe"), None)

    def _start(self):
        if self.process is not None:
            return
        if self.path is None:
            raise FileNotFoundError("Chưa tìm thấy Pikafish trong thư mục pikafish.")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        process = subprocess.Popen(
            [str(self.path)],
            cwd=self.path.parent,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=flags,
        )
        self.process = process
        self.lines = lines = queue.Queue()

        def read():
            for line in process.stdout:
                lines.put(line.strip())
            lines.put(None)

        threading.Thread(target=read, daemon=True).start()

        self.send("uci")
        self.until(lambda line: line == "uciok")
        self.send("isready")
        self.until(lambda line: line == "readyok")

    def send(self, command):
        self.process.stdin.write(command + "\n")
        self.process.stdin.flush()

    def until(self, predicate):
        output = []
        deadline = time.monotonic() + 12
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Pikafish không phản hồi.")
            try:
                line = self.lines.get(timeout=remaining)
            except queue.Empty as error:
                raise TimeoutError("Pikafish không phản hồi.") from error
            if line is None or "CRITICAL ERROR" in line:
                raise RuntimeError(line or "Pikafish đã dừng.")
            output.append(line)
            if predicate(line):
                return output

    def legal_moves(self, position, history=()):
        try:
            self._start()
            command = (
                "position startpos moves " + " ".join(history)
                if history
                else "position fen " + position.fen()
            )
            self.send(command)
            self.send("go perft 1")
            perft = self.until(lambda line: line.startswith("Nodes searched:"))
            legal = tuple(
                match.group(1)
                for line in perft
                if (match := re.fullmatch(r"([a-i][0-9][a-i][0-9]):\s*1", line))
            )
            return legal
        except Exception:
            self.close()
            raise

    def evaluate(self, position, history=(), milliseconds=400, legal_ready=None):
        legal = self.legal_moves(position, history)
        if legal_ready is not None:
            legal_ready.set_result(legal)
        if not legal:
            return legal, None, -100000
        try:
            self.send(f"go movetime {milliseconds}")
            result = self.until(lambda line: line.startswith("bestmove "))
            best = result[-1].split()[1]
            score = None
            for line in result:
                match = re.search(r" score (cp|mate) (-?\d+)", line)
                if match:
                    value = int(match[2])
                    score = (
                        value
                        if match[1] == "cp"
                        else (100000 - abs(value)) * (1 if value > 0 else -1)
                    )
            return legal, best if best in legal else None, score
        except Exception:
            self.close()
            raise

    def close(self):
        process, self.process = self.process, None
        if process is None:
            return
        try:
            process.stdin.write("quit\n")
            process.stdin.flush()
            process.wait(timeout=1)
        except (OSError, subprocess.TimeoutExpired):
            process.kill()
            process.wait()
        finally:
            try:
                process.stdin.close()
            except OSError:
                pass  # Windows can report a broken pipe again when flushing on close.
            process.stdout.close()

    def analyze(self, position, history=(), milliseconds=400):
        try:
            return self.evaluate(position, history, milliseconds)[:2]
        finally:
            self.close()


def analyze_position(position, history):
    return Pikafish().analyze(position, history)
