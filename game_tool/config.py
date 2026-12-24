import sys
from pathlib import Path

PROJECT_ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
RECORDS_DIR = PROJECT_ROOT / "records"
STOCKFISH_DIR = PROJECT_ROOT / "stockfish"
CHESS_TEMPLATES = PROJECT_ROOT / "reference-neo"
PIKAFISH_DIR = PROJECT_ROOT / "pikafish"
XIANGQI_TEMPLATES = PROJECT_ROOT / "xiangqi_templates"
