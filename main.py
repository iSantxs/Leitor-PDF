"""
Ponto de entrada do Leitor de PDF.
Execute este arquivo para iniciar o programa.
"""

import sys
import os

# Garante que o diretório do script está no PATH (importante para o EXE)
if getattr(sys, "frozen", False):
    os.chdir(os.path.dirname(sys.executable))
else:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

import customtkinter as ctk
from main_window import MainWindow


def main():
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")

    app = MainWindow()
    app.mainloop()


if __name__ == "__main__":
    main()
