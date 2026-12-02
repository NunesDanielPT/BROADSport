"""Ponto de entrada usado pelo PyInstaller para criar o BROADSport.exe."""

import sys

from broadsport.app import main

if __name__ == "__main__":
    sys.exit(main())
