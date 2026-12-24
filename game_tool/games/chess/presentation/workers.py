from PySide6.QtCore import QObject, Signal


class AnalysisWorker(QObject):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, analyzer, path, fen, seconds=0.35):
        super().__init__()
        self.analyzer = analyzer
        self.seconds = seconds
        self.path, self.fen = path, fen

    def run(self):
        try:
            self.completed.emit(
                self.analyzer(self.path, self.fen, seconds=self.seconds)
            )
        except Exception as error:
            self.failed.emit(str(error))
