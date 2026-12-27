import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().with_name("gui-port")))
from attach_gui import attach
